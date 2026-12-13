"""PostgreSQL admission for the one manually authorized Phase 8F interview."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta

from sqlalchemy import text

from dev.phase8f import (
    BudgetExhausted, CHAT_REQUEST_LIMIT, INPUT_RESERVATION_LIMIT, STAGE_LIMITS,
    PilotBudget, _wire_permit,
)
from dev.phase8f_prompts import PROFILE_VERSION


_current_session = ContextVar('phase8f_authorized_session', default=None)


@contextmanager
def pilot_session(authenticated_session_id):
    """Scope processing after normal candidate-session authorization."""
    token = _current_session.set(authenticated_session_id)
    try:
        yield
    finally:
        _current_session.reset(token)


class DurablePilotBudget(PilotBudget):
    def __init__(self, engine, session_id, *, minute_tokens=8000, minute_requests=30):
        if (engine.url.get_backend_name() != 'postgresql' or engine.url.host != '127.0.0.1'
                or engine.url.port != 5433 or engine.url.database not in ('hirepilot_dev', 'hirepilot_test')):
            raise ValueError('Pilot admission requires isolated loopback PostgreSQL.')
        super().__init__(optimized=True, minute_token_limit=minute_tokens, minute_request_limit=minute_requests)
        self.engine = engine
        self.identity = {'pilot': PROFILE_VERSION, 'session': session_id}

    def authorize(self, headroom):
        """Explicit operator action. Calls for the same session never reset state."""
        if headroom is None:
            raise BudgetExhausted('Verified quota is required for authorization.')
        headroom.verify_live(self)
        with self.engine.begin() as db:
            db.execute(text("""
                INSERT INTO phase8f_pilot (pilot_id, session_id, state, minute_tokens, minute_requests)
                SELECT :pilot, candidate.session_id, 'active', :tokens, :requests
                FROM candidate_sessions AS candidate
                WHERE candidate.session_id = :session AND NOT candidate.is_used
                    AND NOT EXISTS (SELECT 1 FROM interview_states WHERE session_id = :session)
                ON CONFLICT (pilot_id) DO NOTHING
            """), {**self.identity, 'tokens': self.minute_token_limit, 'requests': self.minute_request_limit})
            row = self._locked(db)
            if row is None or row.state != 'active' or row.session_id != self.identity['session']:
                raise BudgetExhausted('The single pilot cannot authorize this session.')

    def _locked(self, db):
        return db.execute(text("""
            SELECT session_id, state, minute_tokens, minute_requests FROM phase8f_pilot
            WHERE pilot_id = :pilot FOR UPDATE
        """), self.identity).one_or_none()

    def _halt(self, db):
        db.execute(text("""
            UPDATE phase8f_pilot SET state = 'halted'
            WHERE pilot_id = :pilot AND session_id = :session
        """), self.identity)

    def halt(self):
        with self.engine.begin() as db:
            self._halt(db)

    @contextmanager
    def _admission(self):
        if _current_session.get() != self.identity['session']:
            raise BudgetExhausted('Provider call outside the authorized candidate session.')
        failure = None
        with self.engine.begin() as db:
            row = self._locked(db)
            if row is None or row.state != 'active' or row.session_id != self.identity['session']:
                raise BudgetExhausted('The pilot is offline, halted, or bound to another session.')
            try:
                now, expired = db.execute(text("""
                    SELECT clock_timestamp(), EXISTS (SELECT 1 FROM interview_states
                    WHERE session_id = :session AND (expires_at <= clock_timestamp()
                        OR state ->> 'status' = 'TERMINATED'))
                """), self.identity).one()
                if expired:
                    raise BudgetExhausted('The interview has ended or the persisted deadline has passed.')
                yield db, row, now
            except BudgetExhausted as error:
                self._halt(db)
                failure = error
        if failure is not None:
            raise failure

    def _reserve(self, stage, input_units, audio_seconds=None):
        with self._admission() as (db, _, now):
            if stage not in STAGE_LIMITS or stage == 'speech_synthesis':
                raise BudgetExhausted('Unapproved pilot operation.')
            if type(input_units) is not int or not 0 <= input_units <= INPUT_RESERVATION_LIMIT:
                raise BudgetExhausted('Invalid pilot input reservation.')
            if stage == 'transcription' and (audio_seconds is None or not 0 < audio_seconds <= 45):
                raise BudgetExhausted('A measured recording of at most 45 seconds is required.')
            cap = 0 if stage == 'transcription' else self.completion_cap(stage)
            prior = db.execute(text("""
                SELECT stage, input_units, completion_tokens FROM phase8f_reservations WHERE pilot_id = :pilot
            """), self.identity).all()
            attempt = 1 + sum(entry.stage == stage for entry in prior)
            if (attempt > STAGE_LIMITS[stage]
                    or (cap and sum(entry.completion_tokens > 0 for entry in prior) >= CHAT_REQUEST_LIMIT)
                    or sum(entry.input_units for entry in prior) + input_units > INPUT_RESERVATION_LIMIT
                    or sum(entry.completion_tokens for entry in prior) + cap > self.completion_limit):
                raise BudgetExhausted('Durable pilot capacity exhausted.')
            db.execute(text("""
                INSERT INTO phase8f_reservations
                (pilot_id, stage, attempt, input_units, completion_tokens, audio_seconds, reserved_at)
                VALUES (:pilot, :stage, :attempt, :units, :cap, :audio, :now)
            """), {**self.identity, 'stage': stage, 'attempt': attempt, 'units': input_units,
                   'cap': cap, 'audio': audio_seconds, 'now': now})
        return attempt

    def reserve(self, stage, input_units=0):
        return self._reserve(stage, input_units)

    def reserve_measured_voice(self, duration_seconds):
        return self._reserve('transcription', 0, duration_seconds)

    def admit_wire(self, operation, input_units=None, completion_cap=None, audio_digest=None):
        permit = _wire_permit.get()
        with self._admission() as (db, limits, now):
            if (permit is None or permit.budget is not self or permit.operation != operation or permit.consumed
                    or (operation == 'chat' and (input_units, completion_cap) !=
                        (permit.input_units, permit.completion_cap))
                    or (operation == 'transcription' and
                        (permit.audio_digest is None or audio_digest != permit.audio_digest))):
                raise BudgetExhausted('Unexpected or repeated pilot wire request.')
            if operation == 'chat':
                count, tokens = db.execute(text("""
                    SELECT count(*), coalesce(sum(input_units + completion_tokens), 0)
                    FROM phase8f_reservations WHERE pilot_id = :pilot AND completion_tokens > 0
                        AND sent_at > :cutoff
                """), {**self.identity, 'cutoff': now - timedelta(seconds=60)}).one()
                if (count >= min(limits.minute_requests, self.minute_request_limit)
                        or tokens + input_units + completion_cap > min(limits.minute_tokens, self.minute_token_limit)):
                    raise BudgetExhausted('Durable minute capacity exhausted.')
            updated = db.execute(text("""
                UPDATE phase8f_reservations SET sent_at = :now WHERE pilot_id = :pilot
                    AND stage = :stage AND attempt = :attempt AND sent_at IS NULL
            """), {**self.identity, 'stage': permit.stage, 'attempt': permit.attempt, 'now': now})
            if updated.rowcount != 1:
                raise BudgetExhausted('The pilot reservation has already been used or is missing.')
        # Commit before network I/O. A crash or timeout does not refund this debit.
        permit.consumed = True
