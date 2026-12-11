"""Analyze archived development scores and optional independent reviews offline."""

import argparse
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import mean

from pydantic import ValidationError

from backend.agents.rubric_scoring import AnchorScorecard
from evaluation.full_development import ORIGINAL_FILE, OUT
from evaluation.metrics import quadratic_kappa
from evaluation.review_labels import ReviewSet, reconcile
from evaluation.run import hash_value, load_fixtures
from evaluation.source import ROOT


def continuous_score(details):
    total = sum(item["weight"] for item in details)
    if total != 100 or any(not 0 <= item["score"] <= 4 for item in details):
        raise ValueError("Historical criterion scores or weights violate the frozen rubric")
    return 1 + Fraction(9 * sum(item["score"] * item["weight"] for item in details), 400)


def ordinal(value):
    return math.floor(value + Fraction(1, 2))


def metrics(pairs, *, ordinal_scale):
    observed = [x for _, x in pairs]
    errors = [x - reference for reference, x in pairs]
    n = len(errors)
    return {
        "n": n, "mae": float(mean(map(abs, errors))) if n else None,
        "rmse": math.sqrt(mean(x * x for x in errors)) if n else None,
        "mean_signed_error": float(mean(errors)) if n else None,
        "exact_count": sum(x == 0 for x in errors), "within_one_count": sum(abs(x) <= 1 for x in errors),
        "below_count": sum(x < 0 for x in errors), "above_count": sum(x > 0 for x in errors),
        "quadratic_kappa": quadratic_kappa(pairs) if ordinal_scale else None,
        "distribution": dict(sorted(Counter(float(x) for x in observed).items())),
    }


def compare(rows, labels):
    result = {}
    for domain in ("all", "python", "ml", "se"):
        items = [r for r in rows if r["fixture_id"] in labels and (domain == "all" or r["domain"] == domain)]
        expected = [labels[r["fixture_id"]] for r in items]
        vectors = {"original_recorded": [r["original"] for r in items],
                   "rubric_continuous": [r["fraction"] for r in items],
                   "rubric_ordinal": [ordinal(r["fraction"]) for r in items]}
        result[domain] = {method: metrics(list(zip(expected, actual)), ordinal_scale=method != "rubric_continuous")
                          for method, actual in vectors.items()}
    return result


def analyze(original, rubric, fixtures):
    baseline = {r["fixture_id"]: r for r in original["cases"] if r["repeat"] == 1 and r["score"] is not None}
    labels = {c["id"]: c["reference_score"] for c in fixtures}
    rows, unscored = [], []
    for item in rubric["cases"]:
        if item["repeat"] != 1:
            continue
        fixture_id = item["fixture_id"]
        if item["score"] is None:
            attempts = []
            for call in rubric["provider_calls"]:
                if call["fixture_id"] != fixture_id or call["step"] != "score-1":
                    continue
                errors = []
                if call.get("raw_scorecard"):
                    try:
                        AnchorScorecard.model_validate_json(call["raw_scorecard"])
                    except ValidationError as exc:
                        errors = [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]}
                                  for e in exc.errors(include_input=False)]
                attempts.append({"provider_error": call["error"], "http_status": call.get("http_status"),
                                 "token_usage_reported": call.get("total_tokens") is not None,
                                 "local_validation_errors": errors})
            unscored.append({"fixture_id": fixture_id, "reason": item.get("reason"), "attempts": attempts})
            continue
        if fixture_id in baseline:
            details = item["evaluation_details"]
            fraction = continuous_score(details)
            if ordinal(fraction) != item["score"]:
                raise ValueError("Reconstructed rubric score does not reproduce stored score")
            rows.append({"fixture_id": fixture_id, "domain": item["domain"], "pair": item["pair_id"],
                         "variant": item["variant"], "original": baseline[fixture_id]["score"],
                         "fraction": fraction, "rubric_ordinal": item["score"],
                         "criterion_anchors": [{"id": c["criterion_id"], "anchor_points": c["score"],
                                                "status": c["status"], "weight": c["weight"]} for c in details]})
    pairs = {}
    for row in rows:
        pairs.setdefault(row["pair"], {})[row["variant"]] = row
    discrepancies = []
    for key, variants in pairs.items():
        if set(variants) != {"original", "paraphrase"}:
            continue
        x, y = variants["original"], variants["paraphrase"]
        discrepancies.append({
            "pair_id": key, "original_gap": abs(x["original"] - y["original"]),
            "rubric_continuous_gap": float(abs(x["fraction"] - y["fraction"])),
            "rubric_ordinal_gap": abs(x["rubric_ordinal"] - y["rubric_ordinal"]),
            "criterion_anchors_original": x["criterion_anchors"], "criterion_anchors_paraphrase": y["criterion_anchors"],
        })
    return rows, {"label_set": "provisional_synthetic", "comparisons": compare(rows, labels),
                  "unscored": unscored, "paraphrase_pairs": discrepancies,
                  "matched_rows": [{**{key: value for key, value in r.items() if key != "fraction"},
                                    "rubric_continuous": float(r["fraction"]),
                                    "unrounded_fraction": str(r["fraction"])} for r in rows]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, nargs=2)
    parser.add_argument("--adjudication", type=Path)
    args = parser.parse_args()
    if args.adjudication and not args.reviews:
        parser.error("--adjudication requires two independent --reviews")
    cases = load_fixtures("development", "cases")
    rows, result = analyze(json.loads(ORIGINAL_FILE.read_text(encoding="utf-8")),
                           json.loads((OUT / "results.json").read_text(encoding="utf-8")), cases)
    result["independent_review"] = None
    if args.reviews:
        first, second = [ReviewSet.model_validate_json(p.read_text(encoding="utf-8")) for p in args.reviews]
        third = (ReviewSet.model_validate_json(args.adjudication.read_text(encoding="utf-8"))
                 if args.adjudication else None)
        ids = {c["id"] for c in cases}
        digest = hash_value((ROOT / "evaluation/fixtures/development/cases.json").read_bytes())
        labels = reconcile(first, second, ids, digest, third)
        result["independent_review"] = {
            "reviewer_agreement": metrics([(first.reviews[i].score, second.reviews[i].score)
                                           for i in sorted(ids)], ordinal_scale=True),
            "labels": labels, "comparisons": compare(rows, {k: v["score"]
                                                            for k, v in labels["human_reviewed_labels"].items()}),
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
