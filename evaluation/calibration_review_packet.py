"""Produce an answer-and-rubric packet with scores and evaluator identities removed."""

import argparse
import json
from pathlib import Path

from evaluation.development_rubric_scopes import DEVELOPMENT_SCOPES
from evaluation.run import hash_value, load_fixtures
from evaluation.source import ROOT


def packet():
    case_path = ROOT / "evaluation/fixtures/development/cases.json"
    cases = []
    for case in load_fixtures("development", "cases"):
        competency, question, scope = DEVELOPMENT_SCOPES[case["pair_id"]]
        if (competency, question) != (case["competency"], case["question"]):
            raise ValueError("Review scope does not match the development question")
        cases.append({"fixture_id": case["id"], "domain": case["domain"], "question": question,
                      "answer": case["answer"], "required_concepts": scope.choices()["required_concepts"],
                      "accepted_alternatives": list(scope.accepted_alternatives),
                      "optional_concepts": list(scope.optional_concepts),
                      "criteria": [{**criterion.model_dump(exclude={"allow_previous_context"}),
                                    "reviewer_anchor": None, "reviewer_justification": None}
                                   for criterion in scope.criteria],
                      "reviewer_score_1_to_10": None, "reviewer_rationale": None})
    # Mix paraphrases and domains while retaining a reproducible order.
    cases.sort(key=lambda case: hash_value(f"phase5d:{case['fixture_id']}".encode()))
    return {"split": "development", "fixture_sha256": hash_value(case_path.read_bytes()), "cases": cases}


def markdown(packet):
    lines = ["# Blinded technical review worksheet", "",
             "Complete this independently. Score the answer against the question. Use the criterion anchors as a guide, "
             "check accepted technical alternatives, and record why each anchor applies. Optional topics earn no mandatory "
             "credit or penalty. Flag a misleading criterion in your justification. For the overall 1–10 review score, "
             "explain any difference from your criterion judgments.", ""]
    for case in packet["cases"]:
        lines += [f"## {case['fixture_id']}", "", f"**Question** {case['question']}", "",
                  f"**Answer** {case['answer']}", "",
                  "**Applicable concepts** " + " · ".join(case["required_concepts"]), "",
                  "**Accepted alternatives** " + (" · ".join(case["accepted_alternatives"]) or "Use technical judgment"), "",
                  "**Optional concepts** " + (" · ".join(case["optional_concepts"]) or "None listed"), ""]
        for c in case["criteria"]:
            lines += [f"**{c['concept']} ({c['weight']}%)**", ""]
            lines += [f"- Anchor {i} — {text}" for i, text in enumerate(c["anchors"])]
            lines += ["", "Reviewer anchor ___", "", "Criterion justification __________________________________", ""]
        lines += ["Overall score (1–10) ___", "", "Overall justification __________________________________", ""]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = packet()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, content in (("worksheet.json", json.dumps(result, indent=2) + "\n"),
                          ("worksheet.md", markdown(result))):
        with (args.output / name).open("x", encoding="utf-8") as file:
            file.write(content)


if __name__ == "__main__":
    main()
