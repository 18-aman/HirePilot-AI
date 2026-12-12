import json
from datetime import datetime, timedelta, timezone

import pytest


def score(value=8, followup=False):
    return json.dumps(dict(technical_correctness_rating=value, feedback="Synthetic feedback",
                           requires_followup=followup))


def test_timeout_is_not_scored(app):
    app.seed()
    app.repository.storage[app.session_id].expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    app.provider.replies[:] = [score(2)]
    result = app.answer("[SYSTEM] The interview time limit has been reached.", turn_id=None)
    assert result["status"] == "terminated"
    assert not app.provider.calls and app.row.final_score == "N/A"


def test_invalid_json_is_unscored(app):
    app.seed(("mutability",))
    app.provider.replies[:] = ["not json", "still not json"]
    result = app.answer()
    assert result["evaluation"] == {"status": "unscored", "reason": "invalid_scorecard"}
    assert app.row.transcript[0]["evaluation"] is None
    assert app.row.transcript[0]["status"] == "unscored"
    assert app.row.final_score == "N/A"
    assert len(app.provider.calls) == 2


@pytest.mark.parametrize("rating", [-1, 11])
def test_out_of_range_rating_is_rejected(app, rating):
    app.seed(("mutability",))
    app.provider.replies[:] = [score(rating), score(rating)]
    assert app.answer()["status"] == "terminated"
    assert app.row.final_score != f"{rating:.1f}/10"
    assert app.row.final_score == "N/A"
    assert app.row.transcript[0]["status"] == "unscored"


def test_follow_up_increments_counter(app):
    app.seed()
    app.provider.replies[:] = [score(followup=True), "What about a second call?"]
    app.answer()
    assert app.repository.get_state(app.session_id)["follow_up_count"] == 1


def test_duplicate_submission_is_idempotent(app):
    turn_id = app.seed()["active_turn_id"]
    app.provider.replies[:] = [score(), "Next question?"]
    first = app.answer(turn_id=turn_id)
    assert app.answer(turn_id=turn_id) == first
    turns = app.repository.get_state(app.session_id)["turns"]
    assert sum(turn["evaluation"] is not None for turn in turns.values()) == 1
    assert len(app.provider.calls) == 2


def test_failed_turn_preserves_alignment(app):
    turn_id = app.seed()["active_turn_id"]
    app.provider.replies[:] = [RuntimeError("synthetic provider failure")]
    with pytest.raises(app.HTTPError) as error:
        app.answer()
    state = app.repository.get_state(app.session_id)
    assert error.value.status_code == 503
    assert state["turns"][turn_id]["answer"] is None
    assert state["turns"][turn_id]["evaluation"] is None


def test_failed_start_keeps_link_retryable(app):
    app.provider.replies[:] = [RuntimeError("synthetic provider failure")] * 2
    with pytest.raises(app.HTTPError) as error:
        app.start()
    assert error.value.status_code == 503
    assert not app.row.is_used
    assert app.repository.get_state(app.session_id) is None
    app.provider.replies[:] = ["{}", "{}", "Synthetic match",
                               '{"competencies":["A","B","C","D","E"]}', "First question?"]
    assert app.start()["status"] == "success"
    assert app.row.is_used


def test_provider_failure_can_be_retried_once(app):
    app.seed()
    app.provider.replies[:] = [score(), TimeoutError("synthetic timeout"), "Next question?", score()]
    with pytest.raises(app.HTTPError) as error:
        app.answer()
    assert error.value.status_code == 503
    with pytest.raises(app.HTTPError) as different:
        app.answer("Changed while the first assessment is staged.")
    assert different.value.status_code == 409
    assert app.answer()["status"] == "success"
    assert sum(turn["answer"] is not None for turn in app.repository.get_state(app.session_id)["turns"].values()) == 1
    assert sum(call.get("response_format") is not None for call in app.provider.calls) == 1
    assert app.answer("Second answer.")["status"] == "terminated"


def test_session_recovers_after_worker_restart(app):
    app.seed()
    app.provider.replies[:] = [score(), "Next question?", score()]
    next_turn = app.answer()["turn_id"]
    app.restart()
    assert app.workflow.resume(app.session_id, app.db)["turn_id"] == next_turn
    try:
        response = app.answer(turn_id=next_turn)
    except app.HTTPError as error:
        response = {"error": error.detail}
    assert response.get("status") == "terminated", response


def test_report_retains_the_successful_answer_after_failure(app):
    turn_id = app.seed(("mutability",))["active_turn_id"]
    app.provider.replies[:] = [RuntimeError("synthetic provider failure"), score()]
    with pytest.raises(app.HTTPError) as error:
        app.answer("Failed draft.")
    assert error.value.status_code == 503
    app.answer("Successful revision.")
    assert [turn["answer"] for turn in app.row.transcript] == ["Successful revision."]
    assert app.row.transcript[0]["turn_id"] == turn_id
    assert app.row.transcript[0]["evaluation"]["technical_correctness_rating"] == 8


def test_report_normal_completion_persists_score_and_transcript(app):
    app.seed()
    app.provider.replies[:] = [score(8), "What if there are two calls?", score(6)]
    assert app.answer("First answer.")["status"] == "success"
    assert app.answer("Second answer.")["status"] == "terminated"
    assert app.row.status == "COMPLETED"
    assert app.row.final_score == "7.0/10"
    assert [turn["answer"] for turn in app.row.transcript] == ["First answer.", "Second answer."]
