"""Metrics return None when their denominator or required labels are missing."""

import json
import math
from collections import defaultdict
from statistics import mean, pstdev


def average(values):
    values = [value for value in values if value is not None]
    return mean(values) if values else None


def percentile(values, fraction):
    values = sorted(values)
    if not values:
        return None
    rank = (len(values) - 1) * fraction
    low, high = math.floor(rank), math.ceil(rank)
    return values[low] + (values[high] - values[low]) * (rank - low)


def quadratic_kappa(pairs):
    if not pairs:
        return None
    reference, observed = zip(*pairs)
    disagreement = mean((a - b) ** 2 for a, b in pairs)
    expected = pstdev(reference) ** 2 + pstdev(observed) ** 2 + (mean(reference) - mean(observed)) ** 2
    return 1 - disagreement / expected if expected else None


def checked_score(raw):
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if (isinstance(value, dict)
        and set(value) == {"technical_correctness_rating", "feedback", "requires_followup"}
        and type(value["technical_correctness_rating"]) is int
        and 1 <= value["technical_correctness_rating"] <= 10
        and isinstance(value["feedback"], str) and value["feedback"].strip()
        and type(value["requires_followup"]) is bool):
        return value["technical_correctness_rating"]
    return None


def summarize(scores, turns, sessions, calls):
    valid = [row for row in scores if row["score"] is not None]
    repeats, paraphrases = defaultdict(list), defaultdict(dict)
    for row in valid:
        repeats[row["fixture_id"]].append(row["score"])
        paraphrases[(row["pair_id"], row["repeat"])][row["variant"]] = row["score"]
    reviewed = [row for row in valid if row["label_status"] == "human_reviewed"]
    provisional = [row for row in valid if row["label_status"] == "provisional"]
    token_values = [call["total_tokens"] for call in calls if call["total_tokens"] is not None]
    result = {
        "score_attempts": len(scores),
        "valid_scores": len(valid),
        "repeat_mean_score_range": average(max(seq) - min(seq) for seq in repeats.values() if len(seq) > 1),
        "paraphrase_mean_absolute_delta": average(
            abs(pair["original"] - pair["paraphrase"]) for pair in paraphrases.values() if len(pair) == 2
        ),
        "structured_output_validity": average(
            row["structured_valid"] for row in scores + turns if row["structured_valid"] is not None
        ),
        "question_relevance": average(t.get("relevant") for t in turns),
        "competency_coverage": average(s.get("competency_coverage") for s in sessions),
        "follow_up_appropriateness": average(t.get("appropriate_follow_up") for t in turns),
        "routing_accuracy": average(t["route"] == t["expected_route"] for t in turns if t["route"] is not None),
        "context_retention_accuracy": average(t.get("retains_context") for t in turns),
        "unsupported_premise_rate": average(t.get("unsupported_premise") for t in turns),
        "hallucination_rate": average(t.get("hallucination") for t in turns),
        "graph_completion_rate": average(s["completed"] for s in sessions),
        "graph_turn_alignment_rate": average(s.get("turn_alignment") for s in sessions),
        "persisted_report_integrity": None,
        "provider_calls": len(calls),
        "provider_api_errors": sum(call["error"] is not None for call in calls) if calls else None,
        "token_usage_call_count": len(token_values),
        "total_observed_tokens": sum(token_values) if token_values else None,
    }
    for status, rows in (("provisional", provisional), ("human_reviewed", reviewed)):
        pairs = [(row["reference_score"], row["score"]) for row in rows]
        result[f"{status}_score_pairs"] = len(pairs)
        result[f"{status}_mae"] = average(abs(a - b) for a, b in pairs)
        result[f"{status}_quadratic_kappa"] = quadratic_kappa(pairs)
    for label, rows in (("score", scores), ("graph_turn", turns), ("provider", calls)):
        for p in (50, 95):
            result[f"{label}_p{p}_ms"] = percentile([row["latency_ms"] for row in rows], p / 100)
    return result
