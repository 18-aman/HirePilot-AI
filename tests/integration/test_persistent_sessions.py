"""Real storage tests. Only the dedicated synthetic database on loopback is supported."""

import multiprocessing
import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import create_engine, event, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend import schemas
from backend.db_migrations import upgrade
from backend.agents.evaluator_config import ConfiguredEvaluator, ORIGINAL_VERSION
from backend.agents.rubric_scoring import RubricInterviewGraph
from backend.models import CandidateSession
from backend.orm import Base
from backend.services.interview import InterviewWorkflow
from backend.services.interview_repository import (
    InterviewLeaseConflict, PostgresInterviewRepository, interview_states,
)
from backend.services.question_audio import QuestionAudio
from backend.services.resume_pdf import extract_resume
from conftest import Provider
from evaluation.source import graph_namespace, source_namespace
from test_candidate_api_hardening import pdf
from test_workflow_baseline import score
from test_rubric_scoring import configured_scope, scoped_decision


pytestmark = pytest.mark.integration


def engine_for(port, schema=None):
    options = {"options": f"-c search_path={schema}"} if schema else {}
    return create_engine(f"postgresql+psycopg2://hirepilot_test@127.0.0.1:{port}/hirepilot_test",
                         connect_args={**options, "connect_timeout": 3}, hide_parameters=True)


class Worker:
    def __init__(self, port, schema, replies=(), cache=None):
        self.engine = engine_for(port, schema)
        self.repository = PostgresInterviewRepository(CandidateSession.__table__)
        self.provider = Provider()
        self.provider.replies = list(replies)
        self.audio_calls = 0
        graph = graph_namespace(self.provider, compiled=True)["interview_graph"]
        self.workflow = InterviewWorkflow(
            self.repository, graph, CandidateSession, SimpleNamespace(),
            QuestionAudio(SimpleNamespace(generate_audio=self.synthesize), cache),
        )

    async def synthesize(self, question):
        self.audio_calls += 1
        with NamedTemporaryFile(suffix=".mp3", delete=False) as file:
            file.write(b"synthetic-media")
            return Path(file.name)

    def call(self, method, *args):
        with Session(self.engine) as db:
            return getattr(self.workflow, method)(*args, db)

    def start(self, session_id, *, consent=False):
        request = SimpleNamespace(session_id=session_id, name="Synthetic Candidate",
                                  email="case@example.invalid", resume_text="Synthetic resume.", proctor_consent=consent)
        return self.call("start", request)

    def read(self, session_id):
        with Session(self.engine) as db:
            return self.repository.read(db, session_id)


@pytest.fixture
def database():
    port = os.getenv("HIREPILOT_TEST_POSTGRES_PORT")
    if not port:
        pytest.skip("Isolated PostgreSQL was not configured")
    port = int(port)
    schema = "hp_phase4_" + uuid4().hex
    engine = engine_for(port)
    with engine.begin() as connection:
        connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
    engine.dispose()
    worker = Worker(port, schema)
    # Seed a pre-migration record, then verify that migration neither rewrites nor removes it.
    Base.metadata.create_all(worker.engine)
    with Session(worker.engine) as db:
        db.add(CandidateSession(session_id="historical", role_name="Historical fixture",
                                job_description="Synthetic historical metadata",
                                status="COMPLETED", final_score="7.0/10", is_used=True,
                                transcript=[{"question": "Historical fixture?", "answer": "Historical answer."}]))
        db.commit()
    upgrade(worker.engine, Base.metadata)
    upgrade(worker.engine, Base.metadata)
    with Session(worker.engine) as db:
        historical = db.get(CandidateSession, "historical")
        assert historical.final_score == "7.0/10" and len(historical.transcript) == 1
    yield port, schema, worker
    worker.engine.dispose()


def invite(worker):
    session_id = str(uuid4())
    with Session(worker.engine) as db:
        db.add(CandidateSession(session_id=session_id, role_name="Synthetic role",
                                job_description="Synthetic Python role", email="case@example.invalid"))
        db.commit()
    return session_id


def begin(worker):
    session_id = invite(worker)
    worker.provider.replies[:] = ["{}", "{}", "Synthetic match",
                                 '{"competencies":["A","B","C","D","E"]}', "First question?"]
    return session_id, worker.start(session_id)


def test_proctored_session_ends_on_tab_switch_or_repeated_face_observations(database, monkeypatch):
    from backend.services import interview
    from backend.services.candidate_voice import CandidateVoicePolicy

    _, _, worker = database
    worker.workflow.voice_policy = CandidateVoicePolicy.from_environment({"HIREPILOT_CANDIDATE_VOICE": "fixture"})
    instant = datetime.now(timezone.utc)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant if tz else instant.replace(tzinfo=None)

    monkeypatch.setattr(interview, "datetime", Clock)
    for reason in ("tab_switch", "left_fullscreen", "multiple_faces_client", "head_turned_client", "multiple_faces"):
        session_id = invite(worker)
        worker.provider.replies[:] = ["{}", "{}", "Synthetic match",
                                     '{"competencies":["A","B","C","D","E"]}', "First question?"]
        worker.start(session_id, consent=True)
        if reason != "multiple_faces":
            result = worker.call("event", session_id, reason)
            flag = "SUSTAINED_HEAD_TURN_CLIENT" if reason == "head_turned_client" else reason.upper()
        else:
            flag = "MULTIPLE_FACES_OBSERVED"
            with Session(worker.engine) as db:
                assert worker.workflow.proctor(session_id, 0, [flag], db)["status"] == "success"
                for expected in ("success", "success", "terminated"):
                    instant += timedelta(seconds=5)
                    result = worker.workflow.proctor(session_id, 0, [flag], db, camera_frame=True)
                    assert result["status"] == expected
        assert result["reason"] == reason
        with Session(worker.engine) as db:
            row = db.get(CandidateSession, session_id)
            assert row.status == "INCOMPLETE"
            assert row.final_score == "N/A"
            assert flag in row.proctor_flags


def test_out_of_frame_requires_continuous_agreement_between_detectors(database, monkeypatch):
    from backend.services import interview
    from backend.services.candidate_voice import CandidateVoicePolicy

    _, _, worker = database
    worker.workflow.voice_policy = CandidateVoicePolicy.from_environment({"HIREPILOT_CANDIDATE_VOICE": "fixture"})
    session_id = invite(worker)
    worker.provider.replies[:] = ["{}", "{}", "Synthetic match",
                                 '{"competencies":["A","B","C","D","E"]}', "First question?"]
    worker.start(session_id, consent=True)
    instant = datetime.now(timezone.utc)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant if tz else instant.replace(tzinfo=None)

    monkeypatch.setattr(interview, "datetime", Clock)
    with Session(worker.engine) as db:
        def observe(flags, local, after=2):
            nonlocal instant
            instant += timedelta(seconds=after)
            return worker.workflow.proctor(session_id, 0, flags, db, camera_frame=True, local_face_absent=local)

        assert observe(["NO_FACE_OBSERVED"], False)["camera_missing_seconds"] == 0
        assert observe(["FACE_PROFILE_OBSERVED"], True)["camera_missing_seconds"] == 0
        assert observe(["NO_FACE_OBSERVED"], True)["camera_missing_seconds"] == 0
        assert observe(["NO_FACE_OBSERVED"], True)["camera_missing_seconds"] == 2
        assert observe(["NO_FACE_OBSERVED"], True, after=6)["camera_missing_seconds"] == 0
        assert observe([], False)["observations"] == []
        for seconds in range(0, 12, 2):
            assert observe(["NO_FACE_OBSERVED"], True)["camera_missing_seconds"] == seconds
        assert observe(["NO_FACE_OBSERVED"], True)["reason"] == "face_out_of_frame"
        row = db.get(CandidateSession, session_id)
        assert row.status == "INCOMPLETE"
        assert row.final_score == "N/A"
        assert "FACE_OUT_OF_FRAME" in row.proctor_flags


def phase8f_headroom():
    from dev.phase8f_transport import DailyHeadroom

    return DailyHeadroom(22, 68896, 1, 45, 45, datetime.now(timezone.utc) + timedelta(hours=1),
                         chat_minute_requests=30, chat_minute_tokens=8000, whisper_minute_requests=20,
                         free_combined_tpm_verified=True)


def probe_phase8f_worker_after_restart(port, schema, session_id, output):
    from dev.phase8f import BudgetExhausted
    from dev.phase8f_ledger import DurablePilotBudget, pilot_session

    engine = engine_for(port, schema)
    try:
        replacement = DurablePilotBudget(engine, session_id)
        replacement.authorize(phase8f_headroom())
        with pilot_session(session_id), replacement.dispatch('job_analysis', 100):
            replacement.admit_wire('chat', 100, replacement.completion_cap('job_analysis'))
        output.put('unexpected wire admission')
    except BudgetExhausted as error:
        output.put(str(error))
    finally:
        engine.dispose()


def test_phase8f_concurrent_authorization_is_single_use(database):
    from dev.phase8f import BudgetExhausted
    from dev.phase8f_ledger import DurablePilotBudget, pilot_session

    _, _, worker = database
    budgets = [DurablePilotBudget(worker.engine, invite(worker)) for _ in range(2)]

    def authorize(budget):
        try:
            budget.authorize(phase8f_headroom())
        except BudgetExhausted:
            return None
        return budget

    with ThreadPoolExecutor(max_workers=2) as pool:
        winners = [winner for winner in pool.map(authorize, budgets) if winner is not None]
    assert len(winners) == 1
    winner = winners[0]
    winner.authorize(phase8f_headroom())
    session_id = winner.identity['session']
    with pytest.raises(BudgetExhausted, match='outside'), pilot_session('different-session'):
        winner.reserve('job_analysis', 100)
    with pilot_session(session_id):
        assert winner.reserve('job_analysis', 100) == 1
    winner.halt()
    with pytest.raises(BudgetExhausted, match='cannot authorize'):
        winner.authorize(phase8f_headroom())


def test_phase8f_worker_replacement_preserves_ambiguous_debits_and_minute_window(database):
    import httpx
    from groq import APIConnectionError
    from dev.phase8f import bounded_chat
    from dev.phase8f_ledger import DurablePilotBudget, pilot_session
    from dev.phase8f_transport import guarded_groq
    from backend.agents import prompts

    port, schema, worker = database
    session_id = invite(worker)
    initial = DurablePilotBudget(worker.engine, session_id, minute_requests=1)
    initial.authorize(phase8f_headroom())
    attempts = []

    def unknown(request):
        attempts.append(request.method)
        raise httpx.ReadTimeout('synthetic ambiguous timeout', request=request)

    def dispatch(client, budget):
        return bounded_chat(client.chat.completions.create, budget)(
            model='openai/gpt-oss-20b', messages=[
                {'role': 'system', 'content': prompts.CANDIDATE_PROFILING_PROMPT},
                {'role': 'user', 'content': 'Synthetic resume evidence'},
            ],
        )

    with pilot_session(session_id), guarded_groq('test', initial, transport=httpx.MockTransport(unknown)) as client:
        with pytest.raises(APIConnectionError):
            dispatch(client, initial)

    context = multiprocessing.get_context('spawn')
    messages = context.Queue()
    replacement = context.Process(target=probe_phase8f_worker_after_restart,
                                  args=(port, schema, session_id, messages))
    replacement.start()
    try:
        assert 'minute capacity' in messages.get(timeout=20)
        replacement.join(timeout=10)
        assert replacement.exitcode == 0
    finally:
        if replacement.is_alive():
            replacement.terminate()
            replacement.join()
        messages.close()

    restarted_engine = engine_for(port, schema)
    try:
        with restarted_engine.begin() as db:
            reservations = db.exec_driver_sql('SELECT stage, input_units, completion_tokens, sent_at IS NOT NULL '
                                              'FROM phase8f_reservations ORDER BY reserved_at').all()
            assert reservations[0][0] == 'resume_analysis' and reservations[0][1] > 0
            assert reservations[0][2:] == (512, True)
            assert reservations[1] == ('job_analysis', 100, 384, False)
            assert db.exec_driver_sql('SELECT state FROM phase8f_pilot').scalar_one() == 'halted'
        assert attempts == ['POST']
    finally:
        restarted_engine.dispose()


def test_phase8f_whisper_attempt_is_durable_after_unknown_outcome(database):
    import httpx
    from groq import APIConnectionError
    from dev.phase8f import BudgetExhausted
    from dev.phase8f_ledger import DurablePilotBudget, pilot_session
    from dev.phase8f_transport import bounded_whisper, guarded_groq
    from test_phase8f_audio import silent_wav

    port, schema, worker = database
    session_id = invite(worker)
    attempt = DurablePilotBudget(worker.engine, session_id)
    attempt.authorize(phase8f_headroom())
    audio = {'model': 'whisper-large-v3', 'file': ('fixture.webm', silent_wav(15))}

    def timeout(request):
        raise httpx.ReadTimeout('synthetic ambiguous response', request=request)

    with pilot_session(session_id), guarded_groq('fixture', attempt, transport=httpx.MockTransport(timeout)) as client:
        with pytest.raises(APIConnectionError):
            bounded_whisper(client.audio.transcriptions.create, attempt)(**audio)
    engine = engine_for(port, schema)
    try:
        resumed = DurablePilotBudget(engine, session_id)
        with pilot_session(session_id), pytest.raises(BudgetExhausted, match='capacity exhausted'):
            bounded_whisper(lambda **_: pytest.fail('Whisper retried after restart'), resumed)(**audio)
        with engine.begin() as db:
            assert db.exec_driver_sql('SELECT audio_seconds, sent_at IS NOT NULL '
                                      'FROM phase8f_reservations').one() == (15, True)
    finally:
        engine.dispose()


def test_phase8f_rejects_dispatch_after_persisted_deadline(database):
    from dev.phase8f import BudgetExhausted
    from dev.phase8f_ledger import DurablePilotBudget, pilot_session

    _, _, worker = database
    session_id = invite(worker)
    budget = DurablePilotBudget(worker.engine, session_id)
    budget.authorize(phase8f_headroom())
    worker.provider.replies[:] = ['{}', '{}', 'Synthetic match',
                                 '{"competencies":["A","B","C","D","E"]}', 'Question?']
    worker.start(session_id)
    with worker.engine.begin() as db:
        deadline = db.exec_driver_sql("UPDATE interview_states SET expires_at = clock_timestamp() - interval '1 sec' "
                                       'RETURNING expires_at').scalar_one()
    with pytest.raises(BudgetExhausted, match='deadline'), pilot_session(session_id):
        budget.reserve('answer_evaluation', 100)
    with worker.engine.begin() as db:
        assert db.exec_driver_sql('SELECT expires_at FROM interview_states').scalar_one() == deadline
        assert db.exec_driver_sql('SELECT count(*) FROM phase8f_reservations').scalar_one() == 0


def test_phase8f_guarded_graph_keeps_scope_across_parallel_nodes(database, monkeypatch, tmp_path):
    import httpx
    from dev import phase8f
    from dev.phase8f_ledger import DurablePilotBudget
    from dev.phase8f_prompts import PILOT_EMAIL, PILOT_JD, PILOT_NAME, PILOT_ROLE, PROMPTS
    from dev.phase8f_transport import bind_text_pilot, guarded_groq

    _, _, worker = database
    session_id = invite(worker)
    with Session(worker.engine) as db:
        row = db.get(CandidateSession, session_id)
        row.email, row.role_name, row.job_description = PILOT_EMAIL, PILOT_ROLE, PILOT_JD
        db.commit()
    budget = DurablePilotBudget(worker.engine, session_id)
    budget.authorize(phase8f_headroom())
    replies = {
        'resume_analysis': '{"skills":["Python"],"projects":[],"experience_level":"MID_LEVEL"}',
        'job_analysis': '{"required_skills":["Python"],"responsibilities":[],"required_experience_level":"MID_LEVEL"}',
        'resume_job_matching': 'Synthetic match',
        'strategy_generation': '{"competencies":["A","B","C","D","E"]}',
        'question_generation': 'How would you test model inputs?',
    }

    def deterministic_response(request):
        messages = json.loads(request.content)['messages']
        stage = next(key for key, prompt in PROMPTS.items() if prompt == messages[0]['content'])
        return httpx.Response(200, json={'id': 'fixture', 'model': 'openai/gpt-oss-20b', 'created': 0,
                                         'object': 'chat.completion', 'choices': [{'index': 0,
                                         'message': {'role': 'assistant', 'content': replies[stage]},
                                         'finish_reason': 'stop'}]})

    main = SimpleNamespace(interview_workflow=worker.workflow, groq_client=worker.provider,
                           stt_engine=SimpleNamespace(groq_client=SimpleNamespace(
                               audio=SimpleNamespace(transcriptions=SimpleNamespace()))),
                           tts_engine=SimpleNamespace(),
                           interview_nodes=SimpleNamespace(interview_graph=worker.workflow.graph))
    monkeypatch.setattr(phase8f, 'ARTIFACTS', tmp_path)
    phase8f.create_resume_pdf()
    with (tmp_path / 'phase8f-synthetic-resume.pdf').open('rb') as pdf_file:
        resume = extract_resume(pdf_file)
    with guarded_groq('fixture', budget, transport=httpx.MockTransport(deterministic_response),
                      headroom=phase8f_headroom()) as client:
        bind_text_pilot(main, budget, client)
        candidate = SimpleNamespace(session_id=session_id, name=PILOT_NAME, email=PILOT_EMAIL, resume_text=resume)
        response = worker.call('start', candidate)
        assert response['audio_url'] == ''
        with pytest.raises(HTTPException) as rejection:
            worker.call('start', SimpleNamespace(session_id='foreign'))
        assert rejection.value.status_code == 404
        with pytest.raises(HTTPException) as invalid_audio:
            main.stt_engine.groq_client.audio.transcriptions.create(
                model='whisper-large-v3', file=('fixture.webm', b'not a recording'))
        assert invalid_audio.value.status_code == 422
    with worker.engine.begin() as db:
        assert db.exec_driver_sql('SELECT count(*) FROM phase8f_reservations WHERE sent_at IS NOT NULL').scalar_one() == 5


def test_candidate_invitation_and_pdf_contract_on_postgres(database):
    from backend.services.invitation_email_proof import require_invitation_proof

    port, schema, worker = database
    session_id = invite(worker)
    web = FastAPI()

    def get_db():
        with Session(worker.engine) as db:
            yield db

    source_namespace("backend/main.py", {
        "app": web, "schemas": schemas, "Response": Response, "Session": Session,
        "Depends": Depends, "File": File, "Form": Form, "UploadFile": UploadFile,
        "HTTPException": HTTPException, "get_db": get_db, "extract_resume": extract_resume,
        "interview_workflow": worker.workflow, "require_invitation_proof": require_invitation_proof,
    }, lambda node: getattr(node, "name", None) in {"get_session", "parse_resume"})

    path = f"/session/{session_id}"
    with TestClient(web) as client:
        assert client.get("/session/unknown-invitation").status_code == 404
        assert client.get("/session/historical").json()["status"] == "terminated"
        assert set(client.get(path).json()) == {"status", "role_name", "email", "server_time", "expires_at"}
        for contents, status in [(b"not PDF", 415), (b"%PDF-1.7\nbroken", 422), (pdf(with_text=True), 200)]:
            result = client.post("/interview/parse-resume", data={"session_id": session_id},
                                 files={"file": ("resume.pdf", contents, "application/pdf")})
            assert result.status_code == status

        worker.provider.replies[:] = [RuntimeError("synthetic provider unavailable")]
        with pytest.raises(HTTPException) as failed:
            worker.start(session_id)
        assert failed.value.status_code == 503
        assert client.get(path).json()["status"] == "ready"
        other = Worker(port, schema, ["{}", "{}", "Synthetic match",
                                     '{"competencies":["A","B","C","D","E"]}', "First question?"])
        try:
            other.start(session_id)
            assert set(client.get(path).json()) == {"status", "server_time", "expires_at"}
        finally:
            other.engine.dispose()

        expired = invite(worker)
        with Session(worker.engine) as db:
            db.get(CandidateSession, expired).created_at -= timedelta(hours=25)
            db.commit()
        assert client.get(f"/session/{expired}").status_code == 410


def test_speech_failure_and_audio_replay_across_workers(database):
    port, schema, first = database
    session_id, question = begin(first)
    turn_id = question["turn_id"]

    def recording():
        return SimpleNamespace(filename="answer.webm", file=BytesIO(b"synthetic-audio"))

    def unavailable(_path):
        raise RuntimeError("synthetic speech provider unavailable")

    first.workflow.stt.transcribe_audio = unavailable
    with pytest.raises(HTTPException) as failed:
        first.call("answer_audio", session_id, turn_id, recording())
    assert failed.value.status_code == 503
    assert first.call("resume", session_id)["turn_id"] == turn_id
    assert not first.call("resume", session_id)["pending_submission"]

    other = Worker(port, schema, [score(8), "Second question?"])
    transcriptions = []

    def transcribe(path):
        transcriptions.append(Path(path).read_bytes())
        return "Synthetic spoken answer."

    other.workflow.stt.transcribe_audio = transcribe
    first.provider.calls.clear()
    try:
        receipt = other.call("answer_audio", session_id, turn_id, recording())
        assert receipt["transcript"] == "Synthetic spoken answer."
        assert first.call("answer_audio", session_id, turn_id, recording()) == receipt
        assert transcriptions == [b"synthetic-audio"]
        assert len(other.provider.calls) == 2 and not first.provider.calls
    finally:
        other.engine.dispose()


def process_resume_and_answer(port, schema, session_id, turn_id, queue):
    worker = Worker(port, schema, [score(7), "Third question?"])
    try:
        restored = worker.call("resume", session_id)
        response = worker.call("answer_text", session_id, turn_id, "Second answer.")
        queue.put((restored, response))
    finally:
        worker.engine.dispose()


def test_rubric_and_evidence_survive_worker_switch_and_finalization(database):
    port, schema, first = database
    session_id = invite(first)
    scope = configured_scope()
    scopes = {("First question?", "A"): scope, ("Second question?", "B"): scope}
    first.workflow.graph = RubricInterviewGraph(first.workflow.graph, first.provider, scopes=scopes)
    first.provider.replies[:] = ["{}", "{}", "Synthetic match",
                                '{"competencies":["A","B","C","D","E"]}', "First question?", json.dumps(scope.diagnostics())]
    opened = first.start(session_id)
    turn_id = opened["turn_id"]
    answer = "Use None and allocate inside the function."
    second = Worker(port, schema, [json.dumps(scoped_decision(answer)), "Second question?", json.dumps(scope.diagnostics())])
    second.workflow.graph = RubricInterviewGraph(second.workflow.graph, second.provider, scopes=scopes)
    try:
        assert second.read(session_id).state["turns"][turn_id]["rubric"]["question_id"] == turn_id
        assert second.read(session_id).state["turns"][turn_id]["rubric"]["version"] == "2"
        result = second.call("answer_text", session_id, turn_id, answer)
        assert result["evaluation"]["technical_correctness_rating"] == 10
        assert second.call("answer_text", session_id, turn_id, answer) == result
        assert len(second.provider.calls) == 3
        first.call("event", session_id, "termination")
        with Session(first.engine) as db:
            row = db.get(CandidateSession, session_id)
            saved = row.transcript[0]
            assert row.final_score == "10.0/10"
            assert saved["turn_id"] == saved["rubric"]["question_id"] == turn_id
            assert saved["evaluation"]["criterion_assessments"][0]["evidence"][0]["quote"] == answer
    finally:
        second.engine.dispose()


def test_default_evaluator_version_survives_worker_switch_and_keeps_historical_report(database):
    port, schema, first = database
    first.workflow.graph = ConfiguredEvaluator(first.workflow.graph, first.provider)
    session_id, started = begin(first)
    second = Worker(port, schema, [score(8), "Follow-up synthetic question?"])
    second.workflow.graph = ConfiguredEvaluator(second.workflow.graph, second.provider)
    try:
        assert second.read(session_id).state["evaluator_version"] == ORIGINAL_VERSION
        result = second.call("answer_text", session_id, started["turn_id"], "Candidate answer.")
        assert result["evaluation"]["evaluator_version"] == ORIGINAL_VERSION
        second.call("event", session_id, "termination")
        with Session(second.engine) as db:
            new = db.get(CandidateSession, session_id)
            assert new.transcript[0]["scoring_version"] == ORIGINAL_VERSION
            assert new.transcript[0]["interview_evaluator_mode"] == "original"
            assert new.final_score == "8.0/10"
            old = db.get(CandidateSession, "historical")
            assert old.final_score == "7.0/10"
            assert "scoring_version" not in old.transcript[0]
    finally:
        second.engine.dispose()


def test_worker_restart_preserves_question_duration_order_and_report(database):
    port, schema, first = database
    session_id, initial = begin(first)
    first.provider.calls.clear()
    first.provider.replies[:] = [score(8), "Second question?"]
    second = first.call("answer_text", session_id, initial["turn_id"], "First answer.")
    before_restart = first.read(session_id)
    first.engine.dispose()

    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    process = context.Process(target=process_resume_and_answer,
                              args=(port, schema, session_id, second["turn_id"], queue))
    process.start()
    try:
        restored, third = queue.get(timeout=20)
    finally:
        process.join(timeout=5)
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)
        queue.close()
    assert process.exitcode == 0
    assert restored["turn_id"] == second["turn_id"]
    assert restored["question"] == "Second question?"
    assert datetime.fromisoformat(restored["expires_at"]) == before_restart.expires_at
    assert 0 < restored["remaining_seconds"] <= 2400
    assert [t["answer"] for t in restored["completed_turns"]] == ["First answer."]

    final = Worker(port, schema)
    try:
        assert final.call("resume", session_id)["turn_id"] == third["turn_id"]
        assert final.call("answer_text", session_id, initial["turn_id"], "First answer.") == second
        assert not final.provider.calls
        final.call("event", session_id, "termination")
        with Session(final.engine) as db:
            row = db.get(CandidateSession, session_id)
            assert row.status == "INCOMPLETE" and row.final_score == "7.5/10"
            assert [(t["turn_id"], t["answer"]) for t in row.transcript] == [
                (initial["turn_id"], "First answer."), (second["turn_id"], "Second answer."),
                (third["turn_id"], None),
            ]
        assert final.read(session_id).version > before_restart.version
    finally:
        final.engine.dispose()


def test_workers_serialize_concurrent_submissions_without_open_llm_transactions(database):
    port, schema, first = database
    session_id, initial = begin(first)
    first.provider.calls.clear()
    first.provider.replies[:] = [score(8), "Next question?"]
    entered = Event()
    release = Event()
    blocked = Event()
    create = first.provider.create

    def delayed(**kwargs):
        if not entered.is_set():
            entered.set()
            assert release.wait(timeout=5)
        return create(**kwargs)

    first.provider.chat.completions.create = delayed
    second = Worker(port, schema)

    @event.listens_for(second.engine, "after_cursor_execute")
    def observe_claim_hit(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("UPDATE interview_states") and "RETURNING" in statement and cursor.rowcount == 0:
            blocked.set()

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            args = ("answer_text", session_id, initial["turn_id"], "Same answer.")
            a = pool.submit(first.call, *args)
            try:
                assert entered.wait(timeout=5)
                with first.engine.connect() as connection:
                    idle = connection.exec_driver_sql(
                        "SELECT count(*) FROM pg_stat_activity "
                        "WHERE datname = current_database() AND state = 'idle in transaction'"
                    ).scalar_one()
                assert idle == 0
                b = pool.submit(second.call, *args)
                assert blocked.wait(timeout=5)
            finally:
                release.set()
            assert a.result(timeout=10) == b.result(timeout=10)
        assert len(first.provider.calls) == 2 and not second.provider.calls
    finally:
        second.engine.dispose()


def test_expired_and_stale_owners_cannot_overwrite_or_release_new_claim(database):
    _, _, worker = database
    session_id, _ = begin(worker)
    with Session(worker.engine) as old, Session(worker.engine) as new, ExitStack() as replacement:
        with worker.repository.claim(old, session_id) as stale:
            with worker.engine.begin() as connection:
                connection.execute(update(interview_states).where(interview_states.c.session_id == session_id)
                                   .values(lease_until=datetime.now(timezone.utc) - timedelta(seconds=1)))
            fresh = replacement.enter_context(worker.repository.claim(new, session_id))
            superseded = fresh.version
            worker.repository.save(new, fresh, {**fresh.state, "follow_up_count": 1})
            with pytest.raises(InterviewLeaseConflict):
                worker.repository.save(old, stale, {**stale.state, "follow_up_count": 2})
            with pytest.raises(InterviewLeaseConflict):
                worker.repository.save(new, replace(fresh, version=superseded), fresh.state)
        with worker.engine.connect() as connection:
            owner = connection.execute(select(interview_states.c.lease_owner)
                                       .where(interview_states.c.session_id == session_id)).scalar_one()
        assert owner == fresh.owner
        assert worker.read(session_id).state["follow_up_count"] == 1


def test_failed_final_report_transaction_can_reuse_checkpoint(database):
    port, schema, first = database
    session_id, initial = begin(first)
    with Session(first.engine) as db:
        with first.repository.claim(db, session_id) as claim:
            first.repository.save(db, claim, {**claim.state, "competencies": ["A"]})
    first.provider.replies[:] = [score()]
    with first.engine.begin() as connection:
        connection.exec_driver_sql(
            "ALTER TABLE candidate_sessions ADD CONSTRAINT synthetic_report_failure CHECK "
            "(status <> 'COMPLETED' OR final_score <> '8.0/10' OR "
            "current_setting('hirepilot.test_fail_report', true) IS DISTINCT FROM 'on')"
        )
    with first.engine.connect() as connection:
        connection.exec_driver_sql("SET hirepilot.test_fail_report = 'on'")
        connection.commit()
        with Session(bind=connection) as db, pytest.raises(IntegrityError):
            first.workflow.answer_text(session_id, initial["turn_id"], "Candidate answer.", db)
        connection.exec_driver_sql("RESET hirepilot.test_fail_report")
        connection.commit()
    assert first.read(session_id).state["status"] == "IN_PROGRESS"
    with Session(first.engine) as db:
        assert db.get(CandidateSession, session_id).transcript is None
    second = Worker(port, schema)
    try:
        assert second.call("resume", session_id)["pending_submission"]
        assert second.call("resume_pending", session_id, initial["turn_id"])["status"] == "terminated"
        assert not second.provider.calls
        with Session(second.engine) as db:
            row = db.get(CandidateSession, session_id)
            assert row.status == "COMPLETED" and len(row.transcript) == 1
    finally:
        second.engine.dispose()


def test_recovery_after_question_provider_timeout(database):
    port, schema, first = database
    session_id, initial = begin(first)
    first.provider.replies[:] = [score(followup=True), TimeoutError("synthetic provider timeout")]
    with pytest.raises(HTTPException) as failure:
        first.call("answer_text", session_id, initial["turn_id"], "Candidate answer.")
    assert failure.value.status_code == 503
    second = Worker(port, schema, ["Follow-up question?"])
    try:
        restored = second.call("resume", session_id)
        assert restored["pending_submission"] and restored["turn_id"] == initial["turn_id"]
        answer = second.call("resume_pending", session_id, initial["turn_id"])
        assert answer["turn_id"] != initial["turn_id"]
        assert second.read(session_id).state["follow_up_count"] == 1
        assert len(second.provider.calls) == 1 and "response_format" not in second.provider.calls[0]
    finally:
        second.engine.dispose()


def test_expiration_sweep_finalizes_without_scoring_or_deleting(database):
    _, _, worker = database
    expired_invite = invite(worker)
    with worker.engine.begin() as connection:
        connection.execute(update(CandidateSession).where(CandidateSession.session_id == expired_invite)
                           .values(created_at=datetime.now(timezone.utc) - timedelta(days=2)))
    with pytest.raises(HTTPException) as expired:
        worker.call("resume", expired_invite)
    assert expired.value.status_code == 410

    session_id, initial = begin(worker)
    with worker.engine.begin() as connection:
        connection.execute(update(interview_states).where(interview_states.c.session_id == session_id)
                           .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    worker.call("expire_due")
    assert worker.call("resume", session_id)["reason"] == "timeout"
    assert worker.call("answer_text", session_id, initial["turn_id"], "Too late.")["status"] == "terminated"
    assert len(worker.provider.calls) == 5
    with Session(worker.engine) as db:
        assert db.get(CandidateSession, expired_invite).status == "PENDING"
        assert db.get(CandidateSession, session_id).transcript[0]["status"] == "unanswered"


def test_unknown_token_and_foreign_turn_cannot_access_session(database):
    _, _, worker = database
    first_id, first = begin(worker)
    second_id, second = begin(worker)
    for method, args in (
        ("resume", ("unknown",)),
        ("resume_pending", ("unknown", first["turn_id"])),
        ("question_audio", (second_id, first["turn_id"])),
    ):
        with pytest.raises(HTTPException) as denied:
            worker.call(method, *args)
        assert denied.value.status_code == 404
    with pytest.raises(HTTPException) as mismatch:
        worker.call("answer_text", first_id, second["turn_id"], "Foreign answer.")
    assert mismatch.value.status_code == 409
    assert worker.call("resume", first_id)["turn_id"] == first["turn_id"]


def test_redis_cache_loss_leaves_postgres_session_unchanged(database):
    redis_port = os.getenv("HIREPILOT_TEST_REDIS_PORT")
    if not redis_port:
        pytest.skip("Isolated Redis was not configured")
    port, schema, first = database
    session_id, initial = begin(first)
    cache = Redis(host="127.0.0.1", port=int(redis_port), socket_timeout=1, socket_connect_timeout=1)
    second = Worker(port, schema, cache=cache)
    key = f"hirepilot:question-audio:v1:{session_id}:{initial['turn_id']}"
    try:
        assert second.call("question_audio", session_id, initial["turn_id"]) == b"synthetic-media"
        assert 0 < cache.ttl(key) <= 900
        assert second.call("question_audio", session_id, initial["turn_id"]) == b"synthetic-media"
        assert second.audio_calls == 1
        version = first.read(session_id).version
        cache.delete(key)
        assert second.call("resume", session_id)["turn_id"] == initial["turn_id"]
        assert second.call("question_audio", session_id, initial["turn_id"]) == b"synthetic-media"
        assert second.audio_calls == 2 and first.read(session_id).version == version
    finally:
        cache.delete(key)
        cache.close()
        second.engine.dispose()


def test_question_provenance_survives_worker_switch_and_finalization(database):
    from backend.agents.grounded_questions import GroundedGraph
    from test_grounded_retrieval import draft, hit, local_retriever, nodes

    port, schema, first = database
    session_id = invite(first)
    first.workflow.graph = ConfiguredEvaluator(GroundedGraph(nodes(first.provider), local_retriever(hit())),
                                               first.provider)
    first.provider.replies[:] = ["{}", "{}", "Synthetic match",
                                '{"competencies":["Python mutable defaults","B","C","D","E"]}', draft()]
    opened = first.start(session_id)
    second = Worker(port, schema, [score(8), "Ungrounded question after worker recovery?"])
    second.workflow.graph = ConfiguredEvaluator(GroundedGraph(nodes(second.provider)), second.provider)
    try:
        snapshot = second.read(session_id).state
        saved_grounding = snapshot["turns"][opened["turn_id"]]["grounding"]
        assert saved_grounding["citations"][0]["quote"] == hit().text
        assert snapshot["retrieval_profile"] == saved_grounding["profile"]
        restored = second.call("resume", session_id)
        assert restored["turn_id"] == opened["turn_id"]
        result = second.call("answer_text", session_id, opened["turn_id"], "Synthetic answer.")
        assert result["evaluation"]["technical_correctness_rating"] == 8
        next_turn = second.read(session_id).state["turns"][result["turn_id"]]
        assert next_turn["grounding"]["reason"] == "index_unavailable_or_changed"
        second.call("event", session_id, "termination")
        with Session(second.engine) as db:
            row = db.get(CandidateSession, session_id)
            assert row.transcript[0]["grounding"] == saved_grounding
            assert row.transcript[0]["scoring_version"] == ORIGINAL_VERSION
    finally:
        second.engine.dispose()


def test_corrective_evidence_and_policy_survive_worker_recovery(database):
    from backend.agents.grounded_questions import GroundedGraph
    from backend.knowledge.corrective import CorrectiveRetriever, Vocabulary
    from backend.knowledge.hybrid import SparseRetriever
    from backend.knowledge.retrieval import Hit
    from test_grounded_retrieval import draft, nodes

    port, schema, first = database
    session_id = invite(first)
    sparse = SparseRetriever("knowledge_base")
    chunk = sparse.chunks[0]
    source = type(chunk.source).model_validate({**chunk.source.model_dump(), "review_status": "reviewed",
                                               "review_record": "synthetic integration test"})
    reviewed = replace(chunk, source=source)
    dense = SimpleNamespace(identity={"corpus": sparse.identity["corpus"]}, chunks=[reviewed], search=lambda *a, **kw: [])
    sparse.search = lambda *a, **kw: [Hit(reviewed.id, 1, source.model_dump(), reviewed.text, reviewed.digest)]
    vocabulary = Vocabulary({}, {}, "synthetic test")
    retriever = CorrectiveRetriever(dense, sparse, vocabulary=vocabulary)
    first.workflow.graph = ConfiguredEvaluator(GroundedGraph(nodes(first.provider), retriever), first.provider)
    first.provider.replies[:] = ["{}", "{}", "Synthetic match",
                                '{"competencies":["Python mutable defaults","B","C","D","E"]}',
                                draft(chunk=reviewed.id, quote=reviewed.text.split(".")[0])]
    opened = first.start(session_id)
    second = Worker(port, schema, [score(8), "Fallback after worker change?"])
    second.workflow.graph = ConfiguredEvaluator(GroundedGraph(nodes(second.provider)), second.provider)
    try:
        assert second.call("resume", session_id)["turn_id"] == opened["turn_id"]
        saved = second.read(session_id).state["turns"][opened["turn_id"]]["grounding"]
        assert saved["profile"]["corpus"] == sparse.identity["corpus"]
        assert saved["evidence_assessment"]["attempts"] == 1
        assert saved["evidence_assessment"]["status"] == "sufficient"
        assert saved["citations"][0]["content_sha256"] == reviewed.digest
        answer = second.call("answer_text", session_id, opened["turn_id"], "Synthetic answer.")
        assert answer["evaluation"]["technical_correctness_rating"] == 8
        assert second.read(session_id).state["turns"][answer["turn_id"]]["grounding"]["reason"] == "index_unavailable_or_changed"
        second.call("event", session_id, "termination")
        with Session(second.engine) as db:
            assert db.get(CandidateSession, session_id).transcript[0]["grounding"] == saved
    finally:
        second.engine.dispose()


def test_gated_question_generation_configuration_is_pinned_across_workers(database):
    from backend.agents.grounded_questions import GroundedGraph
    from test_grounded_question_evaluation import prepared, request_text
    from test_grounded_retrieval import nodes

    port, schema, first = database
    _, retriever, hit = prepared(True)
    graph = GroundedGraph(nodes(first.provider), retriever)
    first.workflow.graph = ConfiguredEvaluator(graph, first.provider)
    session_id = invite(first)
    first.provider.replies[:] = ["{}", "{}", "Synthetic match",
                                '{"competencies":["mutable defaults","B","C","D","E"]}', request_text(hit)]
    opened = first.start(session_id)
    second = Worker(port, schema)
    second.workflow.graph = ConfiguredEvaluator(GroundedGraph(nodes(second.provider)), second.provider)
    try:
        assert second.call("resume", session_id)["turn_id"] == opened["turn_id"]
        state = second.read(session_id).state
        saved = state["turns"][opened["turn_id"]]["grounding"]
        assert saved["profile"] == state["retrieval_profile"] == graph.profile
        assert saved["profile"]["correction"] is False
        assert saved["profile"]["vocabulary_sha256"] == retriever.identity["vocabulary_sha256"]
        assert saved["citations"][0]["chunk_id"] == hit.id
        assert state["evaluator_version"] == ORIGINAL_VERSION
        assert not second.provider.calls
    finally:
        second.engine.dispose()


def test_early_timeout_cannot_close_session_and_deadline_survives_worker_switch(database):
    port, schema, worker = database
    session_id, first = begin(worker)
    second = Worker(port, schema)
    try:
        with pytest.raises(HTTPException) as early:
            second.call("event", session_id, "timeout")
        assert early.value.status_code == 409
        assert early.value.detail["expires_at"] == first["expires_at"]
        resumed = second.call("resume", session_id)
        assert resumed["turn_id"] == first["turn_id"]
        assert resumed["expires_at"] == first["expires_at"]
        with Session(worker.engine) as db:
            db.execute(update(interview_states).where(interview_states.c.session_id == session_id)
                       .values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
            db.commit()
        result = second.call("answer_text", session_id, first["turn_id"], "Late synthetic answer")
        assert result["reason"] == "timeout" and not second.provider.calls
        assert worker.call("resume", session_id)["reason"] == "timeout"
    finally:
        second.engine.dispose()
