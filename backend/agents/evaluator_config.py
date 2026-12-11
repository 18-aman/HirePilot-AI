"""Deployment-controlled evaluator selection, pinned to durable interview state."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from pydantic import Field

from .rubric_scoring import Criterion, RubricBody, RubricInterviewGraph, RubricScope, StrictModel
from .scorecards import _unique_fields


ORIGINAL = "original"
EXPERIMENTAL = "rubric-experimental"
ORIGINAL_VERSION = "phase4-scorecard-v1"
EXPERIMENTAL_VERSION = "rubric-v2/anchor-v2"


class CatalogEntry(StrictModel):
    question: str = Field(min_length=1)
    competency: str = Field(min_length=1)
    criteria: list[Criterion] = Field(min_length=1, max_length=8)
    optional_concepts: list[str]
    accepted_alternatives: list[str]
    common_misconceptions: list[str]

    def to_scope(self):
        scope = RubricScope(tuple(self.criteria), tuple(self.optional_concepts),
                            tuple(self.accepted_alternatives), tuple(self.common_misconceptions))
        RubricBody.model_validate({**scope.choices(), "criteria": [c.model_dump() for c in scope.criteria]})
        return scope


def parse_catalog(serialized):
    items = json.loads(serialized, object_pairs_hook=_unique_fields)
    if not isinstance(items, list) or not items:
        raise ValueError("An experimental evaluator catalog must be a nonempty array")
    scopes = {}
    for item in items:
        record = CatalogEntry.model_validate(item)
        key = record.question, record.competency
        if key in scopes:
            raise ValueError("Duplicate question and competency in evaluator catalog")
        scopes[key] = record.to_scope()
    return scopes


class ConfiguredEvaluator:
    """Pin mode, version, and catalog contents for worker-independent recovery."""

    def __init__(self, original, client, mode=ORIGINAL, catalog=None):
        if mode not in (ORIGINAL, EXPERIMENTAL):
            raise ValueError("HIREPILOT_EVALUATOR_MODE must be original or rubric-experimental")
        if mode == EXPERIMENTAL:
            if catalog is None:
                raise ValueError("Rubric experimental mode requires a reviewed catalog")
            parse_catalog(catalog)
            catalog = json.dumps(json.loads(catalog), sort_keys=True, separators=(",", ":"))
        elif catalog is not None:
            raise ValueError("A rubric catalog requires explicit rubric-experimental mode")
        self.original = original
        self.client = client
        self.catalog = catalog
        self.mode = mode

    @classmethod
    def from_environment(cls, original, client, environ):
        mode = environ.get("HIREPILOT_EVALUATOR_MODE", ORIGINAL)
        path = environ.get("HIREPILOT_RUBRIC_CATALOG")
        if mode not in (ORIGINAL, EXPERIMENTAL) or (path and mode != EXPERIMENTAL):
            return cls(original, client, mode, "" if path else None)
        return cls(original, client, mode, Path(path).read_text(encoding="utf-8") if path else None)

    @lru_cache(maxsize=16)
    def experimental_graph(self, catalog):
        return RubricInterviewGraph(self.original, self.client, scopes=parse_catalog(catalog) if catalog else {})

    def invoke(self, state):
        phase = state["phase"]
        if phase == "START":
            mode = self.mode
            catalog = self.catalog
        elif "evaluator_mode" in state:
            mode = state["evaluator_mode"]
            catalog = state.get("evaluator_catalog")
        else:
            # Preserve the treatment of sessions already issued by the old wrapper.
            mode = EXPERIMENTAL if any(t.get("rubric") or t.get("rubric_status")
                                       for t in state.get("turns", {}).values()) else ORIGINAL
            catalog = None
        if mode not in (ORIGINAL, EXPERIMENTAL):
            raise ValueError("Invalid persisted evaluator mode")
        version = EXPERIMENTAL_VERSION if mode == EXPERIMENTAL else ORIGINAL_VERSION
        if state.get("evaluator_version", version) != version:
            raise ValueError("Persisted evaluator version is not supported")
        catalog_digest = hashlib.sha256(catalog.encode()).hexdigest() if catalog else None
        if state.get("evaluator_catalog_sha256", catalog_digest) != catalog_digest:
            raise ValueError("Persisted evaluator catalog digest does not match")
        graph = self.experimental_graph(catalog) if mode == EXPERIMENTAL else self.original
        result = graph.invoke(state)
        if phase == "ASSESS":
            evaluation = result["last_evaluation"]
            active = state["turns"][state["active_turn_id"]]
            rubric = active.get("rubric") if mode == EXPERIMENTAL else None
            actual = (EXPERIMENTAL_VERSION if rubric and rubric.get("version") == "2"
                      else "rubric-v1/legacy-scorecard" if rubric else ORIGINAL_VERSION)
            method = evaluation.get("evaluation_method")
            if not method:
                method = "rubric" if rubric else "original_pending_rubric_review" if mode == EXPERIMENTAL else "original"
            result["last_evaluation"] = {**evaluation, "evaluation_method": method, "evaluator_version": actual}
        return {**result, "evaluator_mode": mode, "evaluator_version": version, "evaluator_catalog": catalog,
                "evaluator_catalog_sha256": catalog_digest}
