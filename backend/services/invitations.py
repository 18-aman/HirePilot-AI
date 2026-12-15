"""Owner-scoped invitation replay and durable email outbox."""
import hashlib
import json
import re
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import Column, DateTime, MetaData, String, Table, delete, func, insert, select, text, update
from sqlalchemy.dialects.postgresql import JSONB

from ..models import CandidateSession
from .job_records import job_interviews
from .candidate_records import link_interview, prepare_interview, profile
from .invitation_email_proof import verification_key

requests = Table(
    "invitation_requests", MetaData(),
    Column("recruiter_id", String, primary_key=True),
    Column("request_key", String, primary_key=True),
    Column("fingerprint", String),
    Column("session_ids", JSONB),
    Column("batch_created_at", DateTime(timezone=True)),
    Column("expires_at", DateTime(timezone=True)),
)
outbox = Table(
    "invitation_email_outbox", MetaData(),
    Column("session_id", String, primary_key=True),
    Column("status", String),
    Column("provider_message_id", String),
    Column("updated_at", DateTime(timezone=True)),
)

KEY = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
EMAIL = re.compile(r"^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$")
REPLAY_WINDOW = timedelta(hours=24)
DUPLICATE_WINDOW = timedelta(minutes=10)


def normalized_batch(request, job=None):
    role = job['title'] if job else request.role_name.strip()
    description = job['description'] if job else request.job_description.strip()
    emails = list(dict.fromkeys(email.strip().casefold() for email in request.candidate_emails if email.strip()))
    if not role or len(role) > 250 or not description or len(description) > 50_000:
        raise HTTPException(422, "Provide a role and job description within the size limits.")
    if not emails or len(emails) > 100 or any('\0' in email or len(email) > 254 or not EMAIL.fullmatch(email) for email in emails):
        raise HTTPException(422, "Provide between 1 and 100 valid candidate email addresses.")
    identity = ['job', str(job['id']), sorted(emails)] if job else [role, description, sorted(emails)]
    fingerprint = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()
    return role, description, emails, fingerprint


def serialize_sessions(db, sessions):
    if not sessions:
        return []
    statuses = dict(db.execute(select(outbox.c.session_id, outbox.c.status)
                               .where(outbox.c.session_id.in_([row.session_id for row in sessions]))).all())
    email_verification_required = verification_key() is not None
    return [{
        **{key: getattr(row, key) for key in ("session_id", "role_name", "job_description", "name", "email", "status",
                                             "created_at", "final_score", "transcript", "trust_score", "proctor_flags")},
        "invitation_created": True,
        "email_status": statuses.get(row.session_id, "delivery_unknown"),
        "email_verification_required": email_verification_required,
    } for row in sessions]


def create_invitations(db, owner, request, idempotency_key=None, *, job_id=None):
    if idempotency_key is not None and not KEY.fullmatch(idempotency_key):
        raise HTTPException(422, "Idempotency-Key must contain 1 to 128 supported characters.")
    key = f"client:{idempotency_key}" if idempotency_key else None
    # One short transaction per recruiter covers validation of replay state,
    # invitation rows and durable delivery jobs. Provider I/O is outside it.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:owner, 803))"), {"owner": owner})
    job = None
    selected = None
    repeat = False
    if job_id is not None:
        from .jobs import owned_job

        job = owned_job(db, owner, job_id, lock=True)
        repeat = request.repeat
        if request.candidate_id is not None:
            if request.candidate_emails:
                raise HTTPException(422, 'Select a candidate or provide email addresses.')
            selected = profile(db, owner, request.candidate_id, lock=True)
            request = SimpleNamespace(candidate_emails=[selected['email']])
        if repeat and (selected is None or not key):
            raise HTTPException(422, 'A repeat interview requires a selected candidate and an idempotency key.')
    role, description, emails, fingerprint = normalized_batch(request, job)
    if selected:
        identity = ['job-candidate', str(job_id), str(selected['id']), repeat]
        fingerprint = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    now = db.scalar(select(func.clock_timestamp()))
    db.execute(delete(requests).where(requests.c.recruiter_id == owner, requests.c.expires_at <= now))
    receipt = db.execute(select(requests).where(requests.c.recruiter_id == owner,
                                                requests.c.request_key == key)).mappings().first() if key else None
    if receipt and receipt["fingerprint"] != fingerprint:
        raise HTTPException(409, "This idempotency key was already used for a different invitation batch.")
    explicit_replay = receipt is not None
    if job and job['status'] != 'active' and not explicit_replay:
        raise HTTPException(409, 'Only active jobs can issue invitations.')
    if not receipt and not repeat:
        receipt = db.execute(
            select(requests).where(requests.c.recruiter_id == owner, requests.c.fingerprint == fingerprint,
                                   requests.c.batch_created_at > now - DUPLICATE_WINDOW)
            .order_by(requests.c.batch_created_at.desc()).limit(1)
        ).mappings().first()
    if receipt:
        rows = db.query(CandidateSession).filter(CandidateSession.recruiter_id == owner,
                                                  CandidateSession.session_id.in_(receipt["session_ids"])).all()
        indexed = {row.session_id: row for row in rows}
        if set(indexed) != set(receipt["session_ids"]):
            raise HTTPException(409, "Some sessions from this invitation batch are no longer available.")
        rows = [indexed[ident] for ident in receipt["session_ids"]]
    else:
        applications = {email: prepare_interview(db, owner, job_id, email, selected, repeat=repeat)
                        for email in sorted(emails)} if job else {}
        rows = [CandidateSession(session_id=str(uuid4()), recruiter_id=owner, role_name=role,
                                 job_description=description, email=email, status="PENDING",
                                 trust_score=100.0, proctor_flags=[]) for email in emails]
        db.add_all(rows)
        db.flush()
        if job:
            config = {key: job[key] for key in ('required_skills', 'competencies', 'difficulty', 'duration_minutes')}
            db.execute(insert(job_interviews), [
                {'session_id': row.session_id, 'job_id': job_id, 'recruiter_id': owner,
                 'job_version': job['version'], 'configuration': config} for row in rows
            ])
            for row in rows:
                link_interview(db, owner, job_id, applications[row.email], row.session_id)
        db.execute(insert(outbox), [{"session_id": row.session_id} for row in rows])
    if not explicit_replay and (key or not receipt):
        db.execute(insert(requests).values(
            recruiter_id=owner, request_key=key or "auto:" + uuid4().hex, fingerprint=fingerprint,
            session_ids=[row.session_id for row in rows],
            batch_created_at=receipt["batch_created_at"] if receipt else now, expires_at=now + REPLAY_WINDOW,
        ))
    result = serialize_sessions(db, rows)
    db.commit()
    return result


def dispatch_one(db, sender):
    now = func.clock_timestamp()
    with db.begin():
        db.execute(update(outbox).where(outbox.c.status == "submitting",
                                        outbox.c.updated_at < now - timedelta(minutes=2))
                   .values(status="delivery_unknown", updated_at=now))
        # Expired or already consumed links should not be emailed.
        db.execute(update(outbox).where(outbox.c.status == "queued", outbox.c.session_id.in_(
            select(CandidateSession.session_id).where(
                (CandidateSession.created_at <= now - REPLAY_WINDOW) | CandidateSession.is_used.is_(True))))
            .values(status="delivery_failed", updated_at=now))
        item = db.execute(select(outbox.c.session_id, CandidateSession.email, CandidateSession.role_name)
                          .join(CandidateSession, CandidateSession.session_id == outbox.c.session_id)
                          .where(outbox.c.status == "queued")
                          .order_by(outbox.c.updated_at, outbox.c.session_id).limit(1)
                          .with_for_update(of=outbox, skip_locked=True)).first()
        if not item:
            return False
        db.execute(update(outbox).where(outbox.c.session_id == item.session_id)
                   .values(status="submitting", updated_at=now))
    try:
        status, message_id = sender(item.email, item.session_id, item.role_name)
        if status not in {"provider_accepted", "delivery_failed", "delivery_unknown"}:
            status, message_id = "delivery_unknown", None
    except Exception:
        status, message_id = "delivery_unknown", None
    with db.begin():
        db.execute(update(outbox).where(outbox.c.session_id == item.session_id, outbox.c.status == "submitting")
                   .values(status=status, provider_message_id=message_id, updated_at=now))
    return True
