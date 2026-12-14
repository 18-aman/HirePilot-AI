"""Compact, owner-scoped React interview reads without invitation bearer tokens."""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy import text

from .jobs import DB, Owner


class InterviewSummary(BaseModel):
    reference: str
    role_name: str
    name: str | None
    email: str | None
    status: str
    created_at: datetime
    final_score: str | None


class RecruiterReport(InterviewSummary):
    transcript: list[dict[str, Any]] | None
    trust_score: float | None
    proctor_flags: list[str] | None


router = APIRouter(prefix='/recruiter/interviews')
REFERENCE = "encode(sha256(convert_to(session_id,'UTF8')),'hex')"
FIELDS = f'{REFERENCE} AS reference, role_name, name, email, status, created_at, final_score'


@router.get('/summaries', response_model=list[InterviewSummary])
def summaries(db: DB, owner: Owner):
    return db.execute(text(f'''SELECT {FIELDS} FROM candidate_sessions WHERE recruiter_id=:owner
                              ORDER BY created_at DESC,session_id'''), {'owner': owner.id}).mappings().all()


@router.get('/reports/{reference}', response_model=RecruiterReport)
def report(reference: Annotated[str, Path(pattern=r'^[a-f0-9]{64}$')], db: DB, owner: Owner):
    row = db.execute(text(f'''SELECT {FIELDS}, transcript, trust_score, proctor_flags FROM candidate_sessions
                              WHERE recruiter_id=:owner AND {REFERENCE}=:reference'''),
                     {'owner': owner.id, 'reference': reference}).mappings().first()
    if row is None:
        raise HTTPException(404, 'Report unavailable.')
    return row
