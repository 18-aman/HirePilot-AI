"""Diagnose archived synthetic assessments without contacting a provider."""

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from backend.agents.rubric_scoring import AnchorScorecard, QuestionRubric, aggregate
from backend.agents.scorecards import _unique_fields
from evaluation.run import load_fixtures
from evaluation.source import ROOT


ARCHIVE = ROOT / "evaluation/fixtures/rubric_replay/run-02-assessments.json"


def project_legacy(payload):
    projected = []
    for criterion in payload["criteria"]:
        if not isinstance(criterion.get("explanation"), str) or not criterion["explanation"].strip():
            return "missing_semantic_content_requires_regeneration", None
        score, status = criterion["score"], criterion["status"]
        if type(score) is not int:
            return "invalid_structure_requires_regeneration", None
        if (status, score) == ("absent", 0):
            anchor = "absent"
        elif (status, score) == ("incorrect", 0):
            anchor = "contradicted"
        elif (status, score) == ("met", 4) or status == "partial" and 1 <= score <= 3:
            anchor = f"anchor_{score}"
        else:
            return "conflicting_judgments_require_reevaluation", None
        projected.append({
            "criterion_id": criterion["criterion_id"], "anchor": anchor,
            "explanation": criterion["explanation"], "evidence": criterion["evidence"],
        })
    return "recoverable_deterministic_inconsistency", AnchorScorecard.model_validate({
        "criteria": projected, "requires_followup": payload["requires_followup"],
    })


def replay():
    cases = {case["id"]: case for case in load_fixtures("development", "cases")}
    rows = []
    for recorded in json.loads(ARCHIVE.read_text(encoding="utf-8")):
        case = cases[recorded["fixture_id"]]
        classification = "invalid_structure_requires_regeneration"
        checked = False
        try:
            classification, projected = project_legacy(json.loads(recorded["raw"], object_pairs_hook=_unique_fields))
            if projected:
                aggregate(QuestionRubric.model_validate(recorded["rubric"]), projected.materialize(), case["answer"])
                checked = True
            # Prior manual case inspection, not a production heuristic or a human reference score.
            if recorded["originally_accepted"]:
                classification = "technically_incorrect_requires_reevaluation"
        except (ValueError, TypeError, KeyError, ValidationError):
            classification = "invalid_structure_requires_regeneration"
        rows.append({"fixture_id": case["id"], "attempt": recorded["attempt"],
                     "run_02_accepted": recorded["originally_accepted"], "classification": classification,
                     "projected_structure_and_provenance_valid": checked,
                     "scored_in_replay": False})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"mode": "offline", "provider_requests": 0, "responses": replay()},
                                      indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
