from fastapi import FastAPI, Depends, HTTPException, File, UploadFile, Form, BackgroundTasks, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from .database import engine, Base, get_db
from . import models, schemas, auth
import uuid
import os
import asyncio
import shutil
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
from typing import Dict, Any
from .agents.manager import state_manager
from .agents.graph import interview_graph
from .services import stt_engine, tts_engine

class StartInterviewRequest(BaseModel):
    session_id: str
    name: str
    email: str
    resume_text: str

class AnswerRequest(BaseModel):
    session_id: str
    answer_text: str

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
async def start_interview(req: StartInterviewRequest, db: Session = Depends(get_db)):
    # 0. Fetch the session from DB to get the Job Description and update candidate info
    db_session = db.query(models.CandidateSession).filter(models.CandidateSession.session_id == req.session_id).first()
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    if db_session.is_used:
        raise HTTPException(status_code=403, detail="This interview link has already been used.")
        
    # Check 24-hour expiration
    if db_session.created_at:
        created_utc = db_session.created_at if db_session.created_at.tzinfo else db_session.created_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > created_utc + timedelta(hours=24):
            raise HTTPException(status_code=410, detail="This interview link has expired.")
            
    db_session.name = req.name
    # Note: we no longer allow them to change their email to prevent bypassing security
    db_session.resume_text = req.resume_text
    db_session.is_used = True
    db.commit()
    
    # 1. Initialize State in memory manager
    candidate_info = {"name": req.name, "email": req.email}
    state_manager.create_session(req.session_id, candidate_info, db_session.job_description, req.resume_text)
    
    # 2. Prepare LangGraph input
    initial_state = {
        "session_id": req.session_id,
        "resume_text": req.resume_text,
        "job_description": db_session.job_description,
        "candidate_profile": {},
        "job_profile": {},
        "match_analysis": "",
        "interview_strategy": "",
        "current_question": "",
        "questions_history": [],
        "current_answer": "",
        "answers_history": [],
        "last_evaluation": {},
        "evaluations_history": [],
        "route_token": "",
        "follow_up_count": 0
    }
    
    # 3. Execute Graph
    # The graph will run from profile_candidate -> match_resume -> generate_strategy -> generate_question
    # It halts because there is no edge from generate_question (unless we define it, wait, we didn't add an edge OUT of generate_question)
    final_state = interview_graph.invoke(initial_state)
    
    # 4. Save state
    for k, v in final_state.items():
        state_manager.update_state(req.session_id, k, v)
    state_manager.update_state(req.session_id, "status", "IN_PROGRESS")
    
    # Generate TTS Audio for the first question
    first_question = final_state.get("current_question")
    tts_filepath = await tts_engine.generate_audio(first_question)
    filename = f"{req.session_id}_start.mp3"
    dest_path = f"backend/static/audio/{filename}"
    shutil.move(tts_filepath, dest_path)
    
    return {
        "status": "success", 
        "question": first_question,
        "audio_url": f"/static/audio/{filename}",
        "match_analysis": final_state.get("match_analysis")
    }

@app.post("/interview/answer")
async def submit_answer(req: AnswerRequest, db: Session = Depends(get_db)):
    current_state = state_manager.get_state(req.session_id)
    if not current_state:
        return {"error": "Session not found"}
        
    if current_state.get("status") == "TERMINATED":
        return {"status": "terminated", "message": "Interview is already complete."}

    # Inject the candidate's answer
    current_state["current_answer"] = req.answer_text
    current_state["answers_history"].append(req.answer_text)
    
    # Execute Graph
    final_state = interview_graph.invoke(current_state)
    
    # Save updated state
    for k, v in final_state.items():
        state_manager.update_state(req.session_id, k, v)
        
    if final_state.get("route_token") == "TERMINATE":
        state_manager.update_state(req.session_id, "status", "TERMINATED")
        
        # Save to PostgreSQL
        db_session = db.query(models.CandidateSession).filter(models.CandidateSession.session_id == req.session_id).first()
        if db_session:
            db_session.status = "COMPLETED"
            
            # Calculate a dummy final score based on evaluations (or average them)
            evals = final_state.get("evaluations_history", [])
            if evals:
                scores = [e.get("technical_correctness_rating", 0) for e in evals]
                avg = sum(scores) / len(scores)
                db_session.final_score = f"{avg:.1f}/10"
            else:
                db_session.final_score = "N/A"
                
            # Save the full Q&A transcript
            transcript = []
            for q, a, e in zip(final_state.get("questions_history", []), final_state.get("answers_history", []), final_state.get("evaluations_history", [])):
                 transcript.append({"question": q, "answer": a, "evaluation": e})
            
            db_session.transcript = transcript
            db.commit()
            
        return {"status": "terminated", "message": "Interview complete."}

    # Generate TTS Audio for the next question
    next_question = final_state.get("current_question")
    tts_filepath = await tts_engine.generate_audio(next_question)
    filename = f"{req.session_id}_{len(current_state['answers_history'])}.mp3"
    dest_path = f"backend/static/audio/{filename}"
    shutil.move(tts_filepath, dest_path)

    return {
        "status": "success",
        "question": next_question,
        "audio_url": f"/static/audio/{filename}",
        "evaluation": final_state.get("last_evaluation")
    }

@app.post("/interview/answer/audio")
async def submit_audio_answer(session_id: str = Form(...), audio: UploadFile = File(...), db: Session = Depends(get_db)):
    current_state = state_manager.get_state(session_id)
    if not current_state:
        raise HTTPException(status_code=404, detail="Session not found")
        
    if current_state.get("status") == "TERMINATED":
        return {"status": "terminated", "message": "Interview is already complete."}

    # Save incoming audio to a temp file
    temp_audio_path = f"temp_{session_id}.wav"
    with open(temp_audio_path, "wb") as buffer:
        shutil.copyfileobj(audio.file, buffer)
        
    # 1. Transcribe the audio
    transcript = stt_engine.transcribe_audio(temp_audio_path)
    os.remove(temp_audio_path) # Cleanup
    
    # 2. Inject into state
    current_state["current_answer"] = transcript
    current_state["answers_history"].append(transcript)
    
    # 3. Execute Graph
    final_state = interview_graph.invoke(current_state)
    
    # Save updated state
    for k, v in final_state.items():
        state_manager.update_state(session_id, k, v)
        
    if final_state.get("route_token") == "TERMINATE":
        state_manager.update_state(session_id, "status", "TERMINATED")
        # Save to PostgreSQL
        db_session = db.query(models.CandidateSession).filter(models.CandidateSession.session_id == session_id).first()
        if db_session:
            db_session.status = "COMPLETED"
            evals = final_state.get("evaluations_history", [])
            if evals:
                scores = [e.get("technical_correctness_rating", 0) for e in evals]
                avg = sum(scores) / len(scores)
                db_session.final_score = f"{avg:.1f}/10"
            else:
                db_session.final_score = "N/A"
                
            transcript_list = []
            for q, a, e in zip(final_state.get("questions_history", []), final_state.get("answers_history", []), final_state.get("evaluations_history", [])):
                 transcript_list.append({"question": q, "answer": a, "evaluation": e})
            
            db_session.transcript = transcript_list
            db.commit()
            
        return {"status": "terminated", "message": "Interview complete.", "transcript": transcript}

    # 4. Generate TTS Audio for the next question
    next_question = final_state.get("current_question")
    tts_filepath = await tts_engine.generate_audio(next_question)
    
    # Move to static folder
    filename = f"{session_id}_{len(current_state['answers_history'])}.mp3"
    dest_path = f"backend/static/audio/{filename}"
    shutil.move(tts_filepath, dest_path)
    
    return {
        "status": "success",
        "question": next_question,
        "transcript": transcript,
        "audio_url": f"/static/audio/{filename}",
        "evaluation": final_state.get("last_evaluation")
    }

class ProctorFramePayload(BaseModel):
    session_id: str
    image_data: str # base64 jpeg

import base64
import numpy as np
import cv2
from .services import proctor_vision

@app.post("/interview/proctor/frame")
def process_proctor_frame(req: ProctorFramePayload, db: Session = Depends(get_db)):
    db_session = db.query(models.CandidateSession).filter(models.CandidateSession.session_id == req.session_id).first()
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    try:
        # Decode base64 image
        header, encoded = req.image_data.split(",", 1) if "," in req.image_data else ("", req.image_data)
        img_data = base64.b64decode(encoded)
        np_arr = np.frombuffer(img_data, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        
        if frame is not None:
            # Analyze frame
            metrics = proctor_vision.analyze_frame(frame)
            print("DEBUG Metrics:", metrics)
            
            # Apply penalties
            if metrics.get("trust_penalty", 0) > 0:
                old_score = db_session.trust_score
                db_session.trust_score = max(0.0, db_session.trust_score - metrics["trust_penalty"])
                print(f"DEBUG Applied Penalty: old={old_score}, new={db_session.trust_score}")
                
                if metrics.get("flags"):
                    current_flags = list(db_session.proctor_flags) if db_session.proctor_flags else []
                    for f in metrics["flags"]:
                        if f not in current_flags: # Avoid spamming the same flag
                            current_flags.append(f)
                    db_session.proctor_flags = current_flags
                    print("DEBUG Flags updated to:", current_flags)
                    
                if db_session.trust_score < 50:
                    db_session.status = "TERMINATED"
                    
                db.commit()
                
                if db_session.trust_score < 50:
                    return {"status": "terminated", "reason": "Proctoring score dropped below threshold", "trust_score": db_session.trust_score}
                
            return {"status": "success", "metrics": metrics, "trust_score": db_session.trust_score}
    except Exception as e:
        print(f"Frame analysis error: {e}")
        
    return {"status": "ignored"}

@app.post("/interview/proctor")
def log_proctoring_data(req: schemas.ProctorUpdatePayload, db: Session = Depends(get_db)):
    db_session = db.query(models.CandidateSession).filter(models.CandidateSession.session_id == req.session_id).first()
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    db_session.trust_score = max(0.0, db_session.trust_score - req.trust_penalty)
    
    if req.flags:
        current_flags = list(db_session.proctor_flags) if db_session.proctor_flags else []
        current_flags.extend(req.flags)
        db_session.proctor_flags = current_flags
        
    db.commit()
    return {"status": "success", "trust_score": db_session.trust_score}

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
