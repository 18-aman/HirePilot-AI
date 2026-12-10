from fastapi import FastAPI, Depends, HTTPException, File, UploadFile, Form, BackgroundTasks, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from .database import engine, Base, get_db
from . import models, schemas, auth
import uuid
import os
import asyncio
from datetime import datetime, timedelta, timezone

# Create DB tables
Base.metadata.create_all(bind=engine)

async def cleanup_old_sessions():
    """Background task to delete sessions older than 5 days"""
    while True:
        try:
            # We must create a new database session in this thread/coroutine
            db = next(get_db())
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=5)
            # Delete sessions older than 5 days
            db.query(models.CandidateSession).filter(
                models.CandidateSession.created_at < cutoff_date
            ).delete()
            db.commit()
            db.close()
        except Exception as e:
            print(f"Error in cleanup task: {e}")
        
        # Sleep for 24 hours (86400 seconds)
        await asyncio.sleep(86400)

app = FastAPI(title="AI Interview Platform API")

@app.on_event("startup")
async def startup_event():
    # Start the background task
    asyncio.create_task(cleanup_old_sessions())

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static directory for serving audio files
os.makedirs("backend/static/audio", exist_ok=True)
app.mount("/static", StaticFiles(directory="backend/static"), name="static")

# Root route is now handled by StaticFiles at the bottom of the file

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
def create_session(req: schemas.CreateSessionRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_recruiter: models.Recruiter = Depends(auth.get_current_recruiter)):
    from .services.email_service import send_interview_link
    created_sessions = []
    
    # Clean up empty emails if any
    emails = [e.strip() for e in req.candidate_emails if e.strip()]
    if not emails:
        raise HTTPException(status_code=400, detail="Must provide at least one valid email")
        
    for email in emails:
        session_id = str(uuid.uuid4())
        db_session = models.CandidateSession(
            session_id=session_id,
            role_name=req.role_name,
            job_description=req.job_description,
            email=email,
            recruiter_id=current_recruiter.id
        )
        db.add(db_session)
        created_sessions.append(db_session)
        
        # Schedule the email to be sent in the background
        background_tasks.add_task(send_interview_link, email, session_id, req.role_name)
        
    db.commit()
    for s in created_sessions:
        db.refresh(s)
        
    return created_sessions

@app.get("/recruiter/sessions", response_model=list[schemas.SessionResponse])
def list_sessions(db: Session = Depends(get_db), current_recruiter: models.Recruiter = Depends(auth.get_current_recruiter)):
    return db.query(models.CandidateSession).filter(models.CandidateSession.recruiter_id == current_recruiter.id).all()

@app.get("/session/{session_id}", response_model=schemas.SessionResponse)
def get_session(session_id: str, db: Session = Depends(get_db)):
    db_session = db.query(models.CandidateSession).filter(models.CandidateSession.session_id == session_id).first()
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    # Check 24-hour expiration
    if db_session.created_at:
        # Ensure timezone awareness for comparison
        created_utc = db_session.created_at if db_session.created_at.tzinfo else db_session.created_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > created_utc + timedelta(hours=24):
            raise HTTPException(status_code=410, detail="This interview link has expired.")
            
    return db_session

# --- INTERVIEW ENDPOINTS ---

from pydantic import BaseModel
from typing import Literal
from .agents.manager import state_manager
from .agents.graph import interview_graph
from .services import stt_engine, tts_engine
from .services.interview import InterviewWorkflow

interview_workflow = InterviewWorkflow(
    state_manager, interview_graph, models.CandidateSession, stt_engine, tts_engine
)


class StartInterviewRequest(BaseModel):
    session_id: str
    name: str
    email: str
    resume_text: str


class AnswerRequest(BaseModel):
    session_id: str
    turn_id: str | None = None
    answer_text: str


class InterviewEventRequest(BaseModel):
    session_id: str
    event: Literal["timeout", "termination"]

import PyPDF2
from io import BytesIO

@app.post("/interview/parse-resume")
async def parse_resume(file: UploadFile = File(...)):
    try:
        content = await file.read()
        pdf_reader = PyPDF2.PdfReader(BytesIO(content))
        text = ""
        for page in pdf_reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        
        if not text.strip():
            raise HTTPException(status_code=400, detail="Could not extract any text from the PDF. It may be an image-based PDF.")
            
        return {"text": text.strip()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing PDF: {str(e)}")

@app.post("/interview/start")
def start_interview(req: StartInterviewRequest, db: Session = Depends(get_db)):
    return interview_workflow.start(req, db)


@app.post("/interview/answer")
def submit_answer(req: AnswerRequest, db: Session = Depends(get_db)):
    return interview_workflow.answer_text(req.session_id, req.turn_id, req.answer_text, db)


@app.post("/interview/answer/audio")
def submit_audio_answer(
    session_id: str = Form(...),
    turn_id: str = Form(...),
    audio: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    return interview_workflow.answer_audio(session_id, turn_id, audio, db)


@app.post("/interview/event")
def record_interview_event(req: InterviewEventRequest, db: Session = Depends(get_db)):
    return interview_workflow.event(req.session_id, req.event, db)

class ProctorFramePayload(BaseModel):
    session_id: str
    image_data: str # base64 jpeg

import base64
import numpy as np
import cv2
from .services import proctor_vision

@app.post("/interview/proctor/frame")
def process_proctor_frame(req: ProctorFramePayload, db: Session = Depends(get_db)):
    try:
        encoded = req.image_data.split(",", 1)[-1]
        img_data = base64.b64decode(encoded, validate=True)
        frame = cv2.imdecode(np.frombuffer(img_data, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return {"status": "ignored"}
        metrics = proctor_vision.analyze_frame(frame)
    except (ValueError, cv2.error):
        return {"status": "ignored"}
    result = interview_workflow.proctor(
        req.session_id, metrics.get("trust_penalty", 0), metrics.get("flags", []), db
    )
    return {**result, "metrics": metrics}


@app.post("/interview/proctor")
def log_proctoring_data(req: schemas.ProctorUpdatePayload, db: Session = Depends(get_db)):
    return interview_workflow.proctor(req.session_id, req.trust_penalty, req.flags, db)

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
os.makedirs("frontend_html", exist_ok=True)
app.mount("/", StaticFiles(directory="frontend_html", html=True), name="frontend")
