"""Real JWT, router, PostgreSQL snapshots and deterministic interview providers."""

from concurrent.futures import ThreadPoolExecutor
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from backend.models import Recruiter
from backend.agents.job_configuration import JobConfiguredGraph
from evaluation.source import graph_namespace
from test_persistent_sessions import database, engine_for, pytestmark  # noqa: F401
from test_workflow_baseline import score


FIELDS = {
    'title': 'Synthetic Platform Engineer', 'department': 'Engineering', 'employment_type': 'full_time',
    'experience_requirements': 'Experience with tested services', 'location': 'Example City', 'work_arrangement': 'hybrid',
    'description': 'Develop reliable Python services.', 'required_skills': ['Python', 'PostgreSQL'],
    'competencies': ['Reliability', 'Testing'], 'difficulty': 'advanced', 'duration_minutes': 25,
}
PATH = '/recruiter/jobs'


def test_live_pilot_rejects_job_configuration_before_activation(workspace):
    from dev.phase8f_activation import require_reviewed_invitation
    from dev.phase8f_prompts import PILOT_EMAIL, PILOT_JD, PILOT_ROLE

    client, owner, _, worker = workspace
    job = create(client, owner, title=PILOT_ROLE, description=PILOT_JD, duration_minutes=25)
    assert transition(client, owner, job, 'active').status_code == 200
    result = client.post(f"{PATH}/{job['id']}/invitations", headers=owner, json={'candidate_emails': [PILOT_EMAIL]})
    assert result.status_code == 200
    with worker.engine.begin() as db:
        db.exec_driver_sql('''INSERT INTO candidate_sessions(session_id,recruiter_id,role_name,job_description,email)
                              VALUES (%s,%s,%s,%s,%s)''', ('fixture-unlinked', 'first', PILOT_ROLE, PILOT_JD, PILOT_EMAIL))
        require_reviewed_invitation(db, 'fixture-unlinked')
        with pytest.raises(SystemExit, match='without a job link'):
            require_reviewed_invitation(db, result.json()[0]['session_id'])
        assert db.exec_driver_sql('SELECT count(*) FROM phase8f_pilot').scalar_one() == 0


@pytest.fixture
def workspace(database):
    from backend import auth, database as storage
    from backend.services.jobs import router
    from backend.services.candidates import router as candidates_router
    from backend.services.review import router as review_router
    from backend.services.analytics import router as analytics_router
    from backend.services.recruiter_interviews import router as interview_reads

    _, _, worker = database
    app = FastAPI()
    app.include_router(router)
    app.include_router(candidates_router)
    app.include_router(review_router)
    app.include_router(analytics_router)
    app.include_router(interview_reads)

    def db():
        with Session(worker.engine) as session:
            yield session

    app.dependency_overrides[storage.get_db] = db
    with Session(worker.engine) as session:
        for owner in ('first', 'second'):
            session.add(Recruiter(id=owner, email=f'{owner}@example.test', hashed_password='fixture'))
        session.commit()
    headers = [{'Authorization': 'Bearer ' + auth.create_access_token({'sub': owner})} for owner in ('first', 'second')]
    with TestClient(app) as client:
        yield client, headers[0], headers[1], worker


def create(client, owner, **changes):
    result = client.post(PATH, headers=owner, json={**FIELDS, **changes})
    assert result.status_code == 201, result.text
    return result.json()


def transition(client, owner, job, status):
    return client.post(f"{PATH}/{job['id']}/status", headers=owner, json={'version': job['version'], 'status': status})


def test_jobs_validate_scope_and_search(workspace):
    client, owner, stranger, _ = workspace
    assert client.get(PATH).status_code == 401
    for invalid in ({'title': ' '}, {'duration_minutes': 9}, {'duration_minutes': '20'}, {'status': 'active'},
                    {'competencies': ['Python', 'python']}, {'difficulty': 'unsupported'}, {'title': 'bad\0title'}):
        assert client.post(PATH, headers=owner, json={**FIELDS, **invalid}).status_code == 422
    first = create(client, owner, title='Quality 100% Inspector')
    second = create(client, owner, title='Quality 1000 Inspector', department='Security')
    create(client, stranger, title='Quality 100% Manager')
    path = f"{PATH}/{first['id']}"
    assert 'recruiter_id' not in first
    assert client.get(path, headers=stranger).status_code == 404
    assert client.get(path + '/stats', headers=stranger).status_code == 404
    assert client.put(path, headers=stranger, json={**FIELDS, 'version': 1}).status_code == 404
    assert transition(client, stranger, first, 'active').status_code == 404
    assert client.post(path + '/invitations', headers=stranger, json={'candidate_emails': ['a@example.test']}).status_code == 404
    assert [item['id'] for item in client.get(PATH, headers=owner, params={'q': '100%'}).json()['items']] == [first['id']]
    assert client.get(PATH, headers=owner, params={'q': 'security'}).json()['items'][0]['id'] == second['id']
    assert client.get(PATH, headers=owner, params={'limit': 1}).json()['total'] == 2
    assert transition(client, owner, first, 'closed').status_code == 409
    assert transition(client, owner, first, 'active').status_code == 200
    assert [item['id'] for item in client.get(PATH, headers=owner, params={'status': 'active'}).json()['items']] == [first['id']]


def test_job_invitation_snapshot_drives_workflow_and_preserves_history(workspace):
    client, owner, _, worker = workspace
    draft = create(client, owner)
    path = f"{PATH}/{draft['id']}"
    invite = {'candidate_emails': ['synthetic@example.test']}
    headers = {**owner, 'Idempotency-Key': 'job-first-invite'}
    assert client.post(path + '/invitations', headers=headers, json=invite).status_code == 409
    active = transition(client, owner, draft, 'active').json()
    first = client.post(path + '/invitations', headers=headers, json=invite)
    assert first.status_code == 200, first.text
    row = first.json()[0]
    assert row['role_name'] == FIELDS['title'] and row['email_status'] == 'queued'
    revised = client.put(path, headers=owner, json={**FIELDS, 'version': active['version'],
                         'title': 'Updated title', 'competencies': ['Different topic'], 'duration_minutes': 60,
                         'description': 'Updated requirements'}).json()
    assert revised['version'] == active['version'] + 1
    assert client.post(path + '/invitations', headers=headers, json=invite).json() == [row]
    assert client.post(path + '/invitations', headers=headers, json={'candidate_emails': ['different@example.test']}).status_code == 409
    closed = transition(client, owner, revised, 'closed').json()
    assert client.post(path + '/invitations', headers=owner, json=invite).status_code == 409
    archived = transition(client, owner, closed, 'archived').json()
    assert client.post(path + '/invitations', headers=owner, json=invite).status_code == 409
    assert transition(client, owner, archived, 'active').status_code == 409
    assert client.post(path + '/invitations', headers=headers, json=invite).json() == [row]
    assert client.get(path + '/stats', headers=owner).json() == {'invited': 1, 'pending': 1, 'in_progress': 0, 'completed': 0, 'other': 0}

    worker.workflow.graph = JobConfiguredGraph(worker.workflow.graph, SimpleNamespace(**graph_namespace(worker.provider, compiled=True)))
    worker.provider.replies = ['{}', 'How would you test retry safety?']
    session = row['session_id']
    question = worker.call('start', SimpleNamespace(session_id=session, name='Synthetic Candidate',
                                                    email=invite['candidate_emails'][0], resume_text='Synthetic résumé'))
    state = worker.read(session).state
    assert state['competencies'] == FIELDS['competencies']
    assert state['job_description'] == FIELDS['description']
    assert state['job_configuration']['difficulty'] == 'advanced'
    assert len(worker.provider.calls) == 2
    guidance = json.loads(worker.provider.calls[-1]['messages'][1]['content'])['job_description']
    assert '"difficulty": "advanced"' in guidance and '"required_skills": ["Python", "PostgreSQL"]' in guidance
    with worker.engine.begin() as connection:
        assert connection.exec_driver_sql("SELECT extract(epoch FROM expires_at - started_at) FROM interview_states WHERE session_id=%s", (session,)).scalar_one() == 1500
    with pytest.raises(DBAPIError, match='snapshots are immutable'), worker.engine.begin() as connection:
        connection.exec_driver_sql('UPDATE job_interviews SET job_version=99 WHERE session_id=%s', (session,))
    assert client.get(path + '/stats', headers=owner).json()['in_progress'] == 1
    worker.provider.replies = [score(), 'How would you test failure recovery?', score()]
    question = worker.call('answer_text', session, question['turn_id'], 'Use idempotent operations.')
    worker.call('answer_text', session, question['turn_id'], 'Inject a failure and verify recovery.')
    assert client.get(path + '/stats', headers=owner).json()['completed'] == 1


def test_job_concurrent_updates_require_current_version(workspace):
    client, owner, _, _ = workspace
    draft = create(client, owner)
    path = f"{PATH}/{draft['id']}"
    def save(title):
        return client.put(path, headers=owner, json={**FIELDS, 'title': title, 'version': draft['version']})
    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(save, ['First update', 'Second update']))
    assert sorted(result.status_code for result in outcomes) == [200, 409]
    winner = next(result.json() for result in outcomes if result.status_code == 200)
    assert client.get(path, headers=owner).json()['title'] == winner['title']
    assert winner['version'] == 2


def test_job_migration_is_additive_and_repeatable(database, monkeypatch):
    from backend import db_migrations
    from backend.orm import Base

    port, _, _ = database
    schema = 'hp_jobs_upgrade_' + uuid4().hex
    root = engine_for(port)
    with root.begin() as db:
        db.exec_driver_sql(f'CREATE SCHEMA {schema}')
    root.dispose()
    engine = engine_for(port, schema)
    try:
        versions = db_migrations.MIGRATIONS
        with monkeypatch.context() as patch:
            patch.setattr(db_migrations, 'MIGRATIONS', versions[:3])
            db_migrations.upgrade(engine, Base.metadata)
        with engine.begin() as db:
            db.exec_driver_sql("INSERT INTO recruiters (id, email, hashed_password) VALUES ('owner','fixture@example.test','fixture')")
            db.exec_driver_sql("INSERT INTO candidate_sessions (session_id, recruiter_id, role_name, job_description) "
                               "VALUES ('legacy','owner','Historical','Historical description')")
            db.exec_driver_sql("INSERT INTO interview_states (session_id) VALUES ('legacy')")
            db.exec_driver_sql("INSERT INTO invitation_email_outbox (session_id) VALUES ('legacy')")
            db.exec_driver_sql("INSERT INTO invitation_requests VALUES ('owner','fixture',repeat('a',64),"
                               "'[\"legacy\"]',clock_timestamp(),clock_timestamp())")
            db.exec_driver_sql("INSERT INTO phase8f_pilot (pilot_id,session_id,state,minute_tokens,minute_requests) "
                               "VALUES ('phase8f.1-text-v1','legacy','halted',8000,30)")
            db.exec_driver_sql("INSERT INTO phase8f_reservations (pilot_id,stage,attempt,input_units,completion_tokens) "
                               "VALUES ('phase8f.1-text-v1','job_analysis',1,100,384)")

        def snapshot(db):
            return {table: db.exec_driver_sql(f'SELECT to_jsonb(t) FROM {table} t').all() for table in
                    ['recruiters', 'candidate_sessions', 'interview_states', 'invitation_requests',
                     'invitation_email_outbox', 'phase8f_pilot', 'phase8f_reservations']}

        with engine.begin() as db:
            before = snapshot(db)
        db_migrations.upgrade(engine, Base.metadata)
        with engine.begin() as db:
            ledger = db.exec_driver_sql('SELECT version, applied_at FROM hirepilot_schema_migrations ORDER BY version').all()
            assert tuple(row.version for row in ledger) == versions
        db_migrations.upgrade(engine, Base.metadata)
        with engine.begin() as db:
            assert snapshot(db) == before
            assert db.exec_driver_sql('SELECT version, applied_at FROM hirepilot_schema_migrations ORDER BY version').all() == ledger
            assert db.exec_driver_sql('SELECT count(*) FROM job_interviews').scalar_one() == 0
    finally:
        engine.dispose()
