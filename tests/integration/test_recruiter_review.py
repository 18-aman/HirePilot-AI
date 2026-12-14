from concurrent.futures import ThreadPoolExecutor

from test_candidates import CANDIDATES, active_job, add
from test_jobs import PATH, workspace  # noqa: F401
from test_persistent_sessions import database, pytestmark  # noqa: F401


def test_scoped_notes_history_and_concurrent_edit(workspace):
    client, owner, stranger, _ = workspace
    person = add(client, owner)
    job = active_job(client, owner)
    path = f"{CANDIDATES}/{person['id']}"
    app = client.post(path + '/applications', headers=owner, json={'job_id': job['id']}).json()
    assert client.post(path + '/notes', headers=owner, json={'body': ' '}).status_code == 422
    assert client.post(path + '/notes', headers=stranger, json={'body': 'Foreign note'}).status_code == 404
    first = client.post(path + '/notes', headers=owner, json={'body': '<script>example()</script>'}).json()
    second = client.post(path + '/notes', headers=owner, json={'body': 'Application note', 'application_id': app['id']}).json()
    assert first['application_id'] is None and second['application_id'] == app['id']
    assert first['author_id'] == 'first'
    note_path = path + '/notes/' + first['id']
    def edit(body):
        return client.put(note_path, headers=owner, json={'body': body, 'version': 1}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(edit, ('First edit', 'Second edit'))) == [200, 409]
    assert client.put(note_path, headers=stranger, json={'body': 'Foreign edit', 'version': 2}).status_code == 404
    assert client.post(note_path + '/archive', headers=owner, json={'version': 2}).json()['archived'] is True
    assert client.put(note_path, headers=owner, json={'body': 'Another edit', 'version': 3}).status_code == 409
    notes = client.get(path + '/notes', headers=owner).json()
    assert notes[0]['id'] == second['id'] and notes[1]['archived']
    timeline = client.get(path + '/activity', headers=owner).json()['items']
    assert [event['event'] for event in timeline] == ['note_archived', 'note_edited', 'note_created', 'note_created',
                                                       'application_created', 'candidate_created']
    assert timeline[2]['application_id'] == app['id'] and all(event['detail'] is None for event in timeline)
    assert client.get(path + '/activity', headers=stranger).status_code == 404
    assert client.get(path + '/activity', headers=owner, params={'limit': 1}).json()['more']


def test_tag_lifecycle_filtering_and_ownership(workspace):
    client, owner, stranger, _ = workspace
    person = add(client, owner)
    other = add(client, stranger)
    tags = '/recruiter/tags'
    tag = client.post(tags, headers=owner, json={'name': ' Test coverage ', 'color': 'blue'}).json()
    assert client.post(tags, headers=owner, json={'name': 'TEST COVERAGE'}).status_code == 409
    assert client.post(tags, headers=stranger, json={'name': 'TEST COVERAGE'}).status_code == 201
    assigned = f"{CANDIDATES}/{person['id']}/tags/{tag['id']}"
    assert client.put(assigned, headers=stranger, json={'assigned': True}).status_code == 404
    assert client.put(f"{CANDIDATES}/{other['id']}/tags/{tag['id']}", headers=stranger, json={'assigned': True}).status_code == 404
    for _ in range(2):
        assert client.put(assigned, headers=owner, json={'assigned': True}).status_code == 200
    assert client.get(CANDIDATES, headers=owner, params={'tag_id': tag['id']}).json()['total'] == 1
    base = tags + '/' + tag['id']
    assert client.post(base + '/archive', headers=owner, json={'version': 1}).status_code == 409
    assert client.put(base, headers=owner, json={'version': 1, 'name': 'Testing', 'color': None}).json()['version'] == 2
    assert client.put(assigned, headers=owner, json={'assigned': False}).status_code == 200
    assert client.post(base + '/archive', headers=owner, json={'version': 2}).json()['archived'] is True
    timeline = client.get(f"{CANDIDATES}/{person['id']}/activity", headers=owner).json()['items']
    assert [(item['event'], item['detail']) for item in timeline[:2]] == [('tag_removed', 'Testing'), ('tag_assigned', 'Test coverage')]


def test_explicit_decisions_reconsideration_and_shortlist_filter(workspace):
    client, owner, stranger, _ = workspace
    person = add(client, owner)
    job = active_job(client, owner)
    path = f"{CANDIDATES}/{person['id']}/applications"
    app = client.post(path, headers=owner, json={'job_id': job['id']}).json()
    endpoint = f"{path}/{app['id']}/status"
    def decide(status, version, reason=None):
        return client.post(endpoint, headers=owner, json={'status': status, 'version': version, 'reason': reason})
    assert decide('shortlisted', 1).status_code == 409
    assert decide('rejected', 1, 'Position closed').json()['decision'] == 'rejected'
    assert decide('under_review', 2).status_code == 422
    assert decide('under_review', 2, 'Position reopened').status_code == 200
    response = decide('shortlisted', 3, 'Recruiter review complete').json()
    assert response['progress'] == 'new'
    assert response['history'][-1]['reason'] == 'Recruiter review complete' and response['history'][-1]['actor_id'] == 'first'
    assert decide('withdrawn', 3).status_code == 409
    url = f"{PATH}/{job['id']}/review"
    assert client.get(url, headers=stranger).status_code == 404
    assert client.get(url, headers=owner, params={'shortlisted': True}).json()['items'][0]['candidate_id'] == person['id']
