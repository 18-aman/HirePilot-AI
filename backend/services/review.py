"""Recruiter-only review notes, tags, and activity."""

from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text

from .candidate_records import profile
from .candidates import Versioned, require_version
from .jobs import DB, Owner, owned_job


class NoteBody(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=4000)

    @field_validator('body')
    @classmethod
    def valid_body(cls, value):
        if '\0' in value:
            raise ValueError('Null characters are invalid.')
        return value


class CreateNote(NoteBody):
    application_id: UUID | None = None


class EditNote(NoteBody, Versioned):
    pass


class TagBody(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    color: Literal['slate', 'blue', 'green', 'purple', 'amber'] | None = None

    @field_validator('name')
    @classmethod
    def valid_name(cls, value):
        if any(ord(char) < 32 for char in value):
            raise ValueError('Control characters are invalid.')
        return value


class EditTag(TagBody, Versioned):
    pass


class Assignment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    assigned: bool = Field(strict=True)


router = APIRouter(prefix='/recruiter')


def active_profile(db, owner, candidate):
    if profile(db, owner, candidate, lock=True)['archived']:
        raise HTTPException(409, 'Archived candidates are read-only.')


def event(db, owner, candidate, name, *, application=None, detail=None):
    db.execute(text('''INSERT INTO recruiter_review_activity(recruiter_id,candidate_id,application_id,event,detail)
        VALUES (:owner,:candidate,:application,:event,:detail)'''),
        {'owner': owner, 'candidate': candidate, 'application': application, 'event': name, 'detail': detail})


def notes(db, owner, candidate):
    return [dict(row) for row in db.execute(text('''SELECT id,application_id,author_id,body,archived,version,created_at,updated_at
        FROM recruiter_notes WHERE recruiter_id=:owner AND candidate_id=:candidate ORDER BY created_at DESC,id'''),
        {'owner': owner, 'candidate': candidate}).mappings()]


@router.get('/candidates/{candidate_id}/notes')
def list_notes(candidate_id: UUID, db: DB, owner: Owner):
    profile(db, owner.id, candidate_id)
    return notes(db, owner.id, candidate_id)


@router.post('/candidates/{candidate_id}/notes', status_code=201)
def create_note(candidate_id: UUID, body: CreateNote, db: DB, owner: Owner):
    active_profile(db, owner.id, candidate_id)
    if body.application_id and not db.scalar(text('''SELECT id FROM job_applications WHERE id=:id
        AND candidate_id=:candidate AND recruiter_id=:owner'''),
        {'id': body.application_id, 'candidate': candidate_id, 'owner': owner.id}):
        raise HTTPException(404, 'Application not found.')
    row = db.execute(text('''INSERT INTO recruiter_notes(id,recruiter_id,candidate_id,application_id,author_id,body)
        VALUES (:id,:owner,:candidate,:application,:owner,:body)
        RETURNING id,application_id,author_id,body,archived,version,created_at,updated_at'''),
        {'id': uuid4(), 'owner': owner.id, 'candidate': candidate_id, 'application': body.application_id, 'body': body.body}).mappings().one()
    event(db, owner.id, candidate_id, 'note_created', application=body.application_id)
    db.commit()
    return dict(row)


def change_note(db, owner, candidate, note_id, version, body=None):
    active_profile(db, owner, candidate)
    args = {'id': note_id, 'owner': owner, 'candidate': candidate, 'body': body, 'archive': body is None}
    where = ' WHERE id=:id AND recruiter_id=:owner AND candidate_id=:candidate'
    row = db.execute(text('SELECT * FROM recruiter_notes' + where + ' FOR UPDATE'), args).mappings().first()
    if row is None:
        raise HTTPException(404, 'Note not found.')
    require_version(row, version)
    if row['archived']:
        raise HTTPException(409, 'Archived notes are read-only.')
    updated = db.execute(text('''UPDATE recruiter_notes SET body=coalesce(:body,body),archived=:archive,
        version=version+1,updated_at=clock_timestamp()''' + where +
        ' RETURNING id,application_id,author_id,body,archived,version,created_at,updated_at'), args).mappings().one()
    event(db, owner, candidate, 'note_archived' if body is None else 'note_edited', application=row['application_id'])
    db.commit()
    return dict(updated)


@router.put('/candidates/{candidate_id}/notes/{note_id}')
def edit_note(candidate_id: UUID, note_id: UUID, body: EditNote, db: DB, owner: Owner):
    return change_note(db, owner.id, candidate_id, note_id, body.version, body.body)


@router.post('/candidates/{candidate_id}/notes/{note_id}/archive')
def archive_note(candidate_id: UUID, note_id: UUID, body: Versioned, db: DB, owner: Owner):
    return change_note(db, owner.id, candidate_id, note_id, body.version)


@router.get('/tags')
def list_tags(db: DB, owner: Owner, include_archived: bool = False):
    return [dict(row) for row in db.execute(text('''SELECT id,name,color,archived,version FROM recruiter_tags
        WHERE recruiter_id=:owner AND (:all OR NOT archived) ORDER BY lower(name),id'''),
        {'owner': owner.id, 'all': include_archived}).mappings()]


@router.post('/tags', status_code=201)
def create_tag(body: TagBody, db: DB, owner: Owner):
    row = db.execute(text('''INSERT INTO recruiter_tags(id,recruiter_id,name,color) VALUES (:id,:owner,:name,:color)
        ON CONFLICT DO NOTHING RETURNING id,name,color,archived,version'''),
        {'id': uuid4(), 'owner': owner.id, **body.model_dump()}).mappings().first()
    if row is None:
        raise HTTPException(409, 'A tag with this name already exists.')
    db.commit()
    return dict(row)


def lock_tag(db, owner, tag):
    row = db.execute(text('SELECT * FROM recruiter_tags WHERE id=:id AND recruiter_id=:owner FOR UPDATE'),
                     {'id': tag, 'owner': owner}).mappings().first()
    if row is None:
        raise HTTPException(404, 'Tag not found.')
    if row['archived']:
        raise HTTPException(409, 'Archived tags are read-only.')
    return row


@router.put('/tags/{tag_id}')
def rename_tag(tag_id: UUID, body: EditTag, db: DB, owner: Owner):
    from sqlalchemy.exc import IntegrityError

    require_version(lock_tag(db, owner.id, tag_id), body.version)
    try:
        row = db.execute(text('''UPDATE recruiter_tags SET name=:name,color=:color,version=version+1
            WHERE id=:id AND recruiter_id=:owner RETURNING id,name,color,archived,version'''),
            {'id': tag_id, 'owner': owner.id, **body.model_dump()}).mappings().one()
        db.commit()
    except IntegrityError as error:
        if getattr(error.orig, 'pgcode', None) != '23505':
            raise
        raise HTTPException(409, 'A tag with this name already exists.') from None
    return dict(row)


@router.post('/tags/{tag_id}/archive')
def archive_tag(tag_id: UUID, body: Versioned, db: DB, owner: Owner):
    require_version(lock_tag(db, owner.id, tag_id), body.version)
    if db.scalar(text('SELECT 1 FROM candidate_tags WHERE tag_id=:id LIMIT 1'), {'id': tag_id}):
        raise HTTPException(409, 'Remove the tag from its candidates before archiving it.')
    row = db.execute(text('''UPDATE recruiter_tags SET archived=true,version=version+1 WHERE id=:id AND recruiter_id=:owner
        RETURNING id,name,color,archived,version'''), {'id': tag_id, 'owner': owner.id}).mappings().one()
    db.commit()
    return dict(row)


@router.get('/candidates/{candidate_id}/tags')
def assigned_tags(candidate_id: UUID, db: DB, owner: Owner):
    profile(db, owner.id, candidate_id)
    return [str(row) for row in db.execute(text('''SELECT tag_id FROM candidate_tags
        WHERE candidate_id=:candidate AND recruiter_id=:owner ORDER BY tag_id'''),
        {'candidate': candidate_id, 'owner': owner.id}).scalars()]


@router.put('/candidates/{candidate_id}/tags/{tag_id}')
def assign_tag(candidate_id: UUID, tag_id: UUID, body: Assignment, db: DB, owner: Owner):
    if body.assigned:
        active_profile(db, owner.id, candidate_id)
    else:
        profile(db, owner.id, candidate_id, lock=True)
    tag = lock_tag(db, owner.id, tag_id)
    params = {'owner': owner.id, 'candidate': candidate_id, 'tag': tag_id}
    sql = ('''INSERT INTO candidate_tags(candidate_id,tag_id,recruiter_id) VALUES (:candidate,:tag,:owner)
            ON CONFLICT DO NOTHING''' if body.assigned else
           'DELETE FROM candidate_tags WHERE candidate_id=:candidate AND tag_id=:tag AND recruiter_id=:owner')
    if db.execute(text(sql), params).rowcount:
        event(db, owner.id, candidate_id, 'tag_assigned' if body.assigned else 'tag_removed', detail=tag['name'])
    db.commit()
    return {'assigned': body.assigned}


@router.get('/candidates/{candidate_id}/activity')
def activity(candidate_id: UUID, db: DB, owner: Owner, limit: Annotated[int, Query(ge=1, le=100)] = 50,
             offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    profile(db, owner.id, candidate_id)
    rows = db.execute(text('''WITH owned_apps AS (
        SELECT id,applied_at FROM job_applications WHERE recruiter_id=:owner AND candidate_id=:candidate
    ), events AS (
        SELECT created_at AS occurred_at,'candidate_created' AS event,NULL::uuid AS application_id,
            NULL::varchar AS detail,NULL::varchar AS actor_id,0 AS source,0::bigint AS sequence
        FROM candidate_profiles WHERE id=:candidate AND recruiter_id=:owner
        UNION ALL SELECT applied_at,'application_created',id,NULL,NULL,1,0 FROM owned_apps
        UNION ALL SELECT h.occurred_at,h.status,h.application_id,h.reason,h.actor_id,2,h.id
        FROM application_status_history h JOIN owned_apps a ON a.id=h.application_id WHERE h.status<>'new'
        UNION ALL SELECT occurred_at,event,application_id,detail,recruiter_id,3,id FROM recruiter_review_activity
        WHERE candidate_id=:candidate AND recruiter_id=:owner
    ) SELECT occurred_at,event,application_id,detail,actor_id FROM events
        ORDER BY occurred_at DESC,source DESC,sequence DESC,application_id DESC LIMIT :limit OFFSET :offset'''),
        {'owner': owner.id, 'candidate': candidate_id, 'limit': limit + 1, 'offset': offset}).mappings().all()
    return {'items': [dict(row) for row in rows[:limit]], 'more': len(rows) > limit}


@router.get('/jobs/{job_id}/review')
def job_review(job_id: UUID, db: DB, owner: Owner, shortlisted: bool = False,
               limit: Annotated[int, Query(ge=1, le=50)] = 20, offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    owned_job(db, owner.id, job_id)
    rows = db.execute(text('''SELECT a.id AS application_id,c.id AS candidate_id,c.full_name,c.email,a.decision,
        (SELECT encode(sha256(convert_to(s.session_id,'UTF8')),'hex') FROM application_interviews l
            JOIN candidate_sessions s USING(session_id) WHERE l.application_id=a.id AND s.status IN ('COMPLETED','INCOMPLETE')
            ORDER BY s.created_at DESC,s.session_id LIMIT 1) AS report_reference
        FROM job_applications a JOIN candidate_profiles c ON c.id=a.candidate_id AND c.recruiter_id=a.recruiter_id
        WHERE a.job_id=:job AND a.recruiter_id=:owner AND (NOT :shortlist OR a.decision='shortlisted')
        ORDER BY a.applied_at DESC,a.id LIMIT :limit OFFSET :offset'''),
        {'job': job_id, 'owner': owner.id, 'shortlist': shortlisted, 'limit': limit + 1, 'offset': offset}).mappings().all()
    return {'items': [dict(row) for row in rows[:limit]], 'more': len(rows) > limit}
