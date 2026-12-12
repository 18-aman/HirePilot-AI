import json
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from backend.agents.scorecards import Scorecard
from test_workflow_baseline import score


@pytest.mark.parametrize("rating", ["8", True, 8.0])
def test_scorecard_rejects_type_coercion(rating):
    with pytest.raises(ValidationError):
        Scorecard.model_validate_json(score(rating))


@pytest.mark.parametrize("patch", [
    {"feedback": "   "}, {"unexpected": "extra"}, {"requires_followup": "true"},
])
def test_scorecard_rejects_invalid_fields(patch):
    data = json.loads(score())
    data.update(patch)
    with pytest.raises(ValidationError):
        Scorecard.model_validate_json(json.dumps(data))


def test_duplicate_rating_field_is_rejected():
    duplicate = score(8).replace("{", '{"technical_correctness_rating": 11, ', 1)
    with pytest.raises(ValueError, match="Duplicate scorecard field"):
        Scorecard.from_provider_json(duplicate)


@pytest.mark.parametrize("first_reply", ["invalid", TimeoutError("synthetic timeout")])
def test_scorecard_accepts_valid_bounded_retry(app, first_reply):
    app.seed(("mutability",))
    app.provider.replies[:] = [first_reply, score(9)]
    result = app.answer()
    assert result["evaluation"]["technical_correctness_rating"] == 9
    assert app.row.final_score == "9.0/10"
    assert len(app.provider.calls) == 2


def test_provider_timeout_exhaustion_is_unscored_and_preserves_previous_turn(app):
    app.seed()
    app.provider.replies[:] = [score(8), "How does a shallow copy work?",
                               TimeoutError("synthetic timeout"), TimeoutError("synthetic timeout")]
    original = app.answer("First answer.")
    app.answer("Second answer.")
    first, second = app.row.transcript
    assert (first["turn_id"], first["answer"], first["evaluation"]["technical_correctness_rating"]) == (
        original["answered_turn_id"], "First answer.", 8
    )
    assert (second["turn_id"], second["answer"], second["status"], second["evaluation_error"]) == (
        original["turn_id"], "Second answer.", "unscored", "provider_unavailable"
    )
    assert app.row.status == "INCOMPLETE"
    assert app.row.final_score == "8.0/10"


def test_follow_up_cap_context_and_competency_weights(app):
    first_id = app.seed()["active_turn_id"]
    app.provider.replies[:] = [score(8, True), "What about a second call?",
                               score(2, True), "How do you avoid the shared list?",
                               score(1, True), "How does a shallow copy work?", score(6)]
    app.answer("I would check the shared list.")
    first_prompt = json.loads(app.provider.calls[1]["messages"][-1]["content"])
    assert first_prompt["route"] == "FOLLOW_UP"
    assert first_prompt["target_competency"] == first_prompt["previous_competency"] == "mutability"
    assert first_prompt["previous_answer"] == "I would check the shared list."
    assert first_prompt["follow_up_reason"] == "Synthetic feedback"
    assert first_prompt["history"][0]["turn_id"] == first_id

    app.answer("It may persist between calls.")
    second_assessment = json.loads(app.provider.calls[2]["messages"][-1]["content"])
    assert second_assessment["previous_answer"] == "I would check the shared list."
    assert app.repository.get_state(app.session_id)["follow_up_count"] == 2

    app.answer("Use a sentinel and allocate inside.")
    advance_prompt = json.loads(app.provider.calls[5]["messages"][-1]["content"])
    assert advance_prompt["route"] == "CONTINUE"
    assert advance_prompt["target_competency"] == "copying"
    assert len(advance_prompt["history"]) == 3
    assert app.repository.get_state(app.session_id)["follow_up_count"] == 0

    assert app.answer("The outer list is copied.")["status"] == "terminated"
    primary, probe_one, probe_two, other = app.row.transcript
    assert probe_one["parent_turn_id"] == primary["turn_id"]
    assert probe_two["parent_turn_id"] == probe_one["turn_id"]
    assert other["parent_turn_id"] is None
    assert app.row.final_score == "7.0/10"


def test_concurrent_duplicate_requests_score_one_answer(app):
    turn_id = app.seed()["active_turn_id"]
    app.provider.replies[:] = [score(), "Next question?"]
    barrier = Barrier(2)

    def submit():
        barrier.wait(timeout=5)
        return app.answer(turn_id=turn_id)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(submit) for _ in range(2)]
        first, second = [future.result(timeout=10) for future in futures]
    assert first == second
    assert len(app.provider.calls) == 2
    assert sum(turn["status"] == "scored" for turn in app.repository.get_state(app.session_id)["turns"].values()) == 1


def test_turn_identity_distinguishes_replay_from_a_new_answer(app):
    first_id = app.seed()["active_turn_id"]
    app.provider.replies[:] = [score(), "Next question?", score(6)]
    with pytest.raises(app.HTTPError) as missing:
        app.answer(turn_id=None)
    assert missing.value.status_code == 422
    first = app.answer(turn_id=first_id)
    with pytest.raises(app.HTTPError) as conflicting:
        app.answer("Different answer.", turn_id=first_id)
    assert conflicting.value.status_code == 409
    ending = app.answer(turn_id=first["turn_id"])
    assert app.answer(turn_id=first["turn_id"]) == ending
    assert app.answer(turn_id=first_id) == first
    assert len(app.row.transcript) == 2
    assert app.row.final_score == "7.0/10"


def test_audio_replay_does_not_retranscribe_or_rescore(app):
    turn_id = app.seed(("mutability",))["active_turn_id"]
    app.provider.replies[:] = [score()]
    first = app.api["submit_audio_answer"](
        app.session_id, turn_id, SimpleNamespace(file=BytesIO(b"synthetic audio"), filename="answer.webm"), app.db
    )
    second = app.api["submit_audio_answer"](
        app.session_id, turn_id, SimpleNamespace(file=BytesIO(b"synthetic audio"), filename="answer.webm"), app.db
    )
    assert second == first
    assert first["transcript"] == app.row.transcript[0]["answer"]
    assert len(app.audio_paths) == len(app.provider.calls) == 1
    assert Path(app.audio_paths[0]).suffix == ".webm"
    assert not Path(app.audio_paths[0]).exists()


def test_fastapi_routes_enforce_event_and_turn_contracts(app):
    turn_id = app.seed()["active_turn_id"]
    app.provider.replies[:] = [score(), "Next question?"]
    session = {"session_id": app.session_id}
    with app.http as http:
        assert http.post("/interview/event", json={**session, "event": "proctoring"}).status_code == 422
        assert http.post("/interview/answer", json={**session, "answer_text": "Missing turn ID."}).status_code == 422
        reply = http.post(
            "/interview/answer/audio", data={**session, "turn_id": turn_id},
            files={"audio": ("answer.webm", b"synthetic", "audio/webm")},
        )
        assert reply.status_code == 200
        assert reply.json()["answered_turn_id"] == turn_id
        assert reply.json()["turn_id"] != turn_id
        assert "evaluation" not in reply.json()
        early = http.post("/interview/event", json={**session, "event": "timeout"})
        assert early.status_code == 409 and early.json()["detail"]["code"] == "deadline_not_reached"
        app.repository.storage[app.session_id].expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        event = http.post("/interview/event", json={**session, "event": "timeout"})
        assert event.status_code == 200 and event.json()["reason"] == "timeout"
    assert len(app.provider.calls) == 2


@pytest.mark.parametrize("event", ["timeout", "termination", "deadline"])
def test_system_event_finalizes_once_and_preserves_completed_turns(app, event):
    app.seed()
    app.provider.replies[:] = [score(8), "Next question?"]
    answered = app.answer("Candidate answer.")
    if event in ("deadline", "timeout"):
        app.repository.storage[app.session_id].expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    if event == "deadline":
        result = app.answer("Late answer.")
    else:
        result = app.api["record_interview_event"](SimpleNamespace(session_id=app.session_id, event=event), app.db)
    assert result["status"] == "terminated"
    assert result["reason"] == ("timeout" if event == "deadline" else event)
    commits = app.db.commits
    app.workflow.event(app.session_id, "termination", app.db)
    assert app.db.commits == commits
    assert len(app.provider.calls) == 2
    assert app.row.status == "INCOMPLETE"
    assert app.row.final_score == "8.0/10"
    first, pending = app.row.transcript
    assert first["turn_id"] == answered["answered_turn_id"]
    assert first["answer"] == "Candidate answer."
    assert pending["turn_id"] == answered["turn_id"]
    assert pending["status"] == "unanswered"
    assert pending["answer"] is pending["evaluation"] is None


def test_finalization_retry_after_commit_failure_reuses_evaluation(app):
    app.seed(("mutability",))
    app.provider.replies[:] = [score()]
    app.db.fail_next_commit = True
    with pytest.raises(RuntimeError, match="synthetic database failure"):
        app.answer()
    assert app.row.status == "IN_PROGRESS" and app.row.transcript is None
    assert app.answer()["status"] == "terminated"
    assert len(app.provider.calls) == len(app.row.transcript) == 1


def test_question_remains_available_if_tts_fails(app):
    async def failed_tts(question):
        raise TimeoutError("synthetic speech service timeout")

    app.workflow.audio.synthesizer.generate_audio = failed_tts
    app.provider.replies[:] = ["{}", "{}", "Synthetic match",
                               '{"competencies":["A","B","C","D","E"]}', "First question?", score(), "Next?"]
    start = app.start()
    assert start["turn_id"] and start["question"] == "First question?"
    assert app.http.get(start["audio_url"]).status_code == 503
    next_question = app.answer()
    assert next_question["question"] == "Next?"
    assert app.http.get(next_question["audio_url"]).status_code == 503
    assert app.repository.get_state(app.session_id)["turns"][start["turn_id"]]["status"] == "scored"


def test_start_replays_the_original_response_until_the_first_answer(app):
    app.provider.replies[:] = ["{}", "{}", "Synthetic match",
                               '{"competencies":["A","B","C","D","E"]}', "First question?",
                               score(), "Next question?"]
    original = app.start()
    replay = app.start()
    assert replay["turn_id"] == original["turn_id"] and replay["question"] == original["question"]
    assert replay["expires_at"] == original["expires_at"] and replay["remaining_seconds"] <= original["remaining_seconds"]
    assert app.db.commits == 1
    assert len(app.provider.calls) == 5
    app.answer()
    with pytest.raises(app.HTTPError) as error:
        app.start()
    assert error.value.status_code == 403


def test_timeout_preserves_staged_assessment_after_question_provider_failure(app):
    turn_id = app.seed()["active_turn_id"]
    app.provider.replies[:] = [score(8), TimeoutError("synthetic question service failure")]
    with pytest.raises(app.HTTPError) as error:
        app.answer("Answer assessed before the timeout.")
    assert error.value.status_code == 503
    app.repository.storage[app.session_id].expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    app.workflow.event(app.session_id, "timeout", app.db)
    assert len(app.provider.calls) == 2
    assert len(app.row.transcript) == 1
    turn = app.row.transcript[0]
    assert (turn["turn_id"], turn["answer"], turn["status"]) == (
        turn_id, "Answer assessed before the timeout.", "scored"
    )
    assert app.row.status == "INCOMPLETE" and app.row.final_score == "8.0/10"
