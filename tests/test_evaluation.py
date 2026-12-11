import json
import os

import pytest

from evaluation.metrics import checked_score, percentile, quadratic_kappa, summarize
from evaluation.run import apply_reviews, load_fixtures, replay
from evaluation.source import graph_namespace
from test_workflow_baseline import score

DEVELOPMENT_ONLY = os.getenv("HIREPILOT_DEVELOPMENT_ONLY") == "1"


@pytest.mark.parametrize("raw, expected", [
    (score(8), 8), (score(True), None), (score(0), None), (score(11), None),
    (score(4.5), None), (score(8, "false"), None), ("{", None), ("[]", None),
])
def test_scorecard_validation(raw, expected):
    assert checked_score(raw) == expected


def test_metrics_use_measured_pairs_and_preserve_missing_values():
    assert quadratic_kappa([(1, 1), (10, 10)]) == 1
    assert quadratic_kappa([(1, 10), (10, 1)]) == -1
    assert quadratic_kappa([(5, 5)]) is None
    assert percentile([1, 3], 0.95) == pytest.approx(2.9)
    assert summarize([], [], [], [])["hallucination_rate"] is None
    base = dict(fixture_id="one", pair_id="pair", variant="original", label_status="provisional",
                reference_score=8, structured_valid=True, latency_ms=10)
    result = summarize([dict(base, repeat=1, score=7), dict(base, repeat=2, score=9)], [], [], [])
    assert result["provisional_mae"] == 1
    assert result["repeat_mean_score_range"] == 2
    assert result["human_reviewed_mae"] is None


@pytest.mark.skipif(DEVELOPMENT_ONLY, reason="Held-out fixtures sealed for this experiment")
def test_fixture_inventory_and_split_isolation():
    development = load_fixtures("development", "cases")
    heldout = load_fixtures("heldout", "cases")
    cases = development + heldout
    assert len(cases) == len({case["id"] for case in cases}) == 60
    assert {c["pair_id"] for c in development}.isdisjoint(c["pair_id"] for c in heldout)
    assert {c["domain"] for c in cases} == {"python", "ml", "se"}
    assert {c["classification"] for c in cases} == {"correct", "partial", "incorrect", "ambiguous"}
    for split in (development, heldout):
        for domain in {"python", "ml", "se"}:
            assert {case["classification"] for case in split if case["domain"] == domain} == {
                "correct", "partial", "incorrect", "ambiguous"
            }
    assert all(c["rubric"] and c["label_status"] == "provisional" for c in cases)
    scenarios = load_fixtures("development", "scenarios") + load_fixtures("heldout", "scenarios")
    assert len(scenarios) == len({s["id"] for s in scenarios}) == 20
    assert all(len(s["turns"]) >= 2 for s in scenarios)


def test_scripted_replay_captures_model_routes_and_question_context(app):
    from evaluation.run import MeteredClient

    client = MeteredClient(app.provider)
    graph = graph_namespace(client, compiled=True)["interview_graph"]
    fixture = load_fixtures("development", "scenarios")[0]
    app.provider.replies[:] = [score(followup=True), "How would you avoid a shared list?",
                               score(), "What does a shallow copy do?"]
    turns, session = replay(client, graph, fixture)
    assert [r["route"] for r in turns] == ["FOLLOW_UP", "CONTINUE", "TERMINATE"]
    assert session["completed"] and session["turn_alignment"]
    assert session["competency_coverage"] is None
    question_prompt = app.provider.calls[3]["messages"][-1]["content"]
    assert fixture["turns"][0]["answer"] in question_prompt
    assert json.loads(turns[0]["raw_scorecard"])["technical_correctness_rating"] == 8
    report = dict(score_runs=[], scenario_turns=turns, scenario_runs=[session], provider_calls=client.calls)
    apply_reviews(report, {
        turns[0]["review_id"]: {"relevant": True, "covered_competencies": ["mutability"]},
        turns[1]["review_id"]: {"relevant": False, "covered_competencies": []},
    })
    assert report["metrics"]["question_relevance"] == 0.5
    assert report["metrics"]["competency_coverage"] == 0.5


@pytest.mark.parametrize(
    "fixture", load_fixtures("development", "scenarios")
    + ([] if DEVELOPMENT_ONLY else load_fixtures("heldout", "scenarios")),
    ids=lambda fixture: fixture["id"],
)
def test_each_scenario_is_replayable_with_mocked_routes(app, fixture):
    from evaluation.run import MeteredClient

    client = MeteredClient(app.provider)
    graph = graph_namespace(client, compiled=True)["interview_graph"]
    for turn in fixture["turns"]:
        route = turn["expected_route"]
        if not turn.get("control"):
            app.provider.replies.append(score(followup=route == "FOLLOW_UP"))
            if route != "TERMINATE":
                app.provider.replies.append("What concrete technical behavior would you expect?")
    turns, session = replay(client, graph, fixture)
    assert not app.provider.replies
    assert [row["route"] for row in turns] == [row["expected_route"] for row in fixture["turns"]]
    assert session["completed"] and session["turn_alignment"]
