import pytest

from evaluation.review_labels import ReviewSet, reconcile


def review(reviewer, score):
    return ReviewSet.model_validate({"reviewer_id": reviewer, "fixture_sha256": "synthetic-hash",
                                     "reviews": {"a": {"score": score, "rationale": "Synthetic review"}}})


def test_disagreement_is_not_labeled_reviewed_until_adjudicated():
    first, second = review("first", 8), review("second", 7)
    result = reconcile(first, second, {"a"}, "synthetic-hash")
    assert "a" in result["unresolved"] and not result["human_reviewed_labels"]
    result = reconcile(first, second, {"a"}, "synthetic-hash", review("adjudicator", 9))
    assert result["human_reviewed_labels"]["a"]["score"] == 9
    assert result["human_reviewed_labels"]["a"]["label_status"] == "human_reviewed"


def test_one_reviewer_cannot_supply_both_independent_reviews():
    with pytest.raises(ValueError, match="distinct reviewers"):
        reconcile(review("same", 8), review("same", 8), {"a"}, "synthetic-hash")
