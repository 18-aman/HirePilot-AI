import logging
from backend.timing import timed
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import (BigInteger, Column, DateTime, Interval, MetaData, String, Table,
                        func, literal, or_, select, update)
from sqlalchemy.dialects.postgresql import JSONB, insert
from .job_records import job_interviews


logger = logging.getLogger(__name__)

interview_states = Table(
    "interview_states", MetaData(),
    Column("session_id", String, primary_key=True),
    Column("state", JSONB),
    Column("version", BigInteger),
    Column("started_at", DateTime(timezone=True)),
    Column("expires_at", DateTime(timezone=True)),
    Column("updated_at", DateTime(timezone=True)),
    Column("lease_owner", String),
    Column("lease_until", DateTime(timezone=True)),
)


class InterviewLeaseConflict(Exception):
    """A different worker owns the lease or advanced the version."""


@dataclass
class InterviewSnapshot:
    state: dict | None
    version: int
    expires_at: datetime | None


@dataclass
class InterviewClaim(InterviewSnapshot):
    session_id: str
    owner: str


class PostgresInterviewRepository:
    """Serialize writes with expiring, version-fenced claims and short transactions."""

    def __init__(self, sessions_table, *, lease_seconds=180, wait_seconds=2):
        self.sessions = sessions_table
        self.lease_duration = literal(timedelta(seconds=lease_seconds), type_=Interval())
        self.wait_seconds = wait_seconds

    @staticmethod
    def job_configuration(db, session_id):
        return db.scalar(select(job_interviews.c.configuration).where(job_interviews.c.session_id == session_id))

    def recent_candidate_questions(self, db, session_id, recruiter_id, email, role):
        if not recruiter_id or not email or not role:
            return []
        table = self.sessions
        reports = db.scalars(
            select(table.c.transcript).where(
                table.c.session_id != session_id, table.c.recruiter_id == recruiter_id,
                func.lower(table.c.email) == email.strip().lower(), func.lower(table.c.role_name) == role.strip().lower(),
                table.c.status.in_(("COMPLETED", "INCOMPLETE")),
            ).order_by(table.c.created_at.desc(), table.c.session_id).limit(6)
        )
        questions = []
        for report in reports:
            for entry in report if isinstance(report, list) else ():
                question = entry.get("question") if isinstance(entry, dict) else None
                if isinstance(question, str) and question not in questions:
                    questions.append(question[:320])
                if len(questions) == 24:
                    return questions
        return questions

    @staticmethod
    def read(db, session_id):
        table = interview_states
        with db.begin():
            result = db.execute(select(table.c.state, table.c.version, table.c.expires_at)
                                .where(table.c.session_id == session_id)).one_or_none()
        return InterviewSnapshot(*result) if result is not None else None

    @contextmanager
    def claim(self, db, session_id, *, create=False, wait_seconds=None):
        table = interview_states
        owner = uuid4().hex
        wait_until = monotonic() + (self.wait_seconds if wait_seconds is None else wait_seconds)
        while True:
            with db.begin():
                if create:
                    db.execute(insert(table).from_select(
                        ["session_id"], select(self.sessions.c.session_id)
                        .where(self.sessions.c.session_id == session_id),
                    ).on_conflict_do_nothing(index_elements=[table.c.session_id]))
                result = db.execute(
                    update(table).where(table.c.session_id == session_id,
                                        or_(table.c.lease_owner.is_(None),
                                            table.c.lease_until <= func.clock_timestamp()))
                    .values(lease_owner=owner, lease_until=func.clock_timestamp() + self.lease_duration)
                    .returning(table.c.state, table.c.version, table.c.expires_at)
                ).one_or_none()
                found = result is not None or db.execute(select(table.c.session_id)
                                                         .where(table.c.session_id == session_id)).first()
            if not found:
                yield None
                return
            if result is not None:
                break
            if monotonic() >= wait_until:
                raise InterviewLeaseConflict
            sleep(0.05)

        try:
            yield InterviewClaim(*result, session_id=session_id, owner=owner)
        finally:
            # A stale worker can only release its own claim.
            try:
                if db.in_transaction():
                    db.rollback()
                with db.begin():
                    db.execute(update(table).where(table.c.session_id == session_id, table.c.lease_owner == owner)
                               .values(lease_owner=None, lease_until=None))
            except Exception:
                # Recovery can still take over when the lease expires.
                logger.warning("Could not release interview lease; it will expire")

    @timed("database_persistence")
    def save(self, db, claim, state, *, started_at=None, expires_at=None):
        table = interview_states
        values = dict(state=state, version=table.c.version + 1, updated_at=func.clock_timestamp(),
                      lease_until=func.clock_timestamp() + self.lease_duration)
        if started_at is not None:
            values.update(started_at=started_at, expires_at=expires_at)
        try:
            result = db.execute(
                update(table).where(table.c.session_id == claim.session_id, table.c.version == claim.version,
                                    table.c.lease_owner == claim.owner, table.c.lease_until > func.clock_timestamp())
                .values(**values).returning(table.c.version, table.c.expires_at)
            ).one_or_none()
            if result is None:
                raise InterviewLeaseConflict
            # Any candidate row changes (including the final report) commit with the snapshot.
            db.commit()
        except Exception:
            db.rollback()
            raise
        claim.state = state
        claim.version, claim.expires_at = result

    def due_sessions(self, db, limit=50):
        table = interview_states
        with db.begin():
            return list(db.execute(
                select(table.c.session_id).join(self.sessions, self.sessions.c.session_id == table.c.session_id)
                .where(self.sessions.c.status == "IN_PROGRESS", table.c.expires_at <= func.clock_timestamp(),
                       or_(table.c.lease_owner.is_(None), table.c.lease_until <= func.clock_timestamp()))
                .order_by(table.c.expires_at, table.c.session_id).limit(limit)
            ).scalars())
