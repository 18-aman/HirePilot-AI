from copy import deepcopy
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from threading import Lock
from types import SimpleNamespace as NS
from typing import Literal

import pytest
from fastapi import Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from backend import models, schemas
from backend.services.interview import InterviewWorkflow, new_turn
from backend.services.interview_repository import InterviewClaim, InterviewSnapshot
from backend.services.question_audio import QuestionAudio
from backend.services.resume_pdf import extract_resume
from evaluation.source import completion, graph_namespace, source_namespace


class Provider:
    def __init__(self):
        self.replies = []
        self.calls = []
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return completion(reply)


class DB:
    def __init__(self, row):
        self.row = row
        self.commits = 0
        self.fail_next_commit = False
        self.saved = deepcopy(vars(row))
        self.matches = True

    def query(self, model):
        return self

    def filter(self, criteria):
        self.matches = criteria.right.value == self.row.session_id
        return self

    def first(self):
        return self.row if self.matches else None

    def commit(self):
        if self.fail_next_commit:
            self.fail_next_commit = False
            raise RuntimeError("synthetic database failure")
        self.commits += 1
        self.saved = deepcopy(vars(self.row))

    def rollback(self):
        vars(self.row).clear()
        vars(self.row).update(deepcopy(self.saved))


class FakeRepository:
    """Simulates durable responses for unit tests. PostgreSQL claims are tested separately."""

    def __init__(self, session_id, storage=None):
        self.session_id = session_id
        self.storage = storage if storage is not None else {}
        self.lock = Lock()

    def read(self, db, session_id):
        return deepcopy(self.storage.get(session_id))

    def get_state(self, session_id):
        snapshot = self.storage.get(session_id)
        return snapshot.state if snapshot else None

    @contextmanager
    def claim(self, db, session_id, *, create=False, wait_seconds=None):
        with self.lock:
            snapshot = self.read(db, session_id)
            if snapshot is None and create and session_id == self.session_id:
                snapshot = InterviewSnapshot(None, 0, None)
                self.storage[session_id] = snapshot
            if snapshot is None:
                yield None
            else:
                yield InterviewClaim(snapshot.state, snapshot.version, snapshot.expires_at, session_id, "mock")

    def save(self, db, claim, state, *, started_at=None, expires_at=None):
        if vars(db.row) != db.saved:
            try:
                db.commit()
            except Exception:
                db.rollback()
                raise
        claim.version += 1
        claim.state = state
        claim.expires_at = expires_at or claim.expires_at
        self.storage[claim.session_id] = InterviewSnapshot(deepcopy(state), claim.version, claim.expires_at)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    audio_dir = tmp_path / "backend/static/audio"
    audio_dir.mkdir(parents=True)
    provider = Provider()
    graph = graph_namespace(provider, compiled=True)["interview_graph"]
    session_id = "synthetic-session"
    repository = FakeRepository(session_id)
    row = NS(session_id=session_id, email="fixture@example.invalid", role_name="Synthetic role", created_at=datetime.now(timezone.utc), is_used=False,
             job_description="Assess synthetic Python skills.", status="PENDING",
             transcript=None, final_score=None, trust_score=100.0, proctor_flags=[])
    db = DB(row)

    async def synthesize(question):
        path = tmp_path / "fake.mp3"
        path.write_bytes(b"mock")
        return str(path)

    audio_paths = []

    def transcribe(path):
        audio_paths.append(path)
        return "The list is allocated once."

    audio = QuestionAudio(NS(generate_audio=synthesize))
    workflow = InterviewWorkflow(repository, graph, models.CandidateSession, NS(transcribe_audio=transcribe), audio)
    web_app = FastAPI()
    from fastapi import Request
    from backend.services.invitation_email_proof import require_invitation_proof, reset_request_proof, set_request_proof

    bindings = dict(
        app=web_app, interview_workflow=workflow, Session=object, UploadFile=UploadFile, schemas=schemas,
        BaseModel=BaseModel, Field=Field, Literal=Literal, Form=Form, Depends=Depends, File=File, get_db=lambda: db,
        Response=Response, HTTPException=HTTPException, extract_resume=extract_resume,
        Request=Request, require_invitation_proof=require_invitation_proof,
        reset_request_proof=reset_request_proof, set_request_proof=set_request_proof,
    )
    api = source_namespace(
        "backend/main.py", bindings,
        lambda node: getattr(node, "name", None) in {
            "start_interview", "submit_answer", "submit_audio_answer", "record_interview_event",
            "log_proctoring_data", "StartInterviewRequest", "AnswerRequest", "InterviewEventRequest",
            "resume_interview", "resume_pending_answer", "get_question_audio", "ResumePendingRequest",
            "get_session", "parse_resume", "stop_monitoring", "StopMonitoringRequest", "prevent_sensitive_caching",
        },
    )

    def seed(competencies=("mutability", "copying")):
        turn = new_turn("Why are mutable defaults risky?", competencies[0])
        state = dict(session_id=session_id, job_description=row.job_description, status="IN_PROGRESS",
                     competencies=list(competencies), competency_index=0, follow_up_count=0,
                     turns={turn["turn_id"]: turn}, active_turn_id=turn["turn_id"], responses={},
                     pending_attempt=None)
        repository.storage[session_id] = InterviewSnapshot(state, 1, datetime.now(timezone.utc) + timedelta(minutes=40))
        row.is_used = True
        row.status = "IN_PROGRESS"
        db.commit()
        return state

    def start():
        return api["start_interview"](NS(
            session_id=session_id, name="Synthetic Candidate", email="fixture@example.invalid",
            resume_text="Synthetic resume."), db)

    def answer(text="The list is allocated once.", *, turn_id=...):
        if turn_id is ...:
            state = app.repository.get_state(session_id)
            turn_id = state["active_turn_id"] if state else "unavailable"
        return api["submit_answer"](NS(session_id=session_id, turn_id=turn_id, answer_text=text), db)

    def restart():
        replacement = FakeRepository(session_id, app.repository.storage)
        worker = InterviewWorkflow(replacement, graph, models.CandidateSession, NS(transcribe_audio=transcribe), audio)
        app.repository, app.workflow = replacement, worker
        api["interview_workflow"] = worker

    app = NS(provider=provider, repository=repository, row=row, db=db, seed=seed,
             start=start, answer=answer, session_id=session_id, api=api, workflow=workflow,
             restart=restart, HTTPError=HTTPException, audio_paths=audio_paths, http=TestClient(web_app))
    return app
