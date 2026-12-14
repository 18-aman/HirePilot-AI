"""Transactional candidate and application storage shared by the recruiter APIs and invitations."""

from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import text


def profile(db, owner, candidate_id, *, lock=False):
    sql = 'SELECT * FROM candidate_profiles WHERE recruiter_id=:owner AND id=:id'
    row = db.execute(text(sql + (' FOR UPDATE' if lock else '')), {'owner': owner, 'id': candidate_id}).mappings().first()
    if row is None:
        raise HTTPException(404, 'Candidate not found.')
    return row


def history(db, application_id, kind, status, *, reason=None, actor=None):
    db.execute(text('INSERT INTO application_status_history(application_id,kind,status,reason,actor_id) '
                    'VALUES (:id,:kind,:status,:reason,:actor)'),
               {'id': application_id, 'kind': kind, 'status': status, 'reason': reason, 'actor': actor})


def application_for(db, owner, candidate, job_id, source):
    if candidate['archived']:
        raise HTTPException(409, 'Archived candidates cannot receive new applications or interviews.')
    params = {'id': uuid4(), 'owner': owner, 'candidate': candidate['id'], 'job': job_id, 'source': source}
    created = db.execute(text('''INSERT INTO job_applications(id,recruiter_id,candidate_id,job_id,source)
        VALUES (:id,:owner,:candidate,:job,:source) ON CONFLICT (candidate_id,job_id) DO NOTHING RETURNING *'''),
        params).mappings().first()
    if created:
        history(db, created['id'], 'recruitment', 'new')
        return created
    return db.execute(text('''SELECT * FROM job_applications WHERE recruiter_id=:owner AND candidate_id=:candidate
        AND job_id=:job FOR UPDATE'''), params).mappings().one()


def prepare_interview(db, owner, job_id, email, candidate=None, *, repeat=False):
    if candidate is None:
        db.execute(text('''INSERT INTO candidate_profiles(id,recruiter_id,email) VALUES (:id,:owner,:email)
            ON CONFLICT (recruiter_id,email) DO NOTHING'''), {'id': uuid4(), 'owner': owner, 'email': email})
        candidate = db.execute(text('''SELECT * FROM candidate_profiles WHERE recruiter_id=:owner AND email=:email
            FOR UPDATE'''), {'owner': owner, 'email': email}).mappings().one()
    application = application_for(db, owner, candidate, job_id, 'invitation')
    if application['decision'] in ('withdrawn', 'rejected'):
        raise HTTPException(409, 'This application is no longer accepting interviews.')
    sessions = db.execute(text('''SELECT s.status, s.created_at > clock_timestamp() - interval '24 hours' AS fresh
        FROM application_interviews l JOIN candidate_sessions s USING (session_id) WHERE l.application_id=:id'''),
        {'id': application['id']}).all()
    finished = any(row.status in ('COMPLETED', 'INCOMPLETE') for row in sessions)
    if repeat and not finished:
        raise HTTPException(409, 'A repeat interview requires a finished previous interview.')
    if finished and not repeat:
        raise HTTPException(409, 'Use the repeat interview action for this application.')
    if any(row.status == 'IN_PROGRESS' or (row.status == 'PENDING' and row.fresh) for row in sessions):
        raise HTTPException(409, 'This application already has an open interview.')
    return application['id']


def link_interview(db, owner, job_id, application_id, session_id):
    db.execute(text('''INSERT INTO application_interviews(session_id,application_id,job_id,recruiter_id)
        VALUES (:session,:id,:job,:owner)'''), {'session': session_id, 'id': application_id, 'job': job_id, 'owner': owner})
    history(db, application_id, 'interview', 'invited')
