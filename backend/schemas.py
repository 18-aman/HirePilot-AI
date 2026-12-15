from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime

class RecruiterCreate(BaseModel):
    email: str
    password: str

class RecruiterLogin(BaseModel):
    email: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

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
    trust_penalty: float = Field(ge=0, le=100)
    flags: List[str] = Field(max_length=16)

class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    role_name: Optional[str] = None
    job_description: Optional[str] = None
    name: Optional[str] = None
    email: Optional[str] = None
    status: str
    created_at: datetime
    final_score: Optional[str] = None
    transcript: Optional[List[Dict[str, Any]]] = None
    trust_score: float | None
    proctor_flags: List[str] | None
    invitation_created: bool = True
    email_verification_required: bool = False
    email_status: Literal["queued", "submitting", "provider_accepted", "delivery_unknown", "delivery_failed"] = "delivery_unknown"


class CandidateVoicePolicy(BaseModel):
    mode: Literal['proctored', 'accessible']
    speech: Literal['local', 'server', 'fixture']
    thinking_seconds: int = Field(ge=10, le=20)
    duration_minutes: int
    max_answer_seconds: int
    company: str


class CandidateInvitation(BaseModel):
    status: Literal["ready", "in_progress", "terminated"]
    role_name: str | None = None
    email: str | None = None
    expires_at: str | None = None
    server_time: str
    reason: str | None = None
    voice: CandidateVoicePolicy | None = None


class CandidateCompletedTurn(BaseModel):
    turn_id: str
    question: str
    answer: str


class CandidateReady(BaseModel):
    status: Literal["ready"]


class CandidateTerminal(BaseModel):
    status: Literal["terminated"]
    reason: str | None = None
    message: str
    answered_turn_id: str | None = None
    transcript: str | None = None


class CandidateQuestion(BaseModel):
    status: Literal["success"]
    turn_id: str
    question: str
    audio_url: str
    expires_at: str
    server_time: str
    remaining_seconds: int = Field(ge=0)
    pending_submission: bool = False
    proctor_consent: bool = False
    completed_turns: list[CandidateCompletedTurn] = Field(default_factory=list)
    answered_turn_id: str | None = None
    transcript: str | None = None


class ParsedResume(BaseModel):
    text: str


CandidateState = CandidateReady | CandidateQuestion | CandidateTerminal
CandidateAnswer = CandidateQuestion | CandidateTerminal
