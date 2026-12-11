"""Prepare blind development packets and reconcile independent technical reviews."""

import argparse
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from evaluation.run import hash_value, load_fixtures
from evaluation.source import ROOT


class Review(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    score: int = Field(ge=1, le=10)
    rationale: str = Field(min_length=1)


class ReviewSet(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    reviewer_id: str = Field(min_length=1)
    fixture_sha256: str
    reviews: dict[str, Review]


def reconcile(first, second, fixture_ids, fixture_hash, adjudication=None):
    sets = [first, second] + ([adjudication] if adjudication else [])
    if len({s.reviewer_id for s in sets}) != len(sets) or any(s.fixture_sha256 != fixture_hash for s in sets):
        raise ValueError("Use distinct reviewers and the same development fixture revision")
    if any(set(s.reviews) != fixture_ids for s in (first, second)):
        raise ValueError("Both independent reviewers must cover every development case")
    disagreement = {i for i in fixture_ids if first.reviews[i].score != second.reviews[i].score}
    if adjudication and not adjudication.reviews.keys() <= disagreement:
        raise ValueError("Adjudicate only cases with disagreement")
    resolved, unresolved = {}, {}
    for i in sorted(fixture_ids):
        a, b = first.reviews[i], second.reviews[i]
        row = {"independent_reviews": {first.reviewer_id: a.model_dump(),
                                       second.reviewer_id: b.model_dump()}}
        if a.score == b.score:
            resolved[i] = {**row, "score": a.score, "label_status": "human_reviewed"}
        elif adjudication and i in adjudication.reviews:
            final = adjudication.reviews[i]
            resolved[i] = {**row, "score": final.score, "label_status": "human_reviewed",
                           "adjudication": {"reviewer_id": adjudication.reviewer_id, **final.model_dump()}}
        else:
            unresolved[i] = row
    return {"split": "development", "fixture_sha256": fixture_hash,
            "human_reviewed_labels": resolved, "unresolved": unresolved}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, nargs=2)
    parser.add_argument("--adjudication", type=Path)
    args = parser.parse_args()
    if args.adjudication and not args.reviews:
        parser.error("--adjudication requires --reviews")
    cases = load_fixtures("development", "cases")
    fixture_hash = hash_value((ROOT / "evaluation/fixtures/development/cases.json").read_bytes())
    if args.reviews:
        first, second = [ReviewSet.model_validate_json(path.read_text(encoding="utf-8")) for path in args.reviews]
        adjudication = (ReviewSet.model_validate_json(args.adjudication.read_text(encoding="utf-8"))
                        if args.adjudication else None)
        result = reconcile(first, second, {case["id"] for case in cases}, fixture_hash, adjudication)
    else:
        result = {"split": "development", "fixture_sha256": fixture_hash,
                  "cases": [{key: c[key] for key in ("id", "domain", "competency", "question", "answer")}
                            for c in cases]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
