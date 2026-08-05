from sqlalchemy import Column, String, Text, DateTime, JSON, Boolean, Float
from sqlalchemy.sql import func
from .database import Base

class Recruiter(Base):
    __tablename__ = "recruiters"

    id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class CandidateSession(Base):
    __tablename__ = "candidate_sessions"

    session_id = Column(String, primary_key=True, index=True)
    recruiter_id = Column(String, nullable=True) # Will be required later
    role_name = Column(String, nullable=False)
    job_description = Column(Text, nullable=False)
    name = Column(String, nullable=True)
    email = Column(String, nullable=True) # Will be required going forward
    resume_text = Column(Text, nullable=True)
    status = Column(String, default="PENDING") # PENDING, IN_PROGRESS, COMPLETED
    is_used = Column(Boolean, default=False)
    trust_score = Column(Float, default=100.0)
    proctor_flags = Column(JSON, default=list)
    final_score = Column(String, nullable=True)
    transcript = Column(JSON, nullable=True) # Will store the Q&A list
    created_at = Column(DateTime(timezone=True), server_default=func.now())
