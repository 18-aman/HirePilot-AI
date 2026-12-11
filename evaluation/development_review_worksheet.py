"""Build blind development review packets without scores or model identities."""

import argparse
import csv
import json
from pathlib import Path

from evaluation.full_development import ORIGINAL_FILE, OUT
from evaluation.run import hash_value, load_fixtures


def write(path, fields, rows):
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cases = {c["id"]: c for c in load_fixtures("development", "cases")}
    write(args.output / "reference-worksheet.csv",
          ("id", "domain", "question", "answer", "reviewer_score_1_to_10", "reviewer_rationale"),
          cases.values())
    semantic, key = [], {}
    for method, path in (("original", ORIGINAL_FILE), ("rubric", OUT / "results.json")):
        for row in json.loads(path.read_text(encoding="utf-8"))["cases"]:
            if row["repeat"] != 1 or row["score"] is None:
                continue
            fixture = cases[row["fixture_id"]]
            # Opaque IDs let the coordinator join reviews without exposing the method to reviewers.
            review_id = hash_value(f"{method}:{row['fixture_id']}:phase5c".encode())[:12]
            key[review_id] = {"method": method, "fixture_id": fixture["id"]}
            details = row.get("evaluation_details") or []
            details = [{k: criterion[k] for k in ("concept", "evidence", "explanation") if k in criterion}
                       for criterion in details]
            semantic.append({"review_id": review_id, "question": fixture["question"], "answer": fixture["answer"],
                             "feedback": row.get("feedback"),
                             "criterion_evidence_if_available": json.dumps(details, ensure_ascii=False)})
    write(args.output / "semantic-worksheet.csv",
          ("review_id", "question", "answer", "feedback", "criterion_evidence_if_available", "quote_check",
           "technical_correctness", "scope_fairness", "missed_valid_alternative", "reviewer_rationale"),
          sorted(semantic, key=lambda row: row["review_id"]))
    with (args.output / "coordinator-key.json").open("x", encoding="utf-8") as handle:
        json.dump(key, handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
