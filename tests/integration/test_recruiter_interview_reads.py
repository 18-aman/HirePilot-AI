import hashlib

from test_jobs import workspace  # noqa: F401
from test_persistent_sessions import database, pytestmark  # noqa: F401


def test_compact_interview_reads_keep_transcripts_out_of_lists_and_scope_reports(workspace):
    client, owner, stranger, worker = workspace
    with worker.engine.begin() as db:
        db.exec_driver_sql('''INSERT INTO candidate_sessions(session_id,recruiter_id,role_name,job_description,status,resume_text,transcript)
            VALUES ('fixture-session','first','Fixture','Synthetic job','COMPLETED','Private synthetic resume',
            '[{"question":"Synthetic test question","answer":"Synthetic test response"}]')''')
    root = '/recruiter/interviews'
    assert client.get(root + '/summaries').status_code == 401
    summary = client.get(root + '/summaries', headers=owner).json()
    reference = hashlib.sha256(b'fixture-session').hexdigest()
    assert len(summary) == 1 and summary[0]['reference'] == reference
    assert not {'session_id', 'job_description', 'transcript', 'resume_text'}.intersection(summary[0])
    assert client.get(root + '/summaries', headers=stranger).json() == []
    assert client.get(root + '/reports/' + reference, headers=stranger).status_code == 404
    report = client.get(root + '/reports/' + reference, headers=owner).json()
    assert report['transcript'][0]['answer'] == 'Synthetic test response'
    assert not {'session_id', 'resume_text'}.intersection(report)
