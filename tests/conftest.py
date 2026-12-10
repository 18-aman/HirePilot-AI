import asyncio
import os
import shutil
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest

from backend.agents.manager import InterviewStateManager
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


class HTTPError(Exception):
    def __init__(self, status_code, detail):
        self.status_code = status_code
        super().__init__(detail)


class DB:
    def __init__(self, row):
        self.row = row
        self.commits = 0

    def query(self, model):
        return self

    def filter(self, criteria):
        return self

    def first(self):
        return self.row

    def commit(self):
        self.commits += 1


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
             transcript=None, final_score=None)
    db = DB(row)

    async def synthesize(question):
        path = tmp_path / "fake.mp3"
        path.write_bytes(b"mock")
        return str(path)

    def transcribe(path):
        return "The list is allocated once."

    bindings = dict(
        datetime=datetime, timedelta=timedelta, timezone=timezone, shutil=shutil, os=os,
        state_manager=manager, interview_graph=graph, models=NS(CandidateSession=NS(session_id=None)),
        HTTPException=HTTPError, tts_engine=NS(generate_audio=synthesize),
        stt_engine=NS(transcribe_audio=transcribe), Session=object, UploadFile=object,
        StartInterviewRequest=object, AnswerRequest=object, Form=lambda value: value,
        Depends=lambda dependency: dependency, File=lambda value: value, get_db=lambda: db,
    )
    api = source_namespace(
        "backend/main.py", bindings,
        lambda node: getattr(node, "name", None) in {
            "start_interview", "submit_answer", "submit_audio_answer"
        },
        remove_decorators=True,
    )

    def seed():
        manager.create_session(session_id, {}, row.job_description, "Synthetic resume.")
        state = manager.get_state(session_id)
        state.update(status="IN_PROGRESS", current_question="Why are mutable defaults risky?",
                     questions_history=["Why are mutable defaults risky?"], job_profile={})
        return state

    def start():
        return asyncio.run(api["start_interview"](NS(
            session_id=session_id, name="Synthetic Candidate", email="fixture@example.invalid",
            resume_text="Synthetic resume."), db))

    def answer(text="The list is allocated once."):
        return asyncio.run(api["submit_answer"](NS(session_id=session_id, answer_text=text), db))

    return NS(provider=provider, manager=manager, row=row, db=db, seed=seed,
              start=start, answer=answer, session_id=session_id, api=api)
