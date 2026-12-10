import json

import pytest


def known_failure(reason):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason)


def score(value=8, followup=False):
    return json.dumps(dict(technical_correctness_rating=value, feedback="Synthetic feedback",
                           requires_followup=followup))


@known_failure("Timeout control messages enter the evaluator and final average")
def test_timeout_is_not_scored(app):
    app.seed()
    app.provider.replies[:] = [score(2)]
    result = app.answer("[SYSTEM] The interview time limit has been reached.")
    assert result["status"] == "terminated"
    assert not app.provider.calls and app.row.final_score == "N/A"


@known_failure("Invalid JSON becomes a zero in the scoring history")
def test_invalid_json_is_unscored(app):
    app.seed()
    app.provider.replies[:] = ["not json", "CONTINUE", "Next synthetic question?"]
    app.answer()
    state = app.manager.get_state(app.session_id)
    assert all(item.get("technical_correctness_rating") != 0 for item in state["evaluations_history"])


@known_failure("A parseable out-of-range rating reaches the final report")
@pytest.mark.parametrize("rating", [-1, 11])
def test_out_of_range_rating_is_rejected(app, rating):
    app.seed()
    app.provider.replies[:] = [score(rating), "TERMINATE"]
    assert app.answer()["status"] == "terminated"
    assert app.row.final_score != f"{rating:.1f}/10"


@known_failure("The graph never increments follow_up_count")
def test_follow_up_increments_counter(app):
    app.seed()
    app.provider.replies[:] = [score(followup=True), "FOLLOW_UP", "What about a second call?"]
    app.answer()
    assert app.manager.get_state(app.session_id)["follow_up_count"] == 1


@known_failure("Repeating the same submission creates a second scored turn")
def test_duplicate_submission_is_idempotent(app):
    app.seed()
    app.provider.replies[:] = [score(), "CONTINUE", "Next question?", score(), "TERMINATE"]
    app.answer()
    app.answer()
    assert len(app.manager.get_state(app.session_id)["evaluations_history"]) == 1


@known_failure("A failed graph invocation leaves the answer appended")
def test_failed_turn_preserves_alignment(app):
    app.seed()
    app.provider.replies[:] = [RuntimeError("synthetic provider failure")]
    with pytest.raises(RuntimeError, match="synthetic provider failure"):
        app.answer()
    state = app.manager.get_state(app.session_id)
    assert len(state["answers_history"]) == len(state["evaluations_history"])


@known_failure("Initialization failure consumes the interview link")
def test_failed_start_keeps_link_retryable(app):
    app.provider.replies[:] = [RuntimeError("synthetic provider failure")] * 2
    with pytest.raises(RuntimeError, match="synthetic provider failure"):
        app.start()
    assert not app.row.is_used


@known_failure("After a provider failure, retry duplicates the accepted answer")
def test_provider_failure_can_be_retried_once(app):
    app.seed()
    app.provider.replies[:] = [TimeoutError("synthetic timeout"), score(), "TERMINATE"]
    with pytest.raises(TimeoutError, match="synthetic timeout"):
        app.answer()
    result = app.answer()
    assert result["status"] == "terminated"
    assert len(app.manager.get_state(app.session_id)["answers_history"]) == 1


@known_failure("An active session cannot resume after the process-local state is lost")
def test_session_recovers_after_worker_restart(app):
    app.seed()
    app.provider.replies[:] = [score(), "CONTINUE", "Next question?", score(), "TERMINATE"]
    app.answer()
    app.manager.sessions.clear()
    response = app.answer()
    assert response.get("status") == "terminated", response


@known_failure("Report zip drops unmatched turns and pairs scores with the wrong answer")
def test_report_retains_the_successful_answer_after_failure(app):
    app.seed()
    app.provider.replies[:] = [TimeoutError("synthetic timeout"), score(), "TERMINATE"]
    with pytest.raises(TimeoutError):
        app.answer("Failed draft.")
    app.answer("Successful revision.")
    assert [turn["answer"] for turn in app.row.transcript] == ["Successful revision."]


def test_report_normal_completion_persists_score_and_transcript(app):
    app.seed()
    app.provider.replies[:] = [score(8), "CONTINUE", "What if there are two calls?",
                               score(6), "TERMINATE"]
    assert app.answer("First answer.")["status"] == "success"
    assert app.answer("Second answer.")["status"] == "terminated"
    assert app.row.status == "COMPLETED"
    assert app.row.final_score == "7.0/10"
    assert [turn["answer"] for turn in app.row.transcript] == ["First answer.", "Second answer."]
