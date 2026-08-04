from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime

class CreateSessionRequest(BaseModel):
    role_name: str
    job_description: str
    candidate_emails: List[str]

class CandidateUploadRequest(BaseModel):
    session_id: str
    name: str
    email: str
    resume_text: str

class ProctorUpdatePayload(BaseModel):
    session_id: str
    trust_penalty: float
    flags: List[str]

class SessionResponse(BaseModel):
    session_id: str
    role_name: Optional[str] = None
    job_description: Optional[str] = None
    name: Optional[str] = None
    email: Optional[str] = None
    status: str
    created_at: datetime
    final_score: Optional[str] = None
    transcript: Optional[List[Dict[str, Any]]] = None
    trust_score: float
    proctor_flags: List[str]

    class Config:
        from_attributes = True
