"""Explicit, fail-closed entry point for a later approved run."""

from datetime import datetime
from getpass import getpass
import json
import os
import sys
from uuid import UUID

from redis import Redis
from sqlalchemy import text

from dev.phase8f import BudgetExhausted, serve_metered
from dev.phase8f_audio import decoder_path
from dev.phase8f_ledger import DurablePilotBudget
from dev.phase8f_prompts import PILOT_EMAIL, PILOT_JD, PILOT_ROLE
from dev.phase8f_transport import DailyHeadroom, bind_text_pilot, guarded_groq


def verified_quota(path):
    try:
        snapshot = json.loads(path.read_text(encoding='utf-8-sig'))
        snapshot['valid_until'] = datetime.fromisoformat(snapshot['valid_until'])
        return DailyHeadroom(**snapshot)
    except (OSError, TypeError, ValueError, KeyError):
        raise SystemExit('Live pilot remains offline. A valid verified quota snapshot is required.') from None


def require_reviewed_invitation(db, session_id):
    fixture = db.execute(text("""
        SELECT s.role_name, s.job_description, s.email,
               EXISTS (SELECT 1 FROM job_interviews j WHERE j.session_id = s.session_id) AS job_linked
        FROM candidate_sessions s WHERE s.session_id = :session
    """), {'session': session_id}).one_or_none()
    if (fixture is None or fixture.job_linked or fixture.role_name != PILOT_ROLE
            or fixture.job_description != PILOT_JD or fixture.email != PILOT_EMAIL):
        raise SystemExit('Live pilot requires the reviewed synthetic invitation without a job link.')


def launch(quota_path):
    # Construction and validation make no remote request. Authorization happens only after explicit approval.
    quota = verified_quota(quota_path)
    if not sys.stdin.isatty():
        raise SystemExit('Live pilot requires interactive final approval.')
    if input('After final approval and organization-wide quota verification, type APPROVE ONE LIVE PILOT: ') != 'APPROVE ONE LIVE PILOT':
        raise SystemExit('Live pilot remains offline.')

    try:
        if not decoder_path().is_file():
            raise OSError
    except (OSError, ImportError, KeyError):
        raise SystemExit('Live pilot requires the pinned local audio decoder.') from None

    os.environ["HIREPILOT_QUESTION_VARIETY"] = "off"
    from backend import main
    from backend.database import engine
    from dev.hirepilot import REDIS_URL

    try:
        session_id = str(UUID(getpass('Existing synthetic local invitation token: ')))
        budget = DurablePilotBudget(engine, session_id)
        quota.verify_live(budget, halt=False)
    except (ValueError, BudgetExhausted):
        raise SystemExit('Live pilot remains offline. Check the invitation and verified quota.') from None
    with engine.connect() as db:
        version = db.exec_driver_sql("SELECT version FROM hirepilot_schema_migrations "
                                     "WHERE version = '0003_phase8f_pilot'").scalar_one_or_none()
        if version is None:
            raise SystemExit('Run the isolated migration before authorizing this pilot.')
        require_reviewed_invitation(db, session_id)
    with Redis.from_url(REDIS_URL, socket_connect_timeout=2, socket_timeout=2) as cache:
        cache.ping()

    api_key = getpass('Existing Groq Free-plan API key: ').strip()
    if not api_key:
        raise SystemExit('Live pilot remains offline.')
    try:
        with guarded_groq(api_key, budget, headroom=quota) as client:
            budget.authorize(quota)
            bind_text_pilot(main, budget, client)
            serve_metered(main.app, mode='live')
    except BudgetExhausted as error:
        raise SystemExit(str(error)) from None
