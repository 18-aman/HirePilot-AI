from datetime import datetime, timedelta, timezone
from io import BytesIO

import pytest
from PyPDF2 import PdfWriter
from PyPDF2.generic import DecodedStreamObject, DictionaryObject, NameObject

from backend.services.resume_pdf import MAX_PDF_BYTES
from test_workflow_baseline import score


def pdf(*, encrypted=False, with_text=False):
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    page = writer.pages[0]
    if with_text:
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 10 10 Td (Synthetic resume) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                                 NameObject("/Subtype"): NameObject("/Type1"),
                                                 NameObject("/BaseFont"): NameObject("/Helvetica")}),
        })})
    if encrypted:
        writer.encrypt("synthetic-password")
    data = BytesIO()
    writer.write(data)
    return data.getvalue()


@pytest.mark.parametrize(("content", "status", "detail"), [
    (b"not a PDF", 415, "Upload a PDF"),
    (b"%PDF-1.7\nbroken", 422, "could not be read"),
    (pdf(encrypted=True), 422, "password"),
    (pdf(), 422, "No selectable text"),
    (b"x" * (MAX_PDF_BYTES + 1), 413, "5 MB"),
    (pdf(with_text=True), 200, "Synthetic resume"),
])
def test_pdf_contract(app, content, status, detail):
    response = app.http.post("/interview/parse-resume", files={"file": ("resume.pdf", content, "application/pdf")})
    assert response.status_code == status
    assert detail in (response.json().get("detail") or response.json()["text"])
    assert not app.row.is_used


def test_invitation_dto_excludes_private_values(app):
    app.row.transcript = [{"answer": "PRIVATE TEST ANSWER"}]
    app.row.final_score = "9/10"
    response = app.http.get(f"/session/{app.session_id}")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert set(response.json()) == {"status", "role_name", "email", "expires_at", "server_time"}
    assert response.json()["status"] == "ready"
    app.seed()
    candidate = app.http.get(f"/session/{app.session_id}").json()
    assert candidate["status"] == "in_progress"
    assert set(candidate) == {"status", "expires_at", "server_time"}
    assert app.http.get("/session/unknown-token").status_code == 404


def test_expired_and_legacy_consumed_invites(app):
    app.row.created_at -= timedelta(hours=25)
    assert app.http.get(f"/session/{app.session_id}").status_code == 410
    app.row.is_used = True
    app.row.status = "IN_PROGRESS"
    assert app.http.get(f"/session/{app.session_id}/resume").status_code == 410
    app.row.status = "COMPLETED"
    assert app.http.get(f"/session/{app.session_id}").json()["status"] == "terminated"


def test_initialization_refuses_mismatched_email_without_consuming_invite(app):
    response = app.http.post("/interview/start", json={"session_id": app.session_id, "name": "Synthetic",
                            "email": "other@example.invalid", "resume_text": "Synthetic resume"})
    assert response.status_code == 403
    assert not app.row.is_used and not app.provider.calls


def test_emailed_proof_is_required_for_the_entire_candidate_http_flow(app, monkeypatch):
    from backend.services.invitation_email_proof import sign_invitation, verification_key

    monkeypatch.setenv("HIREPILOT_EMAIL_VERIFICATION_SECRET", "a1" * 32)
    path = f"/session/{app.session_id}"
    valid = {"X-HirePilot-Email-Proof": sign_invitation(app.session_id, verification_key())}
    wrong = {"X-HirePilot-Email-Proof": sign_invitation("a different invitation", verification_key())}
    payload = {"session_id": app.session_id, "name": "Synthetic Candidate",
               "email": "fixture@example.invalid", "resume_text": "Synthetic resume"}
    assert app.http.get(path).status_code == 403
    assert app.http.get(path, headers=wrong).status_code == 403
    assert app.http.post("/interview/start", json=payload).status_code == 403
    assert not app.row.is_used and not app.provider.calls
    assert app.http.get(path, headers=valid).json()["status"] == "ready"
    app.seed()
    assert app.http.get(path + "/resume").status_code == 403
    assert app.http.get(path + "/resume", headers=valid).json()["status"] == "success"


def test_observations_require_consent_and_do_not_end_the_interview(app):
    state = app.seed()
    assert app.workflow.proctor(app.session_id, 100, ["NO_FACE_OBSERVED"], app.db)["status"] == "ignored"
    state["proctor_consent"] = True
    assert app.workflow.proctor(app.session_id, 100, ["NO_FACE_OBSERVED"], app.db)["status"] == "success"
    assert app.row.trust_score == 100 and app.row.status == "IN_PROGRESS"
    assert app.row.proctor_flags == ["NO_FACE_OBSERVED"]
    stop = app.http.post("/interview/monitoring/stop", json={"session_id": app.session_id})
    assert stop.status_code == 200
    assert app.workflow.proctor(app.session_id, 100, ["TAB_SWITCH"], app.db)["status"] == "ignored"
    assert app.row.proctor_flags == ["NO_FACE_OBSERVED"]


def test_deadline_during_processing_keeps_admitted_answer_without_next_question(app, monkeypatch):
    turn = app.seed()["active_turn_id"]
    # The claim carries the admitted deadline. Move that clock beyond the
    # deadline just after the real mock-provider assessment, before routing.
    from backend.services import interview
    original = app.workflow.graph
    deadline = app.repository.storage[app.session_id].expires_at
    app.provider.replies[:] = [score(8)]

    class Clock(datetime):
        expired = False

        @classmethod
        def now(cls, tz=None):
            return deadline + timedelta(seconds=1) if cls.expired else datetime.now(tz)

    class Graph:
        def invoke(self, state):
            assert state["phase"] == "ASSESS"
            result = original.invoke(state)
            Clock.expired = True
            return result

    monkeypatch.setattr(interview, "datetime", Clock)
    app.workflow.graph = Graph()
    receipt = app.answer("Synthetic admitted answer.")
    assert receipt["reason"] == "timeout" and receipt["answered_turn_id"] == turn
    assert app.answer("Synthetic admitted answer.", turn_id=turn) == receipt
    assert len(app.provider.calls) == len(app.row.transcript) == 1
    assert app.row.transcript[0]["evaluation"]["technical_correctness_rating"] == 8

def test_pdf_with_invitation_requires_ready_state(app):
    files = {"file": ("resume.pdf", pdf(with_text=True), "application/pdf")}
    assert app.http.post("/interview/parse-resume", files=files, data={"session_id": "invalid"}).status_code == 404
    assert app.http.post("/interview/parse-resume", files=files, data={"session_id": app.session_id}).status_code == 200
    app.seed()
    assert app.http.post("/interview/parse-resume", files=files, data={"session_id": app.session_id}).status_code == 409

@pytest.mark.parametrize("http_status,provider_payload,expected", [
    (200, {"id": "synthetic-provider-id"}, "provider_accepted"),
    (200, {}, "delivery_unknown"),
    (422, {}, "delivery_failed"),
    (503, {}, "delivery_unknown"),
])
def test_provider_submission_is_not_delivery_confirmation(monkeypatch, http_status, provider_payload, expected):
    from types import SimpleNamespace
    from backend.services import email_service

    monkeypatch.setenv("RESEND_API_KEY", "synthetic-test-placeholder")
    monkeypatch.setenv("FRONTEND_URL", "https://example.invalid")
    monkeypatch.setenv("HIREPILOT_EMAIL_DISPATCH", "1")
    monkeypatch.setenv("HIREPILOT_EMAIL_FROM", "HirePilot <interviews@example.invalid>")
    monkeypatch.setenv("HIREPILOT_EMAIL_VERIFICATION_SECRET", "a1" * 32)

    def fake_post(url, **options):
        assert options["headers"]["Idempotency-Key"] == "hirepilot-invite/synthetic-session"
        assert options["json"]["from"] == "HirePilot <interviews@example.invalid>"
        assert "&amp;verify=" in options["json"]["html"]
        assert "/app/candidate#token=synthetic-session" in options["json"]["html"]
        assert options["timeout"] == (4, 12)
        return SimpleNamespace(status_code=http_status, json=lambda: provider_payload)

    monkeypatch.setattr(email_service.requests, "post", fake_post)
    assert email_service.send_interview_link("test@example.invalid", "synthetic-session", "Synthetic role")[0] == expected


def test_invitation_email_requires_explicit_dispatch_and_a_configured_sender(monkeypatch):
    from backend.services import email_service

    def unexpected_send(*args, **kwargs):
        pytest.fail("Incomplete email configuration attempted network access.")

    monkeypatch.setattr(email_service.requests, "post", unexpected_send)
    monkeypatch.setenv("RESEND_API_KEY", "synthetic-test-placeholder")
    monkeypatch.delenv("HIREPILOT_EMAIL_DISPATCH", raising=False)
    assert email_service.invitation_mail_settings() is None
    monkeypatch.setenv("HIREPILOT_EMAIL_DISPATCH", "1")
    monkeypatch.setenv("HIREPILOT_EMAIL_FROM", "HirePilot <onboarding@resend.dev>")
    monkeypatch.setenv("HIREPILOT_EMAIL_VERIFICATION_SECRET", "a1" * 32)
    monkeypatch.setenv("FRONTEND_URL", "https://interviews.example.invalid")
    assert email_service.send_interview_link("test@example.invalid", "synthetic-session", "Synthetic role") == ("delivery_failed", None)
