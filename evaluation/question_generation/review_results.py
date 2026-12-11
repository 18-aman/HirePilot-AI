"""Summarize independently adjudicated pilot reviews after unblinding."""
import argparse
import json
from pathlib import Path

from evaluation.question_generation.metrics import adjudicated_pairs, reviewed_metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviews", required=True, type=Path)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    reviews = json.loads(args.reviews.read_text(encoding="utf-8"))
    key = json.loads(args.key.read_text(encoding="utf-8"))
    result = {"paired": adjudicated_pairs(reviews, key),
              "per_question": [{**key[row["blind_id"]], "blind_id": row["blind_id"], **reviewed_metrics(row)}
                               for row in reviews]}
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
