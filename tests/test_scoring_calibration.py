from fractions import Fraction

from evaluation.calibration_review_packet import markdown, packet
from evaluation.scoring_calibration import continuous_score, metrics, ordinal


def test_continuous_scores_are_only_rounded_for_the_ordinal_comparison():
    raw = continuous_score([{"weight": 100, "score": 2}])
    assert raw == Fraction(11, 2)
    assert ordinal(raw) == 6
    assert metrics([(6, raw)], ordinal_scale=False)["exact_count"] == 0
    assert metrics([(6, ordinal(raw))], ordinal_scale=True)["exact_count"] == 1
    assert metrics([(6, raw)], ordinal_scale=False)["quadratic_kappa"] is None


def test_blind_packet_exposes_scope_anchors_but_no_reference_or_evaluator_scores():
    result = packet()
    assert result["split"] == "development" and len(result["cases"]) == 36
    for case in result["cases"]:
        assert {"question", "answer", "required_concepts", "accepted_alternatives", "criteria"} <= case.keys()
        assert not {"reference_score", "rubric_score", "original_score", "label_status"} & case.keys()
        assert case["reviewer_score_1_to_10"] is None and case["reviewer_rationale"] is None
    assert markdown(result).count("Overall score (1–10) ___") == 36
