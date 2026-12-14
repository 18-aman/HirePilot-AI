"""Recruiter-owned jobs and versioned interview settings."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import func, insert, or_, select, update
from sqlalchemy.orm import Session

from ..auth import get_current_recruiter
from ..database import get_db
from ..models import CandidateSession, Recruiter
from ..schemas import SessionResponse
from .job_records import job_interviews, jobs


Status = Literal['draft', 'active', 'closed', 'archived']
Label = Annotated[str, StringConstraints(min_length=1, max_length=120, strip_whitespace=True)]
TRANSITIONS = {'draft': {'active', 'archived'}, 'active': {'closed'}, 'closed': {'archived'}, 'archived': set()}


class JobFields(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=250)
    department: str = Field(default='', max_length=120)
    employment_type: Literal['full_time', 'part_time', 'contract', 'internship', 'temporary']
    experience_requirements: str = Field(default='', max_length=500)
    location: str = Field(default='', max_length=160)
    work_arrangement: Literal['onsite', 'hybrid', 'remote']
    description: str = Field(min_length=1, max_length=50000)
    required_skills: list[Label] = Field(default_factory=list, max_length=30)
    competencies: list[Label] = Field(min_length=1, max_length=5)
    difficulty: Literal['foundational', 'intermediate', 'advanced']
    duration_minutes: int = Field(strict=True, ge=10, le=120)

    @field_validator('required_skills', 'competencies')
    @classmethod
    def distinct_labels(cls, values):
        if len({value.casefold() for value in values}) != len(values):
            raise ValueError('Entries must be distinct.')
        return values

    @field_validator('*')
    @classmethod
    def no_null_bytes(cls, value):
        strings = value if isinstance(value, list) else [value]
        if any(isinstance(item, str) and '\x00' in item for item in strings):
            raise ValueError('Null characters are invalid.')
        return value


class JobEdit(JobFields):
    version: int = Field(strict=True, gt=0)


class JobTransition(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Status
    version: int = Field(strict=True, gt=0)


class Job(JobFields):
    model_config = ConfigDict(extra='ignore')

    id: UUID
    status: Status
    version: int
    created_at: datetime
    updated_at: datetime


class JobPage(BaseModel):
    items: list[Job]
    total: int


class Stats(BaseModel):
    invited: int = 0
    pending: int = 0
    in_progress: int = 0
    completed: int = 0
    other: int = 0


class JobInvitations(BaseModel):
    model_config = ConfigDict(extra='forbid')
    candidate_emails: list[str] = Field(default_factory=list, max_length=100)
    candidate_id: UUID | None = None
    repeat: bool = False


router = APIRouter(prefix='/recruiter/jobs')
DB = Annotated[Session, Depends(get_db)]
Owner = Annotated[Recruiter, Depends(get_current_recruiter)]


def owned_job(db, owner, job_id, *, lock=False):
    query = select(jobs).where(jobs.c.id == job_id, jobs.c.recruiter_id == owner)
    if lock:
        query = query.with_for_update()
    job = db.execute(query).mappings().first()
    if job is None:
        raise HTTPException(404, 'Job not found.')
    return job


def write_job(db, owner, job_id, values):
    row = db.execute(update(jobs).where(jobs.c.id == job_id, jobs.c.recruiter_id == owner)
                     .values(**values, version=jobs.c.version + 1, updated_at=func.clock_timestamp())
                     .returning(*jobs.c)).mappings().one()
    db.commit()
    return row


def require_version(job, version):
    if job['version'] != version:
        raise HTTPException(409, 'This job changed. Reload it before saving.')


@router.post('', response_model=Job, status_code=201)
def create_job(body: JobFields, db: DB, owner: Owner):
    row = db.execute(insert(jobs).values(id=uuid4(), recruiter_id=owner.id, **body.model_dump())
                     .returning(*jobs.c)).mappings().one()
    db.commit()
    return row


@router.get('', response_model=JobPage)
def list_jobs(db: DB, owner: Owner, status: Status | None = None,
              q: Annotated[str, Query(max_length=200)] = '', limit: Annotated[int, Query(ge=1, le=50)] = 20,
              offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    conditions = [jobs.c.recruiter_id == owner.id]
    if status:
        conditions.append(jobs.c.status == status)
    if '\x00' in q:
        raise HTTPException(422, 'Invalid search text.')
    if q.strip():
        conditions.append(or_(*(column.icontains(q.strip(), autoescape=True)
                                for column in (jobs.c.title, jobs.c.department, jobs.c.location))))
    rows = db.execute(select(jobs).where(*conditions).order_by(jobs.c.updated_at.desc(), jobs.c.id)
                      .offset(offset).limit(limit)).mappings().all()
    return {'items': rows, 'total': db.scalar(select(func.count()).select_from(jobs).where(*conditions))}


@router.get('/{job_id}', response_model=Job)
def get_job(job_id: UUID, db: DB, owner: Owner):
    return owned_job(db, owner.id, job_id)


@router.put('/{job_id}', response_model=Job)
def edit_job(job_id: UUID, body: JobEdit, db: DB, owner: Owner):
    job = owned_job(db, owner.id, job_id, lock=True)
    require_version(job, body.version)
    if job['status'] in ('closed', 'archived'):
        raise HTTPException(409, 'Closed and archived jobs are read-only.')
    return write_job(db, owner.id, job_id, body.model_dump(exclude={'version'}))


@router.post('/{job_id}/status', response_model=Job)
def change_status(job_id: UUID, body: JobTransition, db: DB, owner: Owner):
    job = owned_job(db, owner.id, job_id, lock=True)
    require_version(job, body.version)
    if body.status == job['status']:
        return job
    if body.status not in TRANSITIONS[job['status']]:
        raise HTTPException(409, 'This job status transition is unavailable.')
    return write_job(db, owner.id, job_id, {'status': body.status})


@router.get('/{job_id}/stats', response_model=Stats)
def job_stats(job_id: UUID, db: DB, owner: Owner):
    owned_job(db, owner.id, job_id)
    rows = db.execute(select(CandidateSession.status, func.count())
                      .join(job_interviews, job_interviews.c.session_id == CandidateSession.session_id)
                      .where(job_interviews.c.job_id == job_id, job_interviews.c.recruiter_id == owner.id,
                             CandidateSession.recruiter_id == owner.id).group_by(CandidateSession.status)).all()
    counts = dict(rows)
    return Stats(invited=sum(counts.values()), pending=counts.pop('PENDING', 0),
                 in_progress=counts.pop('IN_PROGRESS', 0), completed=counts.pop('COMPLETED', 0),
                 other=sum(counts.values()))


@router.post('/{job_id}/invitations', response_model=list[SessionResponse])
def invite_job(job_id: UUID, body: JobInvitations, db: DB, owner: Owner,
               idempotency_key: Annotated[str | None, Header(alias='Idempotency-Key')] = None):
    from .invitations import create_invitations

    return create_invitations(db, owner.id, body, idempotency_key, job_id=job_id)
