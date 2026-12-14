"""Candidate identity, applications, and interview history on isolated PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from types import SimpleNamespace
from uuid import uuid4

from backend.agents.job_configuration import JobConfiguredGraph
from backend.schemas import CreateSessionRequest
from backend.services.invitations import create_invitations
from evaluation.source import graph_namespace
from sqlalchemy.orm import Session
from test_jobs import PATH, create, transition, workspace  # noqa: F401
from test_persistent_sessions import database, engine_for, pytestmark  # noqa: F401
from test_workflow_baseline import score


CANDIDATES = '/recruiter/candidates'
FIELDS = {'full_name': 'Synthetic Candidate', 'email': 'Candidate@example.test', 'current_role': 'Engineer',
          'technical_skills': ['Python']}


def add(client, owner, **fields):
    response = client.post(CANDIDATES, headers=owner, json={**FIELDS, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def active_job(client, owner, **fields):
    drafted = create(client, owner, **fields)
    response = transition(client, owner, drafted, 'active')
    assert response.status_code == 200, response.text
    return response.json()


def test_candidate_duplicate_is_owner_scoped_and_edits_are_versioned(workspace):
    client, owner, stranger, _ = workspace
    assert client.get(CANDIDATES).status_code == 401
    candidate = add(client, owner)
    assert candidate['email'] == 'candidate@example.test'
    assert add(client, stranger)['id'] != candidate['id']
    assert client.post(CANDIDATES, headers=owner, json={**FIELDS, 'email': ' CANDIDATE@example.test '}).status_code == 409
    for invalid in ({'full_name': ''}, {'email': 'invalid'}, {'phone': 'letters'}, {'technical_skills': ['Python','python']}):
        assert client.post(CANDIDATES, headers=owner, json={**FIELDS, **invalid}).status_code == 422
    path = f"{CANDIDATES}/{candidate['id']}"
    assert client.get(path, headers=stranger).status_code == 404
    assert client.get(path + '/applications', headers=stranger).status_code == 404
    assert client.put(path, headers=stranger, json={**FIELDS, 'version': 1}).status_code == 404
    assert client.post(path + '/archive', headers=stranger, json={'version': 1}).status_code == 404

    def edit(name):
        return client.put(path, headers=owner, json={**FIELDS, 'full_name': name, 'version': 1})
    with ThreadPoolExecutor(max_workers=2) as workers:
        replies = list(workers.map(edit, ['First update', 'Second update']))
    assert sorted(reply.status_code for reply in replies) == [200, 409]
    winner = next(reply.json() for reply in replies if reply.status_code == 200)
    assert client.get(path, headers=owner).json() == winner
    add(client, owner, full_name='Second Candidate', email='second@example.test')
    q = client.get(CANDIDATES, headers=owner, params={'q': 'ENGINEER', 'limit': 1}).json()
    assert q['total'] == 2 and len(q['items']) == 1 and 'phone' not in q['items'][0]
    assert client.get(CANDIDATES, headers=owner, params={'offset': 2}).json()['items'] == []
    assert client.post(path + '/archive', headers=owner, json={'version': 2}).status_code == 200
    assert client.get(CANDIDATES, headers=owner, params={'status': 'archived'}).json()['total'] == 1


def test_application_history_keeps_recruitment_decisions_separate_and_supports_repeat(workspace):
    client, owner, stranger, worker = workspace
    person = add(client, owner)
    job = active_job(client, owner, competencies=['Testing'])
    other_job = active_job(client, owner, title='Other job')
    path = f"{CANDIDATES}/{person['id']}/applications"
    first = client.post(path, headers=owner, json={'job_id': job['id'], 'source': 'referral'}).json()
    assert first['source'] == 'referral' and first['progress'] == 'new'
    assert client.post(path, headers=owner, json={'job_id': job['id']}).json()['id'] == first['id']
    assert client.post(path, headers=owner, json={'job_id': other_job['id']}).status_code == 200
    assert client.get(CANDIDATES, headers=owner, params={'job_id': job['id']}).json()['total'] == 1
    decision = f"{path}/{first['id']}/status"
    assert client.post(decision, headers=stranger, json={'version': 1, 'status': 'under_review'}).status_code == 404
    assert client.post(decision, headers=owner, json={'version': 1, 'status': 'shortlisted'}).status_code == 409
    review = client.post(decision, headers=owner, json={'version': 1, 'status': 'under_review'}).json()
    invite_path = f"{PATH}/{job['id']}/invitations"
    invite_headers = {**owner, 'Idempotency-Key': 'first'}
    selection = {'candidate_id': person['id']}
    response = client.post(invite_path, headers=invite_headers, json=selection)
    assert response.status_code == 200, response.text
    invitation = response.json()[0]
    assert invitation['email_status'] == 'queued'
    assert client.post(invite_path, headers=invite_headers, json=selection).json()[0]['session_id'] == invitation['session_id']
    assert client.post(invite_path, headers={**owner, 'Idempotency-Key': 'repeat'}, json={**selection, 'repeat': True}).status_code == 409

    worker.workflow.graph = JobConfiguredGraph(worker.workflow.graph, SimpleNamespace(**graph_namespace(worker.provider, compiled=True)))
    worker.provider.replies = ['{}', 'How do you test retries?', score(3)]
    session = invitation['session_id']
    question = worker.call('start', SimpleNamespace(session_id=session, name='Synthetic Candidate',
                                                   email=person['email'], resume_text='Synthetic résumé.'))
    worker.call('answer_text', session, question['turn_id'], 'Use a fake dependency.')
    applications = client.get(path, headers=owner).json()
    assert len(applications) == 2
    applied = next(item for item in applications if item['id'] == first['id'])
    assert applied['decision'] == 'under_review' and applied['version'] == review['version']
    assert applied['progress'] == 'interview_completed'
    assert [event['status'] for event in applied['history']] == ['new','under_review','invited','interview_in_progress','interview_completed']
    assert applied['interviews'][0]['reference'] == hashlib.sha256(session.encode()).hexdigest()
    assert session not in str(applications)
    repeat = client.post(invite_path, headers={**owner, 'Idempotency-Key': 'repeat'}, json={**selection, 'repeat': True})
    assert repeat.status_code == 200 and repeat.json()[0]['session_id'] != session
    assert client.post(decision, headers=owner, json={'version': review['version'], 'status': 'shortlisted'}).status_code == 200
    assert client.post(f"{CANDIDATES}/{person['id']}/archive", headers=owner, json={'version': 1}).status_code == 200
    archived = next(item for item in client.get(path, headers=owner).json() if item['id'] == first['id'])
    assert len(archived['interviews']) == 2 and archived['decision'] == 'shortlisted'


def test_job_email_invite_creates_one_profile_and_legacy_invitation_stays_unlinked(workspace):
    client, owner, _, worker = workspace
    job = active_job(client, owner)
    endpoint = f"{PATH}/{job['id']}/invitations"
    for key in ('first', 'second'):
        response = client.post(endpoint, headers={**owner, 'Idempotency-Key': key},
                               json={'candidate_emails': ['PERSON@example.test']})
        assert response.status_code == 200
    page = client.get(CANDIDATES, headers=owner).json()
    assert page['total'] == 1 and page['items'][0]['full_name'] == ''
    with Session(worker.engine) as db:
        legacy = create_invitations(db, 'first', CreateSessionRequest(role_name='Legacy',
            job_description='Legacy invitation', candidate_emails=['person@example.test']))[0]
    rows = client.get(f"{CANDIDATES}/{page['items'][0]['id']}/applications", headers=owner).json()
    assert len(rows) == 1 and len(rows[0]['interviews']) == 1
    assert legacy['session_id'] not in str(rows)


def test_candidate_migration_preserves_preexisting_job_interviews(database, monkeypatch):
    from backend import db_migrations
    from backend.orm import Base

    port, _, _ = database
    schema = 'hp_candidates_upgrade_' + uuid4().hex
    root = engine_for(port)
    with root.begin() as connection:
        connection.exec_driver_sql(f'CREATE SCHEMA {schema}')
    root.dispose()
    engine = engine_for(port, schema)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(db_migrations, 'MIGRATIONS', db_migrations.MIGRATIONS[:-1])
            db_migrations.upgrade(engine, Base.metadata)
        with engine.begin() as db:
            db.exec_driver_sql("INSERT INTO recruiters (id,email,hashed_password) VALUES ('owner','role@example.test','fixture')")
            db.exec_driver_sql("INSERT INTO candidate_sessions (session_id,recruiter_id,role_name,job_description,status) "
                               "VALUES ('historical','owner','Role','Historical job','COMPLETED')")
            job = db.exec_driver_sql("""INSERT INTO recruiter_jobs(id,recruiter_id,title,employment_type,work_arrangement,
                description,required_skills,competencies,difficulty,duration_minutes) VALUES (gen_random_uuid(),'owner','Role',
                'full_time','remote','Historical job','[]','["Testing"]','intermediate',40) RETURNING id""").scalar_one()
            db.exec_driver_sql("INSERT INTO job_interviews VALUES ('historical',%s,'owner',1,'{}')", (job,))
            before = db.exec_driver_sql('SELECT to_jsonb(t) FROM job_interviews t').scalar_one()
        db_migrations.upgrade(engine, Base.metadata)
        with engine.begin() as db:
            ledger = db.exec_driver_sql('SELECT * FROM hirepilot_schema_migrations ORDER BY version').all()
        db_migrations.upgrade(engine, Base.metadata)
        with engine.begin() as db:
            assert db.exec_driver_sql('SELECT to_jsonb(t) FROM job_interviews t').scalar_one() == before
            assert db.exec_driver_sql('SELECT count(*) FROM candidate_profiles').scalar_one() == 0
            assert db.exec_driver_sql('SELECT * FROM hirepilot_schema_migrations ORDER BY version').all() == ledger
    finally:
        engine.dispose()
