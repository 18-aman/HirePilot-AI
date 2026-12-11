import json
from copy import deepcopy

import pytest

from backend.agents.evaluator_config import (EXPERIMENTAL, EXPERIMENTAL_VERSION, ORIGINAL_VERSION,
                                             ConfiguredEvaluator)
from backend.agents.rubric_scoring import QuestionRubric, header
from evaluation.shadow_evaluation import TestBundle as ShadowBundle, shadow_once
from test_rubric_scoring import configured_scope, scoped_decision
from test_workflow_baseline import score


def catalog(question="First question?", competency="A"):
    scope = configured_scope()
    diagnostics = scope.diagnostics()
    return json.dumps([{"question": question, "competency": competency, **diagnostics,
                        "criteria": [c.model_dump() for c in scope.criteria]}])


@pytest.mark.parametrize("env", [
    {"HIREPILOT_EVALUATOR_MODE": "shadow"},
    {"HIREPILOT_EVALUATOR_MODE": "rubric-experimental"},
    {"HIREPILOT_RUBRIC_CATALOG": "do-not-read.json"},
])
def test_invalid_evaluator_environment_fails_closed(env):
    with pytest.raises(ValueError):
        ConfiguredEvaluator.from_environment(None, None, env)


def test_invalid_catalog_is_rejected_and_default_original_does_not_generate_a_rubric(app):
    with pytest.raises(ValueError):
        ConfiguredEvaluator(app.workflow.graph, app.provider, EXPERIMENTAL, "[]")
    with pytest.raises(ValueError, match="Duplicate question"):
        ConfiguredEvaluator(app.workflow.graph, app.provider, EXPERIMENTAL,
                            json.dumps(json.loads(catalog()) * 2))
    app.workflow.graph = ConfiguredEvaluator.from_environment(app.workflow.graph, app.provider, {})
    app.provider.replies[:] = ["{}", "{}", "Synthetic match", '{"competencies":["A","B","C","D","E"]}',
                               "First question?", score(), "Second question?"]
    start = app.start()
    snapshot = app.repository.get_state(app.session_id)
    assert snapshot["evaluator_mode"] == "original"
    assert snapshot["evaluator_version"] == ORIGINAL_VERSION
    assert "rubric" not in snapshot["turns"][start["turn_id"]]
    assessed = app.answer()
    assert assessed["evaluation"]["evaluation_method"] == "original"
    assert assessed["evaluation"]["evaluator_version"] == ORIGINAL_VERSION
    assert len(app.provider.calls) == 7


def test_opt_in_configuration_pins_catalog_and_labels_fallback(app, tmp_path):
    original = app.workflow.graph
    path = tmp_path / "scope.json"
    path.write_text(catalog(), encoding="utf-8")
    app.workflow.graph = ConfiguredEvaluator.from_environment(original, app.provider, {
        "HIREPILOT_EVALUATOR_MODE": EXPERIMENTAL, "HIREPILOT_RUBRIC_CATALOG": str(path)})
    scope = configured_scope()
    app.provider.replies[:] = ["{}", "{}", "Synthetic match", '{"competencies":["A","B","C","D","E"]}',
                               "First question?", json.dumps(scope.diagnostics()),
                               json.dumps(scoped_decision("Use None.")), "Unlisted second question?",
                               score(7), "Third question?"]
    start = app.start()
    state = app.repository.get_state(app.session_id)
    assert state["evaluator_mode"] == EXPERIMENTAL
    assert state["evaluator_catalog_sha256"]
    # A worker with a different deployment default can continue the pinned session.
    app.workflow.graph = ConfiguredEvaluator(original, app.provider)
    assert app.answer("Use None.")["evaluation"]["evaluator_version"] == EXPERIMENTAL_VERSION
    second = app.answer("Synthetic test answer.")
    assert second["evaluation"]["evaluation_method"] == "original_pending_rubric_review"
    assert second["evaluation"]["evaluator_version"] == ORIGINAL_VERSION
    app.workflow.event(app.session_id, "termination", app.db)
    first, fallback, _ = app.row.transcript
    assert first["turn_id"] == start["turn_id"]
    assert first["interview_evaluator_version"] == fallback["interview_evaluator_version"] == EXPERIMENTAL_VERSION
    assert first["scoring_version"] == EXPERIMENTAL_VERSION
    assert fallback["scoring_version"] == ORIGINAL_VERSION


def test_shadow_cannot_change_primary_snapshot_or_scores(app):
    state = app.seed()
    scope = configured_scope()
    rubric = QuestionRubric.model_validate({**header("Synthetic question?", "test"), **scope.choices(),
                                           "criteria": [c.model_dump() for c in scope.criteria], "version": "2"})
    bundle = ShadowBundle(session_id="authorized-synthetic", rubric=rubric, answer="Use a fresh list.")
    current = deepcopy(state)
    for enabled, allowed in ((False, {bundle.session_id}), (True, set())):
        with pytest.raises(PermissionError):
            shadow_once(bundle, app.provider, enabled=enabled, eligible_session_ids=allowed)
    assert not app.provider.calls
    app.provider.replies[:] = [json.dumps(scoped_decision("Use a fresh list."))]
    result = shadow_once(bundle, app.provider, enabled=True, eligible_session_ids={bundle.session_id})
    assert result["affects_primary_score"] is False
    assert result["evaluation"]["technical_correctness_rating"] == 10
    assert app.repository.get_state(app.session_id) == current
    assert app.row.final_score is None and app.row.transcript is None
