"""Owner-scoped candidate profiles and recruitment decisions."""

import json
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text

from .candidate_records import application_for, history, profile
from .invitations import EMAIL
from .jobs import DB, Owner, Label, owned_job


Source = Literal['direct', 'referral', 'recruiter', 'job_board', 'invitation', 'other']
Decision = Literal['under_review', 'shortlisted', 'rejected', 'withdrawn']
TRANSITIONS = {None: {'under_review', 'rejected', 'withdrawn'},
               'under_review': {'shortlisted', 'rejected', 'withdrawn'},
               'shortlisted': {'under_review', 'rejected', 'withdrawn'}, 'rejected': {'under_review'}, 'withdrawn': set()}


class ProfileFields(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    full_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=1, max_length=254)
    phone: str = Field(default='', max_length=40, pattern=r'^[0-9+(). -]*$')
    current_role: str = Field(default='', max_length=200)
    experience: str = Field(default='', max_length=4000)
    education: str = Field(default='', max_length=4000)
    technical_skills: list[Label] = Field(default_factory=list, max_length=30)

    @field_validator('*')
    @classmethod
    def validate_text(cls, value):
        values = value if isinstance(value, list) else [value]
        if any(isinstance(item, str) and '\0' in item for item in values):
            raise ValueError('Null characters are invalid.')
        if isinstance(value, list) and len({item.casefold() for item in value}) != len(value):
            raise ValueError('Skills must be distinct.')
        return value

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value):
        value = value.casefold()
        if len(value) > 254 or not EMAIL.fullmatch(value):
            raise ValueError('Provide a valid email address.')
        return value


class Versioned(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: int = Field(strict=True, gt=0)


class Edit(ProfileFields, Versioned):
    pass


class SetDecision(Versioned):
    status: Decision
    reason: str | None = Field(default=None, max_length=1000)


class Link(BaseModel):
    model_config = ConfigDict(extra='forbid')
    job_id: UUID
    source: Source = 'recruiter'


class Candidate(BaseModel):
    id: UUID
    full_name: str
    email: str
    phone: str
    current_role: str
    experience: str
    education: str
    technical_skills: list[str]
    archived: bool
    version: int
    created_at: datetime
    updated_at: datetime


class Summary(BaseModel):
    id: UUID
    full_name: str
    email: str
    current_role: str
    archived: bool


class CandidatePage(BaseModel):
    items: list[Summary]
    total: int


class Interview(BaseModel):
    reference: str
    status: str
    created_at: datetime


class History(BaseModel):
    kind: str
    status: str
    occurred_at: datetime
    reason: str | None = None
    actor_id: str | None = None


class Application(BaseModel):
    id: UUID
    job_id: UUID
    title: str
    job_status: str
    source: Source
    applied_at: datetime
    decision: Decision | None
    version: int
    progress: str
    interviews: list[Interview]
    history: list[History]


router = APIRouter(prefix='/recruiter/candidates')


def require_version(row, version):
    if row['version'] != version:
        raise HTTPException(409, 'This record changed. Reload it before saving.')


@router.post('', response_model=Candidate, status_code=201)
def create_candidate(body: ProfileFields, db: DB, owner: Owner):
    values = body.model_dump()
    row = db.execute(text('''INSERT INTO candidate_profiles
        (id,recruiter_id,full_name,email,phone,"current_role",experience,education,technical_skills)
        VALUES (:id,:owner,:full_name,:email,:phone,:current_role,:experience,:education,CAST(:technical_skills AS jsonb))
        ON CONFLICT (recruiter_id,email) DO NOTHING RETURNING *'''),
        {**values, 'id': uuid4(), 'owner': owner.id, 'technical_skills': json.dumps(values['technical_skills'])}).mappings().first()
    if row is None:
        raise HTTPException(409, 'A candidate with this email already exists in your workspace.')
    db.commit()
    return row


@router.get('', response_model=CandidatePage)
def list_candidates(db: DB, owner: Owner, q: Annotated[str, Query(max_length=200)] = '',
                    status: Literal['active', 'archived', 'all'] = 'active', job_id: UUID | None = None,
                    tag_id: UUID | None = None,
                    limit: Annotated[int, Query(ge=1, le=50)] = 20,
                    offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    if '\0' in q:
        raise HTTPException(422, 'Invalid search text.')
    filters = ['c.recruiter_id=:owner']
    params = {'owner': owner.id, 'limit': limit, 'offset': offset}
    if status != 'all':
        filters.append('c.archived=:archived')
        params['archived'] = status == 'archived'
    if q.strip():
        filters.append('''(strpos(lower(c.full_name),lower(:q))>0 OR strpos(lower(c.email),lower(:q))>0
            OR strpos(lower(c."current_role"),lower(:q))>0)''')
        params['q'] = q.strip()
    if job_id:
        owned_job(db, owner.id, job_id)
        filters.append('EXISTS (SELECT 1 FROM job_applications a WHERE a.candidate_id=c.id AND a.recruiter_id=:owner AND a.job_id=:job)')
        params['job'] = job_id
    if tag_id:
        filters.append('EXISTS (SELECT 1 FROM candidate_tags t WHERE t.candidate_id=c.id AND t.recruiter_id=:owner AND t.tag_id=:tag)')
        params['tag'] = tag_id
    where = ' FROM candidate_profiles c WHERE ' + ' AND '.join(filters)
    rows = db.execute(text('SELECT c.*' + where + ' ORDER BY updated_at DESC,id LIMIT :limit OFFSET :offset'), params).mappings().all()
    return {'items': rows, 'total': db.scalar(text('SELECT count(*)' + where), params)}


@router.get('/{candidate_id}', response_model=Candidate)
def candidate_details(candidate_id: UUID, db: DB, owner: Owner):
    return profile(db, owner.id, candidate_id)


@router.put('/{candidate_id}', response_model=Candidate)
def edit_candidate(candidate_id: UUID, body: Edit, db: DB, owner: Owner):
    from sqlalchemy.exc import IntegrityError

    row = profile(db, owner.id, candidate_id, lock=True)
    require_version(row, body.version)
    if row['archived']:
        raise HTTPException(409, 'Archived candidates are read-only.')
    values = body.model_dump()
    try:
        updated = db.execute(text('''UPDATE candidate_profiles SET full_name=:full_name,email=:email,phone=:phone,
            "current_role"=:current_role,experience=:experience,education=:education,technical_skills=CAST(:technical_skills AS jsonb),
            version=version+1,updated_at=clock_timestamp() WHERE id=:id AND recruiter_id=:owner RETURNING *'''),
            {**values, 'id': candidate_id, 'owner': owner.id, 'technical_skills': json.dumps(values['technical_skills'])}).mappings().one()
        db.commit()
    except IntegrityError as error:
        if getattr(error.orig, 'pgcode', None) != '23505':
            raise
        raise HTTPException(409, 'A candidate with this email already exists in your workspace.') from None
    return updated


@router.post('/{candidate_id}/archive', response_model=Candidate)
def archive_candidate(candidate_id: UUID, body: Versioned, db: DB, owner: Owner):
    row = profile(db, owner.id, candidate_id, lock=True)
    require_version(row, body.version)
    if row['archived']:
        return row
    updated = db.execute(text('''UPDATE candidate_profiles SET archived=true,version=version+1,updated_at=clock_timestamp()
        WHERE id=:id AND recruiter_id=:owner RETURNING *'''), {'id': candidate_id, 'owner': owner.id}).mappings().one()
    db.commit()
    return updated


def applications(db, owner, candidate_id):
    params = {'owner': owner, 'candidate': candidate_id}
    rows = db.execute(text('''SELECT a.*,j.title,j.status AS job_status FROM job_applications a JOIN recruiter_jobs j ON j.id=a.job_id
        AND j.recruiter_id=a.recruiter_id WHERE a.recruiter_id=:owner AND a.candidate_id=:candidate
        ORDER BY a.applied_at DESC,a.id'''), params).mappings().all()
    result = {row['id']: {**row, 'interviews': [], 'history': []} for row in rows}
    for row in db.execute(text('''SELECT l.application_id,s.status,s.created_at,
        s.created_at > clock_timestamp() - interval '24 hours' AS fresh,
        encode(sha256(convert_to(s.session_id,'UTF8')),'hex') AS reference
        FROM application_interviews l JOIN job_applications a ON a.id=l.application_id
        JOIN candidate_sessions s USING (session_id) WHERE a.recruiter_id=:owner AND a.candidate_id=:candidate
        ORDER BY s.created_at DESC,l.session_id'''), params).mappings():
        result[row['application_id']]['interviews'].append(dict(row))
    for row in db.execute(text('''SELECT h.* FROM application_status_history h JOIN job_applications a ON a.id=h.application_id
        WHERE a.recruiter_id=:owner AND a.candidate_id=:candidate ORDER BY h.id'''), params).mappings():
        result[row['application_id']]['history'].append(dict(row))
    for row in result.values():
        statuses = {interview['status'] for interview in row['interviews']}
        if any(item['status'] == 'PENDING' and item['fresh'] for item in row['interviews']):
            statuses.add('OPEN_INVITATION')
        row['progress'] = next((stage for state, stage in [('IN_PROGRESS', 'interview_in_progress'),
            ('OPEN_INVITATION', 'invited'), ('COMPLETED', 'interview_completed'),
            ('INCOMPLETE', 'interview_incomplete'), ('PENDING', 'invited')] if state in statuses), 'new')
    return list(result.values())


@router.get('/{candidate_id}/applications', response_model=list[Application])
def candidate_applications(candidate_id: UUID, db: DB, owner: Owner):
    profile(db, owner.id, candidate_id)
    return applications(db, owner.id, candidate_id)


@router.post('/{candidate_id}/applications', response_model=Application)
def link_application(candidate_id: UUID, body: Link, db: DB, owner: Owner):
    job = owned_job(db, owner.id, body.job_id, lock=True)
    if job['status'] != 'active':
        raise HTTPException(409, 'Only active jobs accept applications.')
    candidate = profile(db, owner.id, candidate_id, lock=True)
    linked = application_for(db, owner.id, candidate, body.job_id, body.source)
    response = next(row for row in applications(db, owner.id, candidate_id) if row['id'] == linked['id'])
    db.commit()
    return response


@router.post('/{candidate_id}/applications/{application_id}/status', response_model=Application)
def application_status(candidate_id: UUID, application_id: UUID, body: SetDecision, db: DB, owner: Owner):
    candidate = profile(db, owner.id, candidate_id, lock=True)
    if candidate['archived']:
        raise HTTPException(409, 'Archived candidates are read-only.')
    row = db.execute(text('''SELECT * FROM job_applications WHERE id=:id AND recruiter_id=:owner
        AND candidate_id=:candidate FOR UPDATE'''), {'id': application_id, 'owner': owner.id, 'candidate': candidate_id}).mappings().first()
    if row is None:
        raise HTTPException(404, 'Application not found.')
    require_version(row, body.version)
    if body.status != row['decision']:
        if body.status not in TRANSITIONS[row['decision']]:
            raise HTTPException(409, 'This recruitment transition is unavailable.')
        reason = (body.reason or '').strip()
        if '\0' in reason or (row['decision'] == 'rejected' and not reason):
            raise HTTPException(422, 'Provide a valid reason when reconsidering a rejection.')
        db.execute(text('UPDATE job_applications SET decision=:decision,version=version+1 WHERE id=:id'),
                   {'id': application_id, 'decision': body.status})
        history(db, application_id, 'recruitment', body.status, reason=reason or None, actor=owner.id)
    response = next(item for item in applications(db, owner.id, candidate_id) if item['id'] == application_id)
    db.commit()
    return response
