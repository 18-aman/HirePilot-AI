from copy import deepcopy
from datetime import datetime, timezone
from time import monotonic
from types import SimpleNamespace as NS
from typing import Literal

import pytest
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.testclient import TestClient
from pydantic import BaseModel

from backend import schemas
from backend.agents.manager import InterviewStateManager
from backend.services.interview import InterviewWorkflow, new_turn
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

    def query(self, model):
        return self

    def filter(self, criteria):
        return self

    def first(self):
        return self.row

    def commit(self):
        if self.fail_next_commit:
            self.fail_next_commit = False
            raise RuntimeError("synthetic database failure")
        self.commits += 1
        self.saved = deepcopy(vars(self.row))

    def rollback(self):
        vars(self.row).clear()
        vars(self.row).update(deepcopy(self.saved))


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    audio_dir = tmp_path / "backend/static/audio"
    audio_dir.mkdir(parents=True)
    provider = Provider()
    graph = graph_namespace(provider, compiled=True)["interview_graph"]
    manager = InterviewStateManager()
    session_id = "synthetic-session"
    row = NS(created_at=datetime.now(timezone.utc), is_used=False,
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

    workflow = InterviewWorkflow(manager, graph, NS(session_id=None), NS(transcribe_audio=transcribe),
                                 NS(generate_audio=synthesize))
    web_app = FastAPI()
    bindings = dict(
        app=web_app, interview_workflow=workflow, Session=object, UploadFile=UploadFile, schemas=schemas,
        BaseModel=BaseModel, Literal=Literal, Form=Form, Depends=Depends, File=File, get_db=lambda: db,
    )
    api = source_namespace(
        "backend/main.py", bindings,
        lambda node: getattr(node, "name", None) in {
            "start_interview", "submit_answer", "submit_audio_answer", "record_interview_event",
            "log_proctoring_data", "StartInterviewRequest", "AnswerRequest", "InterviewEventRequest",
        },
    )

    def seed(competencies=("mutability", "copying")):
        turn = new_turn("Why are mutable defaults risky?", competencies[0])
        state = dict(session_id=session_id, job_description=row.job_description, status="IN_PROGRESS",
                     competencies=list(competencies), competency_index=0, follow_up_count=0,
                     turns={turn["turn_id"]: turn}, active_turn_id=turn["turn_id"], responses={},
                     pending_attempt=None, deadline=monotonic() + 2400)
        manager.save(session_id, state)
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
            state = manager.get_state(session_id)
            turn_id = state["active_turn_id"] if state else "unavailable"
        return api["submit_answer"](NS(session_id=session_id, turn_id=turn_id, answer_text=text), db)

    return NS(provider=provider, manager=manager, row=row, db=db, seed=seed,
              start=start, answer=answer, session_id=session_id, api=api, workflow=workflow,
              HTTPError=HTTPException, audio_paths=audio_paths, http=TestClient(web_app))
