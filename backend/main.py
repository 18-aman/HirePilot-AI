from fastapi import FastAPI, Depends, HTTPException, File, UploadFile, Form, Header, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from .database import engine, Base, get_db
from .db_migrations import upgrade
from . import models, schemas, auth
import uuid
import os
import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from .services.invitations import create_invitations, dispatch_one, serialize_sessions
from .services.email_service import invitation_mail_settings, send_interview_link
from .services.invitation_email_proof import (
    require_invitation_proof, reset_request_proof, set_request_proof, verification_key,
)
from .services.resume_pdf import extract_resume
from .services.frontend_app import ReactApplication, SameOriginAPI

def finalize_expired_interviews():
    with Session(engine) as db:
        interview_workflow.expire_due(db)


async def sweep_expired_interviews():
    while True:
        try:
            await asyncio.to_thread(finalize_expired_interviews)
        except Exception:
            logging.getLogger(__name__).warning("Could not finalize expired interviews; will retry")
        await asyncio.sleep(30)


def dispatch_invitation_emails():
    settings = invitation_mail_settings()
    if settings is None:
        return
    with Session(engine) as db:
        for _ in range(10):
            if not dispatch_one(db, lambda email, session_id, role: send_interview_link(email, session_id, role, settings=settings)):
                break


async def sweep_invitation_emails():
    while True:
        try:
            await asyncio.to_thread(dispatch_invitation_emails)
        except Exception:
            logging.getLogger(__name__).warning("Invitation email queue sweep failed")
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app):
    verification_key()
    if os.getenv("HIREPILOT_EMAIL_DISPATCH") == "1" and invitation_mail_settings() is None:
        raise RuntimeError("Invitation mail requires a verified sender, Resend key, HTTPS frontend origin, and verification secret.")
    await asyncio.to_thread(upgrade, engine, Base.metadata)
    sweeper = asyncio.create_task(sweep_expired_interviews())
    email_worker = asyncio.create_task(sweep_invitation_emails())
    try:
        yield
    finally:
        for task in (sweeper, email_worker):
            task.cancel()
        for task in (sweeper, email_worker):
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(title="AI Interview Platform API", lifespan=lifespan)

cors_origins = [origin.strip() for origin in os.getenv("HIREPILOT_CORS_ORIGINS", "").split(",") if origin.strip()]
if "*" in cors_origins:
    raise RuntimeError("HIREPILOT_CORS_ORIGINS requires explicit origins.")
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-HirePilot-Email-Proof"],
    )

@app.middleware("http")
async def prevent_sensitive_caching(request: Request, call_next):
    if request.url.path.startswith(("/session/", "/interview/")):
        proof = set_request_proof(request.headers.get("X-HirePilot-Email-Proof", ""))
        try:
            response = await call_next(request)
        finally:
            reset_request_proof(proof)
    else:
        response = await call_next(request)
    if request.url.path == "/candidate.html" or request.url.path.startswith(
        ("/session/", "/interview/", "/recruiter/", "/auth/")
    ):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(RequestValidationError)
async def redacted_validation_errors(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": error["loc"], "type": error["type"], "msg": "Invalid or missing field"}
        for error in exc.errors()
    ]})


@app.exception_handler(SQLAlchemyError)
async def redacted_database_error(request: Request, exc: SQLAlchemyError):
    logging.getLogger(__name__).warning("Database request failed (%s)", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "The database is temporarily unavailable. Retry the request."})


# --- AUTH ENDPOINTS ---

@app.post("/auth/register", response_model=schemas.Token)
def register_recruiter(user: schemas.RecruiterCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.Recruiter).filter(models.Recruiter.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed_password = auth.get_password_hash(user.password)
    new_recruiter = models.Recruiter(id=str(uuid.uuid4()), email=user.email, hashed_password=hashed_password)
    db.add(new_recruiter)
    db.commit()
    db.refresh(new_recruiter)
    
    access_token = auth.create_access_token(data={"sub": new_recruiter.id})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/auth/login", response_model=schemas.Token)
def login_recruiter(user: schemas.RecruiterLogin, db: Session = Depends(get_db)):
    db_user = db.query(models.Recruiter).filter(models.Recruiter.email == user.email).first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="You don't have an account. Please create a new account.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not auth.verify_password(user.password, db_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = auth.create_access_token(data={"sub": db_user.id})
    return {"access_token": access_token, "token_type": "bearer"}

# --- RECRUITER ENDPOINTS ---

@app.post("/recruiter/sessions", response_model=list[schemas.SessionResponse])
def create_session(req: schemas.CreateSessionRequest, db: Session = Depends(get_db),
                   current_recruiter: models.Recruiter = Depends(auth.get_current_recruiter),
                   idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    return create_invitations(db, current_recruiter.id, req, idempotency_key)


@app.get("/recruiter/sessions", response_model=list[schemas.SessionResponse])
def list_sessions(db: Session = Depends(get_db), current_recruiter: models.Recruiter = Depends(auth.get_current_recruiter)):
    sessions = db.query(models.CandidateSession).filter(models.CandidateSession.recruiter_id == current_recruiter.id).all()
    return serialize_sessions(db, sessions)


@app.get("/session/{session_id}", response_model=schemas.CandidateInvitation, response_model_exclude_none=True)
def get_session(session_id: str, response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return interview_workflow.invitation(session_id, db)


# --- INTERVIEW ENDPOINTS ---

from pydantic import BaseModel, Field
from typing import Literal
from .agents import graph as interview_nodes
from .agents.graph import groq_client
from .agents.grounded_questions import GroundedGraph
from .agents.job_configuration import JobConfiguredGraph
from .agents.evaluator_config import ConfiguredEvaluator
from .agents.question_variety import generate_varied_question
from .services import stt_engine, tts_engine
from .services.interview import InterviewWorkflow
from .services.candidate_voice import CandidateVoicePolicy
from .services.interview_repository import PostgresInterviewRepository
from .services.question_audio import QuestionAudio

def varied_question_node(state):
    return generate_varied_question(groq_client, state)


question_node = varied_question_node if os.getenv("HIREPILOT_QUESTION_VARIETY", "on") == "on" else None
interview_workflow = InterviewWorkflow(
    PostgresInterviewRepository(models.CandidateSession.__table__),
    ConfiguredEvaluator.from_environment(
        JobConfiguredGraph(
            GroundedGraph.from_environment(interview_nodes, os.environ, standard_question=question_node),
            interview_nodes, question_generator=question_node,
        ),
        groq_client, os.environ,
    ),
    models.CandidateSession, stt_engine,
    QuestionAudio.from_url(tts_engine, os.getenv("REDIS_URL")),
)
interview_workflow.voice_policy = CandidateVoicePolicy.from_environment(os.environ)
interview_workflow.vary_questions = question_node is not None


class StartInterviewRequest(BaseModel):
    session_id: str
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=1, max_length=254)
    resume_text: str = Field(max_length=100_000, min_length=1)
    proctor_consent: bool = False


class AnswerRequest(BaseModel):
    session_id: str
    turn_id: str | None = None
    answer_text: str


class InterviewEventRequest(BaseModel):
    session_id: str
    event: Literal["timeout", "termination", "tab_switch", "left_fullscreen", "multiple_faces_client", "head_turned_client"]


class ResumePendingRequest(BaseModel):
    session_id: str
    turn_id: str

@app.post("/interview/parse-resume", response_model=schemas.ParsedResume)
def parse_resume(response: Response, file: UploadFile = File(...),
                 session_id: str | None = Form(default=None), db: Session = Depends(get_db)):
    require_invitation_proof(session_id)
    if session_id is not None and interview_workflow.invitation(session_id, db)["status"] != "ready":
        raise HTTPException(409, "Resume upload is only available before the interview starts.")
    response.headers["Cache-Control"] = "no-store"
    return {"text": extract_resume(file.file)}


@app.post("/interview/start", response_model=schemas.CandidateAnswer, response_model_exclude_none=True)
def start_interview(req: StartInterviewRequest, db: Session = Depends(get_db)):
    return interview_workflow.start(req, db)


@app.post("/interview/answer", response_model=schemas.CandidateAnswer, response_model_exclude_none=True)
def submit_answer(req: AnswerRequest, db: Session = Depends(get_db)):
    return interview_workflow.answer_text(req.session_id, req.turn_id, req.answer_text, db)


@app.post("/interview/answer/audio", response_model=schemas.CandidateAnswer, response_model_exclude_none=True)
def submit_audio_answer(
    session_id: str = Form(...),
    turn_id: str = Form(...),
    audio: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    return interview_workflow.answer_audio(session_id, turn_id, audio, db)


@app.post("/interview/answer/no-speech", response_model=schemas.CandidateAnswer, response_model_exclude_none=True)
def skip_silent_turn(req: ResumePendingRequest, db: Session = Depends(get_db)):
    return interview_workflow.skip_silent_turn(req.session_id, req.turn_id, db)


@app.post("/interview/event", response_model=schemas.CandidateState, response_model_exclude_none=True)
def record_interview_event(req: InterviewEventRequest, db: Session = Depends(get_db)):
    return interview_workflow.event(req.session_id, req.event, db)


@app.get("/session/{session_id}/resume", response_model=schemas.CandidateState, response_model_exclude_none=True)
def resume_interview(session_id: str, response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return interview_workflow.resume(session_id, db)


@app.post("/interview/resume-pending", response_model=schemas.CandidateAnswer, response_model_exclude_none=True)
def resume_pending_answer(req: ResumePendingRequest, response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return interview_workflow.resume_pending(req.session_id, req.turn_id, db)


@app.get("/session/{session_id}/audio/{turn_id}", response_class=Response, responses={
    200: {"content": {"audio/mpeg": {"schema": {"type": "string", "format": "binary"}}}},
})
def get_question_audio(session_id: str, turn_id: str, db: Session = Depends(get_db)):
    return Response(interview_workflow.question_audio(session_id, turn_id, db),
                    media_type="audio/mpeg", headers={"Cache-Control": "no-store"})

class ProctorFramePayload(BaseModel):
    session_id: str
    image_data: str = Field(max_length=350_000)  # base64 JPEG
    local_face_absent: bool = False

import base64
import numpy as np
import cv2
from .services import proctor_vision
from .services.proctor_vision import frame_header_is_jpeg

class StopMonitoringRequest(BaseModel):
    session_id: str


@app.post("/interview/monitoring/stop")
def stop_monitoring(req: StopMonitoringRequest, db: Session = Depends(get_db)):
    return interview_workflow.stop_monitoring(req.session_id, db)


@app.post("/interview/proctor/frame")
def process_proctor_frame(req: ProctorFramePayload, db: Session = Depends(get_db)):
    if not interview_workflow.monitoring_allowed(req.session_id, db):
        return {"status": "ignored"}
    try:
        encoded = req.image_data.split(",", 1)[-1]
        img_data = base64.b64decode(encoded, validate=True)
        if not frame_header_is_jpeg(img_data):
            return {"status": "ignored"}
        frame = cv2.imdecode(np.frombuffer(img_data, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return {"status": "ignored"}
        metrics = proctor_vision.analyze_frame(frame)
    except (ValueError, cv2.error):
        return {"status": "ignored"}
    result = interview_workflow.proctor(
        req.session_id, metrics.get("trust_penalty", 0), metrics.get("flags", []), db,
        camera_frame=True, local_face_absent=req.local_face_absent,
    )
    return result


@app.post("/interview/proctor")
def log_proctoring_data(req: schemas.ProctorUpdatePayload, db: Session = Depends(get_db)):
    permitted = {"TAB_SWITCH", "LEFT_FULLSCREEN", "NO_CAMERA", "CAMERA_DISCONNECTED"}
    return interview_workflow.proctor(req.session_id, 0, [flag for flag in req.flags if flag in permitted], db)

from sqlalchemy import text

@app.get("/keep-alive")
def keep_alive(db: Session = Depends(get_db)):
    try:
        # Run a simple query to keep the database awake
        db.execute(text("SELECT 1"))
        return {"status": "ok", "message": "Database is awake!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail="Database sleep or error")

# Mount the static HTML frontend at the root URL.
# This MUST be at the end of the file so it doesn't swallow API routes.
from .services.jobs import router as jobs_router
from .services.candidates import router as candidates_router
from .services.review import router as review_router
from .services.analytics import router as analytics_router
from .services.recruiter_interviews import router as recruiter_interviews_router

app.include_router(jobs_router)
app.include_router(candidates_router)
app.include_router(review_router)
app.include_router(analytics_router)
app.include_router(recruiter_interviews_router)
react_dist = Path(__file__).resolve().parents[1] / "frontend_react" / "dist"
if (react_dist / "index.html").is_file():
    app.add_middleware(SameOriginAPI)
    app.mount("/app", ReactApplication(directory=react_dist, html=True), name="react")
os.makedirs("frontend_html", exist_ok=True)
app.mount("/", StaticFiles(directory="frontend_html", html=True), name="frontend")
