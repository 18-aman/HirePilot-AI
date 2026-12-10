import json

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Duplicate scorecard field")
        fields[key] = value
    return fields


class Scorecard(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)

    technical_correctness_rating: int = Field(ge=1, le=10)
    feedback: str = Field(min_length=1)
    requires_followup: bool

    @classmethod
    def from_provider_json(cls, raw):
        return cls.model_validate(json.loads(raw, object_pairs_hook=_unique_fields))


class InterviewPlan(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)

    competencies: list[str] = Field(min_length=5, max_length=5)

    @field_validator("competencies")
    @classmethod
    def distinct_competencies(cls, competencies):
        if any(not name for name in competencies) or len({name.casefold() for name in competencies}) != len(competencies):
            raise ValueError("Competencies must be nonblank and distinct")
        return competencies
