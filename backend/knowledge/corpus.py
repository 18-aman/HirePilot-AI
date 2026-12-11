"""Read local technical documents using an explicit metadata manifest."""
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DOMAINS = ("python", "dsa", "ml", "dl", "se", "sql", "os", "networks", "llm")
Difficulty = Literal["foundational", "intermediate", "advanced"]


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    file: str = Field(pattern=r"^[a-zA-Z0-9_-]+\.(md|txt)$")
    domain: Literal["python", "dsa", "ml", "dl", "se", "sql", "os", "networks", "llm"]
    competency: str = Field(min_length=1, pattern=r"^[a-z0-9]+(?: [a-z0-9]+)*$")
    difficulty: Difficulty
    attribution: str = Field(min_length=1)
    license: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    source_url: str | None = None
    review_status: Literal["unreviewed", "reviewed"]
    reviewed_question: str | None = Field(default=None, min_length=12, max_length=900)
    review_record: str | None = Field(default=None, validate_default=True)

    @field_validator("source_url")
    @classmethod
    def public_url(cls, value):
        if value is not None:
            url = urlsplit(value)
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                raise ValueError("source URL must be HTTPS without credentials")
        return value

    @field_validator("review_record")
    @classmethod
    def review_evidence(cls, value, info):
        if info.data.get("review_status") == "reviewed" and not (value and value.strip()):
            raise ValueError("reviewed sources require a review record")
        return value


    @model_validator(mode="after")
    def reviewed_question_requires_review(self):
        if self.reviewed_question and self.review_status != "reviewed":
            raise ValueError("A reviewed question requires recorded review")
        return self


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: str = Field(min_length=1)
    sources: list[Source] = Field(min_length=1)


@dataclass(frozen=True)
class Chunk:
    id: str
    source: Source
    heading: str
    text: str
    digest: str


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sections(text):
    """Split on headings outside fences and display math; keep whole sections."""
    heading, lines, fence, math = "overview", [], None, False
    for line in text.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker and not math:
            token = marker[1]
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and line.strip() == token:
                fence = None
        elif fence is None and line.strip() in ("$$", r"\[", r"\]"):
            math = line.strip() == r"\[" or (line.strip() == "$$" and not math)
        elif fence is None and not math and (match := re.match(r"^#{1,6}\s+(.+)$", line)):
            if any(item.strip() for item in lines):
                yield heading, "\n".join(lines).strip()
            heading, lines = match[1].strip(), []
            continue
        lines.append(line)
    if fence or math:
        raise ValueError("Unclosed code or math block")
    if any(item.strip() for item in lines):
        yield heading, "\n".join(lines).strip()


def load_corpus(root):
    root = Path(root).resolve()
    manifest_path = (root / "manifest.json").resolve()
    if manifest_path.parent != root:
        raise ValueError("Manifest outside corpus")
    manifest = Manifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    chunks, seen_ids, seen_text, seen_sources, seen_files = [], set(), set(), set(), set()
    for source in manifest.sources:
        if source.id in seen_sources or source.file in seen_files:
            raise ValueError("Duplicate technical source")
        seen_sources.add(source.id)
        seen_files.add(source.file)
        path = (root / source.file).resolve()
        if path.parent != root:
            raise ValueError("Document outside corpus")
        raw = path.read_text(encoding="utf-8")
        parts = list(sections(raw)) if path.suffix == ".md" else [("overview", raw.strip())]
        if not parts:
            raise ValueError(f"Empty document in {source.id}")
        for heading, body in parts:
            if not body or len(body) > 4000:
                raise ValueError(f"Empty or oversized section in {source.id}")
            chunk_id = source.id + "/" + re.sub(r"[^a-z0-9]+", "-", heading.casefold()).strip("-")
            fingerprint = digest(" ".join(body.casefold().split()))
            if chunk_id in seen_ids or fingerprint in seen_text:
                raise ValueError(f"Duplicate chunk in {source.id}")
            seen_ids.add(chunk_id)
            seen_text.add(fingerprint)
            chunks.append(Chunk(chunk_id, source, heading, body, digest(heading + "\n" + body)))
    identity = digest(json.dumps([manifest.model_dump(), [(c.id, c.digest) for c in chunks]], sort_keys=True))
    return manifest.version, identity, chunks
