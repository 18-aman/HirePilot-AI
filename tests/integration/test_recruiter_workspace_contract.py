"""Recruiter route contracts and durable invitation behavior on isolated PostgreSQL."""
import ast
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.services.invitations import create_invitations, dispatch_one, outbox, requests, serialize_sessions
from evaluation.source import source_namespace
from test_persistent_sessions import database, pytestmark  # noqa: F401


def batch(*emails):
    return schemas.CreateSessionRequest(role_name="Synthetic Engineer", job_description="Synthetic requirements",
                                        candidate_emails=list(emails) or ["one@example.invalid", "two@example.invalid"])


def test_recruiter_workspace_contract_creates_and_lists_only_owned_sessions(database):
    _, _, worker = database
    app = FastAPI()

    def get_db():
        with Session(worker.engine) as db:
            yield db

    def identity(authorization: str = Header(default="")):
        if authorization not in {"Bearer recruiter-a", "Bearer recruiter-b"}:
            raise HTTPException(401, "Authentication required")
        return SimpleNamespace(id=authorization.removeprefix("Bearer "))

    source_namespace("backend/main.py", {
        "app": app, "schemas": schemas, "models": models, "Header": Header,
        "Depends": Depends, "Session": Session, "get_db": get_db,
        "auth": SimpleNamespace(get_current_recruiter=identity),
        "create_invitations": create_invitations, "serialize_sessions": serialize_sessions,
    }, lambda node: isinstance(node, ast.FunctionDef) and node.name in {"create_session", "list_sessions"})

    with TestClient(app) as client:
        path = "/recruiter/sessions"
        assert client.get(path).status_code == 401
        owner = {"Authorization": "Bearer recruiter-a", "Idempotency-Key": "synthetic-key"}
        data = batch().model_dump()
        response = client.post(path, json=data, headers=owner)
        assert response.status_code == 200
        created = response.json()
        assert set(item["email"] for item in created) == set(data["candidate_emails"])
        assert len({item["session_id"] for item in created}) == 2
        assert all(item["status"] == "PENDING" and item["transcript"] is None
                   and item["email_status"] == "queued" and item["invitation_created"] for item in created)
        assert client.post(path, json=data, headers=owner).json() == created
        assert client.post(path, json=batch("new@example.invalid").model_dump(), headers=owner).status_code == 409
        assert {item["session_id"] for item in client.get(path, headers=owner).json()} == {
            item["session_id"] for item in created
        }
        assert client.get(path, headers={"Authorization": "Bearer recruiter-b"}).json() == []
        invalid = batch("one@example.invalid", "invalid").model_dump()
        assert client.post(path, json=invalid, headers={"Authorization": "Bearer recruiter-b"}).status_code == 422
        assert client.get(path, headers={"Authorization": "Bearer recruiter-b"}).json() == []


def test_different_tab_keys_and_legacy_requests_resolve_same_batch(database):
    _, _, worker = database

    def create(key, emails):
        with Session(worker.engine) as db:
            return create_invitations(db, "same-owner", batch(*emails), key)

    with ThreadPoolExecutor(max_workers=3) as pool:
        first = pool.submit(create, "tab-a", ["one@example.invalid", "two@example.invalid"])
        second = pool.submit(create, "tab-b", ["TWO@example.invalid", "one@example.invalid"])
        legacy = pool.submit(create, None, ["two@example.invalid", "one@example.invalid"])
    keys = lambda rows: {row["session_id"] for row in rows}
    assert keys(first.result()) == keys(second.result()) == keys(legacy.result())
    with Session(worker.engine) as db:
        assert db.scalar(select(func.count()).select_from(outbox)) == 2


def test_idempotency_expiration_and_owner_scope(database):
    _, _, worker = database
    with Session(worker.engine) as db:
        first = create_invitations(db, "owner-a", batch("one@example.invalid"), "shared")
        other = create_invitations(db, "owner-b", batch("one@example.invalid"), "shared")
        assert first[0]["session_id"] != other[0]["session_id"]
        db.execute(update(requests).where(requests.c.recruiter_id == "owner-a")
                   .values(expires_at=func.clock_timestamp() - timedelta(seconds=1)))
        db.commit()
        updated = create_invitations(db, "owner-a", batch("two@example.invalid"), "shared")
        assert updated[0]["session_id"] != first[0]["session_id"]


def test_batch_rolls_back_all_rows_and_outbox_on_transaction_failure(database, monkeypatch):
    _, _, worker = database
    with Session(worker.engine) as db:
        def fail():
            raise RuntimeError("synthetic commit failure")
        monkeypatch.setattr(db, "commit", fail)
        with pytest.raises(RuntimeError):
            create_invitations(db, "owner-a", batch(), "failed")
    with Session(worker.engine) as db:
        assert db.scalar(select(func.count()).select_from(outbox)) == 0
        assert db.scalar(select(func.count()).select_from(requests)) == 0
        assert not db.query(models.CandidateSession).filter_by(recruiter_id="owner-a").all()


def test_delivery_uses_one_claim_and_preserves_unknown_outcome(database):
    _, _, worker = database
    call_count = []

    def sender(email, session_id, role):
        call_count.append(session_id)
        return ("provider_accepted", "synthetic-receipt") if email.startswith("one") else ("delivery_unknown", None)

    def dispatch():
        with Session(worker.engine) as db:
            return dispatch_one(db, sender)

    with Session(worker.engine) as db:
        create_invitations(db, "owner-a", batch(), "single-batch")
    with ThreadPoolExecutor(max_workers=4) as pool:
        dispatched = list(pool.map(lambda _: dispatch(), range(4)))
    assert sum(dispatched) == len(call_count) == len(set(call_count)) == 2
    with Session(worker.engine) as db:
        replay = create_invitations(db, "owner-a", batch(), "single-batch")
        assert {row["email_status"] for row in replay} == {"provider_accepted", "delivery_unknown"}
        assert not dispatch_one(db, sender)
        db.execute(update(outbox).where(outbox.c.status == "delivery_unknown")
                   .values(status="submitting", updated_at=func.clock_timestamp() - timedelta(minutes=3)))
        db.commit()
        assert not dispatch_one(db, sender)
        assert db.scalar(select(func.count()).select_from(outbox).where(outbox.c.status == "delivery_unknown")) == 1
