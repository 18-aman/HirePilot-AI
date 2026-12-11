"""Isolated shadow replay for synthetic fixtures or explicitly authorized test bundles."""

import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace

from pydantic import Field

from backend.agents.rubric_scoring import QuestionRubric, StrictModel, assess_turn
from evaluation.full_development import OUT
from evaluation.run import load_fixtures
from evaluation.source import completion


class TestBundle(StrictModel):
    session_id: str = Field(min_length=1)
    rubric: QuestionRubric
    answer: str = Field(min_length=1)


def shadow_once(bundle, assessor_client, *, enabled, eligible_session_ids):
    if not enabled or bundle.session_id not in eligible_session_ids:
        raise PermissionError("Shadow evaluation is disabled or the test session is not authorized")
    rubric = bundle.rubric
    turn = {"turn_id": rubric.question_id, "question": rubric.question, "competency": rubric.competency,
            "answer": bundle.answer, "rubric": rubric.model_dump(), "parent_turn_id": None}
    return {"test_session_id": bundle.session_id, "mode": "isolated-shadow",
            "affects_primary_score": False, "evaluation": assess_turn(assessor_client, turn)}


def development_bundle(fixture_id):
    case = next((c for c in load_fixtures("development", "cases") if c["id"] == fixture_id), None)
    if case is None:
        raise ValueError("Unknown synthetic development fixture")
    path = OUT / "checkpoint.json"
    data = json.loads(path.read_text(encoding="utf-8"))["rubrics"][case["pair_id"]]
    rubric = QuestionRubric.model_validate(data)
    if (rubric.question, rubric.competency) != (case["question"], case["competency"]):
        raise ValueError("Frozen synthetic rubric does not match the question")
    return TestBundle(session_id=f"synthetic:{fixture_id}", rubric=rubric, answer=case["answer"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--synthetic-case")
    inputs.add_argument("--authorized-test-bundle", type=Path)
    parser.add_argument("--responses", required=True, type=Path,
                        help="One or two recorded synthetic or authorized test provider outputs")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if os.getenv("HIREPILOT_SHADOW_ENABLED", "false") != "true":
        parser.error("Enable standalone shadow evaluation explicitly with HIREPILOT_SHADOW_ENABLED=true")
    if args.synthetic_case:
        bundle = development_bundle(args.synthetic_case)
        eligible = {bundle.session_id}
    else:
        bundle = TestBundle.model_validate_json(args.authorized_test_bundle.read_text(encoding="utf-8"))
        eligible = set(filter(None, os.getenv("HIREPILOT_SHADOW_TEST_SESSION_IDS", "").split(",")))
    outputs = json.loads(args.responses.read_text(encoding="utf-8"))
    if not isinstance(outputs, list) or not 1 <= len(outputs) <= 2 or not all(isinstance(r, str) for r in outputs):
        parser.error("Responses must be a JSON array of one or two recorded output strings")
    replies = iter(outputs)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **_: completion(next(replies, None))
    )))
    result = shadow_once(bundle, client, enabled=True, eligible_session_ids=eligible)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
