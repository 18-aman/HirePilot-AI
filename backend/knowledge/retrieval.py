"""Local embedding and cosine search over a versioned technical corpus."""
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .corpus import DOMAINS, load_corpus

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
INDEX_SCHEMA = 1
DIFFICULTIES = ("foundational", "intermediate", "advanced")


class LocalEncoder:
    def __init__(self, model=DEFAULT_MODEL, revision=DEFAULT_REVISION, *, local_only=True):
        from sentence_transformers import SentenceTransformer

        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ValueError("Embedding revision must be a pinned commit")
        self.identity = [model, revision]
        self.model = SentenceTransformer(model, revision=revision, device="cpu",
                                         trust_remote_code=False, local_files_only=local_only)
        self.dimension = self.model.get_sentence_embedding_dimension()

    def encode(self, texts, *, query=False):
        if query and self.identity[0] == "BAAI/bge-small-en-v1.5":
            texts = ["Represent this sentence for searching relevant passages: " + text for text in texts]
        if any(len(self.model.tokenizer(text)["input_ids"]) > self.model.max_seq_length for text in texts):
            raise ValueError("Embedding input exceeds model token limit")
        return self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)


@dataclass(frozen=True)
class SearchRequest:
    competency: str
    job_role: str = ""
    seniority: str = ""
    difficulty: str | None = None
    topic: str = ""
    previous_questions: tuple[str, ...] = ()
    domain: str | None = None
    reviewed_only: bool = True
    exact_competency: bool = False


@dataclass(frozen=True)
class Hit:
    id: str
    score: float
    metadata: dict
    text: str
    digest: str

    def provenance(self):
        return {"chunk_id": self.id, "score": self.score, "source": self.metadata, "content_sha256": self.digest}


class DenseRetriever:
    def __init__(self, corpus, encoder, cache=None):
        import faiss
        import numpy as np

        self.version, self.fingerprint, self.chunks = load_corpus(corpus)
        self.encoder = encoder
        self.identity = {"schema": INDEX_SCHEMA, "corpus": self.fingerprint, "encoder": encoder.identity,
                         "dimension": encoder.dimension}
        cache_header = [INDEX_SCHEMA, encoder.identity, encoder.dimension]
        stored = {}
        cache = Path(cache) if cache else None
        if cache and cache.exists():
            snapshot = json.loads(cache.read_text(encoding="utf-8"))
            if snapshot["header"] != cache_header:
                raise ValueError("Incompatible embedding index cache")
            stored = snapshot["vectors"]
        missing = [chunk for chunk in self.chunks if chunk.digest not in stored]
        if missing:
            vectors = encoder.encode([c.heading + "\n" + c.text for c in missing])
            stored.update((c.digest, vector.tolist()) for c, vector in zip(missing, vectors, strict=True))
        current = {c.digest: stored[c.digest] for c in self.chunks}
        matrix = np.asarray(list(current.values()), dtype=np.float32)
        if matrix.shape != (len(self.chunks), encoder.dimension) or not np.isfinite(matrix).all():
            raise ValueError("Invalid embedding matrix")
        if not np.allclose(np.linalg.norm(matrix, axis=1), 1.0, atol=1e-4):
            raise ValueError("Embedding vectors must have unit norm")
        self.matrix = matrix
        self.faiss = faiss
        if cache and (missing or stored != current or not cache.exists()):
            from tempfile import NamedTemporaryFile

            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache.parent, delete=False) as handle:
                temporary = Path(handle.name)
                json.dump({"header": cache_header, "vectors": current}, handle)
            try:
                temporary.replace(cache)
            finally:
                temporary.unlink(missing_ok=True)

    def search(self, request, *, k=3, minimum_score=0.0):
        if k < 1 or not -1 <= minimum_score <= 1:
            raise ValueError("Invalid search settings")
        eligible = eligible_rows(request, self.chunks)
        if not eligible or not request.competency.strip():
            return []
        query = search_text(request)
        index = self.faiss.IndexFlatIP(self.encoder.dimension)
        index.add(self.matrix[eligible])
        scores, rows = index.search(self.encoder.encode([query], query=True), len(eligible))
        ranked = sorted(
            ((self.chunks[eligible[i]], float(score)) for score, i in zip(scores[0], rows[0], strict=True)
             if i >= 0 and score >= minimum_score), key=lambda item: (-item[1], item[0].id)
        )
        return [Hit(c.id, score, c.source.model_dump(), c.text, c.digest) for c, score in ranked[:k]]


def eligible_rows(request, chunks):
    if request.domain not in (None, *DOMAINS) or request.difficulty not in (None, *DIFFICULTIES):
        raise ValueError("Invalid retrieval metadata filter")
    asked = {text.strip().casefold() for text in request.previous_questions}
    return [
        i for i, c in enumerate(chunks)
        if (not request.reviewed_only or c.source.review_status == "reviewed")
        and (request.domain is None or c.source.domain == request.domain)
        and (request.difficulty is None or c.source.difficulty == request.difficulty)
        and (not request.exact_competency or c.source.competency == request.competency.casefold())
        and (not c.source.reviewed_question or c.source.reviewed_question.strip().casefold() not in asked)
    ]


def search_text(request):
    return " ".join(filter(None, (request.competency, request.topic, request.job_role, request.seniority)))


def approved_competency(raw, chunks):
    """Match deployment-owned technical labels. Never forward free-form session text."""
    phrases = {chunk.source.competency for chunk in chunks}
    matches = [label for label in phrases if re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", raw.casefold())]
    return matches[0] if len(matches) == 1 else ""
