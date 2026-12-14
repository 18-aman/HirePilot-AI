"""Persisted analytics and explicit, same-job comparison on PostgreSQL."""

from datetime import date, timedelta
import hashlib
import json

from test_candidates import CANDIDATES, active_job, add
from test_jobs import FIELDS, PATH, workspace  # noqa: F401
from test_persistent_sessions import database, pytestmark  # noqa: F401


def link(client, headers, candidate, job):
    response = client.post(f"{CANDIDATES}/{candidate['id']}/applications", headers=headers, json={'job_id': job['id']})
    assert response.status_code == 200, response.text
    return response.json()


def invite(client, headers, candidate, job, *, repeat=False):
    response = client.post(f"{PATH}/{job['id']}/invitations", headers={**headers, 'Idempotency-Key':
        f"{candidate['id']}-{job['id']}-{repeat}"}, json={'candidate_id': candidate['id'], 'repeat': repeat})
    assert response.status_code == 200, response.text
    return response.json()[0]['session_id']


def finish(worker, session, *, score=None, version='v1', status='COMPLETED'):
    turns = [{'competency': 'Testing', 'question': 'How do you test failure recovery?', 'answer': 'Use a deterministic fixture.',
              'status': 'scored' if score is not None else 'unscored', 'evaluation': None if score is None else {
                  'technical_correctness_rating': score, 'evaluation_method': 'fixture', 'evaluator_version': version,
                  'criterion_assessments': [{'criterion_id': 'testing', 'weight': 100, 'evidence': [{'quote': 'deterministic fixture'}]}],
              }}]
    with worker.engine.begin() as db:
        db.exec_driver_sql('''INSERT INTO interview_states(session_id,state,started_at,expires_at)
            VALUES (%s,'{"job_configuration":{"duration_minutes":25}}',clock_timestamp(),clock_timestamp()+interval '25 minutes')''', (session,))
        db.exec_driver_sql("UPDATE candidate_sessions SET status='IN_PROGRESS' WHERE session_id=%s", (session,))
        db.exec_driver_sql('UPDATE candidate_sessions SET status=%s,final_score=%s,transcript=%s WHERE session_id=%s',
                           (status, f'{score}/10' if score is not None else 'N/A', json.dumps(turns), session))


def test_dashboard_owner_scope_dates_distinct_profiles_and_repeat_interviews(workspace):
    client, owner, stranger, worker = workspace
    route = '/recruiter/analytics'
    empty = client.get(route, headers=owner).json()
    assert empty['metrics']['total_jobs'] == 0 and empty['metrics']['completion_rate'] is None
    assert empty['stages']['shortlisted'] == 0
    person = add(client, owner)
    first = active_job(client, owner)
    second = active_job(client, owner, title='Second job')
    app = link(client, owner, person, first)
    link(client, owner, person, second)
    status = f"{CANDIDATES}/{person['id']}/applications/{app['id']}/status"
    assert client.post(status, headers=owner, json={'status': 'under_review', 'version': 1}).status_code == 200
    assert client.post(status, headers=owner, json={'status': 'shortlisted', 'version': 2}).status_code == 200
    finish(worker, invite(client, owner, person, first), score=8)
    finish(worker, invite(client, owner, person, first, repeat=True), status='INCOMPLETE')
    result = client.get(route, headers=owner).json()
    assert result['metrics'] == {'total_jobs': 2, 'active_jobs': 2, 'candidates': 1, 'applications': 2,
        'invitations': 2, 'initialized': 2, 'completed': 1, 'completed_with_start': 1, 'terminal_missing_start': 0,
        'completion_rate': .5}
    assert result['stages']['shortlisted'] == 1 and result['stages']['no_decision'] == 1
    assert sum(row['completed'] for row in result['trend']) == 1
    assert 'private' not in str(result) and 'session_id' not in str(result)
    scoped = client.get(route, headers=owner, params={'job_id': second['id']}).json()
    assert scoped['metrics']['applications'] == 1 and scoped['metrics']['invitations'] == 0
    assert client.get(route, headers=stranger, params={'job_id': first['id']}).status_code == 404
    assert client.get(route, headers=stranger).json()['metrics']['candidates'] == 0
    previous = (date.today() - timedelta(days=7)).isoformat()
    historical = client.get(route, headers=owner, params={'start': previous, 'end': previous}).json()
    assert historical['metrics']['invitations'] == 0 and historical['trend'] == []
    assert client.get(route, headers=owner, params={'start': '2021-01-01', 'end': '2023-01-01'}).status_code == 422


def test_assessment_coverage_and_comparison_choose_explicit_attempts(workspace):
    client, owner, stranger, worker = workspace
    person = add(client, owner)
    other = add(client, owner, full_name='Other candidate', email='second@example.test')
    job = active_job(client, owner)
    first = link(client, owner, person, job)
    first_attempt = invite(client, owner, person, job)
    finish(worker, first_attempt, score=3, version='v1')
    edited = client.put(f"{PATH}/{job['id']}", headers=owner,
                        json={**FIELDS, 'version': job['version'], 'duration_minutes': 60})
    assert edited.status_code == 200, edited.text
    second_attempt = invite(client, owner, person, job, repeat=True)
    finish(worker, second_attempt, score=9, version='v2')
    second = link(client, owner, other, job)
    missing = invite(client, owner, other, job)
    finish(worker, missing, status='INCOMPLETE')
    another = link(client, owner, person, active_job(client, owner, title='Incompatible job'))
    note_path = f"{CANDIDATES}/{person['id']}/notes"
    assert client.post(note_path, headers=owner, json={'body': 'Selected application note', 'application_id': first['id']}).status_code == 201
    assert client.post(note_path, headers=owner, json={'body': 'Other job note', 'application_id': another['id']}).status_code == 201
    coverage = client.get('/recruiter/analytics/assessments', headers=owner, params={'job_id': job['id']})
    assert coverage.status_code == 200, coverage.text
    result = coverage.json()
    assert result['coverage']['numeric_overall'] == 2 and result['coverage']['missing_overall'] == 1
    assert result['coverage']['unscored_turns'] == 1 and result['coverage']['scored_with_criterion_evidence'] == 2
    assert {item['version'] for item in result['methods']} == {'v1','v2'}
    assert sorted(bin for group in result['groups'] for bin in group['overall']) == ['3','9']
    url = f"{PATH}/{job['id']}"
    available = client.get(f"{url}/comparison-options/{first['id']}/attempts", headers=owner).json()
    assert len(available['items']) == 2 and first_attempt not in str(available)
    reference = lambda session: hashlib.sha256(session.encode()).hexdigest()
    compare = url + '/comparison'
    def pick(*entries, headers=owner):
        return client.post(compare, headers=headers, json={'selections': list(entries)})
    choice = {'application_id': first['id'], 'reference': reference(first_attempt)}
    selected = pick(choice, {'application_id': second['id'], 'reference': reference(missing)})
    assert selected.status_code == 200, selected.text
    comparison = selected.json()
    assert comparison['items'][0]['attempt']['score'] == 3 and comparison['items'][1]['attempt']['score'] is None
    assert comparison['items'][0]['attempt']['configuration']['duration_minutes'] != comparison['items'][1]['attempt']['configuration']['duration_minutes']
    assert 'Interview settings differ' in comparison['warnings']
    assert [note['body'] for note in comparison['items'][0]['notes']] == ['Selected application note']
    assert first_attempt not in str(comparison) and 'deterministic fixture' in str(comparison)
    assert any('versions differ' in note for note in comparison['warnings'])
    assert pick({'application_id': first['id']}).json()['items'][0]['attempt'] is None
    assert pick({'application_id': first['id'], 'reference': reference(missing)}).status_code == 404
    assert pick({'application_id': another['id']}).status_code == 404
    assert pick(choice, headers=stranger).status_code == 404
    assert pick(choice, choice).status_code == 422
