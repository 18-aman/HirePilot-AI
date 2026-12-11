"""Exercise actual recruiter route bodies with synthetic ownership and isolated PostgreSQL."""
import ast
import sys
from types import ModuleType, SimpleNamespace
from uuid import uuid4

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend import models, schemas
from evaluation.source import source_namespace
from test_persistent_sessions import database, pytestmark  # noqa: F401


def test_recruiter_workspace_contract_creates_and_lists_only_owned_sessions(database, monkeypatch):
    _, _, worker = database
    app = FastAPI()
    deliveries = []
    email = ModuleType("backend.services.email_service")
    email.send_interview_link = lambda *args: deliveries.append(args)
    monkeypatch.setitem(sys.modules, email.__name__, email)

    def get_db():
        with Session(worker.engine) as db:
            yield db

    def identity(authorization: str = Header(default="")):
        if authorization not in {"Bearer recruiter-a", "Bearer recruiter-b"}:
            raise HTTPException(401, "Authentication required")
        return SimpleNamespace(id=authorization.removeprefix("Bearer "))

    source_namespace("backend/main.py", {
        "__package__": "backend", "app": app, "schemas": schemas, "models": models,
        "BackgroundTasks": BackgroundTasks, "Depends": Depends, "HTTPException": HTTPException,
        "Session": Session, "uuid": SimpleNamespace(uuid4=uuid4), "get_db": get_db,
        "auth": SimpleNamespace(get_current_recruiter=identity),
    }, lambda node: isinstance(node, ast.FunctionDef) and node.name in {"create_session", "list_sessions"})

    with TestClient(app) as client:
        path = "/recruiter/sessions"
        assert client.get(path).status_code == 401
        owner = {"Authorization": "Bearer recruiter-a"}
        data = {"role_name": "Synthetic Engineer", "job_description": "Synthetic technical requirements",
                "candidate_emails": ["one@example.invalid", "two@example.invalid"]}
        response = client.post(path, json=data, headers=owner)
        assert response.status_code == 200
        created = response.json()
        assert set(item["email"] for item in created) == set(data["candidate_emails"])
        assert len({item["session_id"] for item in created}) == 2
        assert all(item["status"] == "PENDING" and item["transcript"] is None for item in created)
        assert len(deliveries) == 2
        assert {item["session_id"] for item in client.get(path, headers=owner).json()} == {
            item["session_id"] for item in created
        }
        assert client.get(path, headers={"Authorization": "Bearer recruiter-b"}).json() == []
