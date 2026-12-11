"""Replay archived rubric generation responses entirely offline."""

import argparse
import json
import re
from pathlib import Path

from pydantic import ValidationError

from backend.agents.rubric_scoring import RubricBody, RubricDraft, ScopeViolation, compile_rubric, header
from backend.agents.scorecards import _unique_fields
from evaluation.pilot_rubric_scopes import PILOT_SCOPES
from evaluation.run import load_fixtures
from evaluation.source import ROOT


REPLAY_FIXTURE = ROOT / "evaluation/fixtures/rubric_replay/run-01.json"


def normalized(text):
    return " ".join(re.findall(r"[\w]+", text.casefold()))


def replay(record, case):
    draft = json.loads(record["raw"], object_pairs_hook=_unique_fields)
    criteria = draft["criteria"]
    normalized_ids = [c["id"].strip().lower() for c in criteria]
    id_changes = sum(c["id"] != new for c, new in zip(criteria, normalized_ids))
    errors = []
    try:
        RubricBody.model_validate(draft)
    except ValidationError as exc:
        errors = [{"path": ".".join(map(str, item["loc"])), "type": item["type"], "message": item["msg"]}
                  for item in exc.errors(include_input=False)]
    # This projection checks old content against v2 scope for diagnosis only.
    # It never converts an invalid legacy response into a scoring rubric.
    scope = PILOT_SCOPES[(case["question"], case["competency"])]
    semantic_error = None
    try:
        projection = RubricDraft.model_validate({key: draft[key] for key in RubricDraft.model_fields})
        compile_rubric(projection, header(case["question"], case["competency"]), scope)
    except (ScopeViolation, ValidationError) as exc:
        semantic_error = str(exc) if isinstance(exc, ScopeViolation) else "Invalid content field type"
    if semantic_error is None and set(draft["required_concepts"]) != set(scope.choices()["required_concepts"]):
        semantic_error = "Legacy required concepts do not match configured scope"
    optional = [normalized(term) for term in draft["optional_concepts"]]
    promoted = sorted({term for term in optional if term and any(
        f" {term} " in f" {normalized(criterion['concept'])} "
        for criterion in criteria if isinstance(criterion.get("concept"), str)
    )})
    return {"id": record["id"], "legacy_ids_normalized": id_changes,
            "normalized_id_collision": len(normalized_ids) != len(set(normalized_ids)),
            "legacy_validation_errors_after_id_normalization": errors,
            "scope_projection_error": semantic_error, "optional_concepts_in_weighted_criteria": promoted,
            "accepted_for_scoring": not errors and semantic_error is None and not promoted}


def run_replay():
    cases = {c["id"]: c for c in load_fixtures("development", "cases")}
    records = json.loads(REPLAY_FIXTURE.read_text(encoding="utf-8"))
    return [replay(record, cases[record["fixture_id"]]) for record in records]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = run_replay()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"mode": "offline", "provider_requests": 0, "responses": rows},
                                      indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
