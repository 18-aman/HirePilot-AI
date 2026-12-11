import json
from types import SimpleNamespace

import pytest

from evaluation.development_rubric_scopes import DEVELOPMENT_SCOPES
from evaluation.full_development import (BatchTransport, Journal, FreeQuotaExhausted, PILOT_FILE,
                                         plan, prior_assessment)
from evaluation.run import load_fixtures


def test_frozen_question_text_and_competency_align_without_using_scores():
    assert len(DEVELOPMENT_SCOPES) == 18 and len(plan()) == 42
    for case in load_fixtures("development", "cases"):
        competency, question, scope = DEVELOPMENT_SCOPES[case["pair_id"]]
        assert (competency, question) == (case["competency"], case["question"])
        assert sum(criterion.weight for criterion in scope.criteria) == 100
        assert set(scope.choices()["required_concepts"]).isdisjoint(scope.optional_concepts)


def test_journal_preserves_unknown_send_and_refuses_to_spend_unverified_quota(tmp_path):
    pilot = json.loads(PILOT_FILE.read_text(encoding="utf-8"))
    path = tmp_path / "checkpoint.json"
    journal = Journal(path, pilot)
    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(with_raw_response=None)))
    transport = BatchTransport(sdk, journal, token_budget=6000, request_budget=4)
    transport.remaining_requests = None
    transport.key = {"fixture_id": "synthetic-1", "step": "prepare/rubric"}
    transport.before_request(5000)
    assert Journal(path, pilot).data["calls"][0]["pending"]
    with pytest.raises(FreeQuotaExhausted):
        transport.before_request(1000)
    transport.remaining_requests = 4
    transport.daily_used = 5100
    with pytest.raises(FreeQuotaExhausted):
        transport.before_request(1000)
    assert len(Journal(path, pilot).data["calls"]) == 1


def test_recovers_accepted_assessment_from_checkpoint_without_provider():
    pilot = json.loads(PILOT_FILE.read_text(encoding="utf-8"))
    case = next(c for c in load_fixtures("development", "cases") if c["id"] == "python-1-1")
    calls = [c for c in pilot["provider_calls"] if c["fixture_id"] == case["id"] and c["step"] == "score-1"]
    restored = prior_assessment(calls, pilot["rubrics"][case["pair_id"]], case)
    expected = next(c for c in pilot["cases"] if c["fixture_id"] == case["id"])
    assert restored["technical_correctness_rating"] == expected["score"]
    assert restored["criterion_assessments"] == expected["evaluation_details"]
