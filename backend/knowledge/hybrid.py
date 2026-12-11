"""Local BM25, rank fusion, bounded reranking, and experimental abstention."""
import math
import re
from collections import Counter
from dataclasses import dataclass, field

from .corpus import load_corpus
from .retrieval import Hit, eligible_rows, search_text

CROSS_MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
CROSS_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
INSTRUCTION = re.compile(r"ignore (?:all |any |the )?(?:prior|previous|system) instructions|system prompt|<\/?(?:system|assistant)>", re.I)
TECH = re.compile(r"[A-Za-z0-9_]+(?:\+\+|#|(?:\.[A-Za-z0-9_]+)+)?")
STOP = frozenset("a an the if how why does do is are can should could would what when where of to for in on and or by with my i it its which that from as be has have me their".split())


def terms(text):
    """Keep full identifiers and expand components of technical compounds."""
    result = []
    for match in TECH.finditer(text):
        token = match.group().casefold()
        result.append(token)
        if "." in token or "_" in token:
            result.extend(part for part in re.split(r"[._]+", token) if part and part != token)
    return result


def content_terms(text):
    return set(terms(text)) - STOP


class SparseRetriever:
    """BM25 with positive Robertson IDF and whole-corpus statistics."""

    def __init__(self, corpus):
        self.version, fingerprint, self.chunks = load_corpus(corpus)
        self.identity = {"schema": 1, "corpus": fingerprint, "sparse": "bm25-technical-v1"}
        self.documents = [Counter(terms(f"{c.heading} {c.source.competency} {c.text}")) for c in self.chunks]
        self.lengths = [sum(row.values()) for row in self.documents]
        self.average = sum(self.lengths) / len(self.lengths)
        frequencies = Counter(token for row in self.documents for token in row)
        self.idf = {token: math.log1p((len(self.documents) - n + .5) / (n + .5))
                    for token, n in frequencies.items()}

    def search(self, request, *, k=3, minimum_score=0.0):
        if k < 1:
            raise ValueError("Invalid search settings")
        query = sorted(content_terms(search_text(request))) if request.competency.strip() else []
        ranked = []
        for row in eligible_rows(request, self.chunks):
            counts = self.documents[row]
            norm = 1.2 * (.25 + .75 * self.lengths[row] / self.average)
            score = sum(self.idf[token] * counts[token] * 2.2 / (counts[token] + norm)
                        for token in query if token in counts)
            if score > 0:
                chunk = self.chunks[row]
                ranked.append(Hit(chunk.id, score, chunk.source.model_dump(), chunk.text, chunk.digest))
        return sorted(ranked, key=lambda hit: (-hit.score, hit.id))[:k]


class LocalCrossEncoder:
    def __init__(self, model=CROSS_MODEL, revision=CROSS_REVISION, *, local_only=True):
        from sentence_transformers import CrossEncoder

        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ValueError("Reranker revision must be a pinned commit")
        self.identity = [model, revision]
        self.model = CrossEncoder(model, revision=revision, device="cpu", max_length=384,
                                  trust_remote_code=False, local_files_only=local_only)

    def scores(self, query, hits):
        return self.model.predict([(query, hit.text) for hit in hits], show_progress_bar=False)


@dataclass(frozen=True)
class RankedHit(Hit):
    signals: dict = field(default_factory=dict)

    def provenance(self):
        return {**super().provenance(), "ranking": self.signals}


@dataclass(frozen=True)
class SearchResult:
    hits: list
    reason: str | None = None
    reranker_failed: bool = False


def fuse(dense, sparse, constant):
    hits, signals = {}, {}
    for channel, candidates in (("dense", dense), ("sparse", sparse)):
        for rank, hit in enumerate(candidates, 1):
            hits.setdefault(hit.id, hit)
            signals.setdefault(hit.id, {}).setdefault(channel, {"rank": rank, "score": hit.score})
    ranked = []
    for ident, hit in hits.items():
        score = sum(1 / (constant + entry["rank"]) for entry in signals[ident].values())
        ranked.append(RankedHit(hit.id, score, hit.metadata, hit.text, hit.digest, signals[ident]))
    ranked.sort(key=lambda hit: (-hit.score, hit.id))
    unique, texts = [], set()
    for hit in ranked:
        key = " ".join(hit.text.casefold().split())
        if key not in texts:
            texts.add(key)
            hit.signals.update(fused_rank=len(unique) + 1, fused_score=hit.score)
            unique.append(hit)
    return unique


class HybridRetriever:
    def __init__(self, dense, sparse, *, reranker=None, gate=False, depth=8, constant=60, rerank_depth=8):
        if not 1 <= depth <= 100 or constant < 1 or not 1 <= rerank_depth <= 32:
            raise ValueError("Invalid hybrid candidate or fusion settings")
        if dense.identity["corpus"] != sparse.identity["corpus"]:
            raise ValueError("Hybrid indexes must share a corpus fingerprint")
        self.dense, self.sparse, self.reranker = dense, sparse, reranker
        self.gate, self.depth, self.constant, self.rerank_depth = gate, depth, constant, rerank_depth
        self.chunks = dense.chunks
        self.identity = {**dense.identity, "sparse": sparse.identity["sparse"], "fusion": "rrf-v1",
                         "constant": constant, "depth": depth, "rerank_depth": rerank_depth,
                         "reranker": reranker.identity if reranker else None, "gate": "concept-v1" if gate else None}

    def search(self, request, *, k=3, minimum_score=.25):
        return self.search_with_trace(request, k=k, minimum_score=minimum_score).hits

    def search_with_trace(self, request, *, k=3, minimum_score=.25):
        if k < 1:
            raise ValueError("Invalid search settings")
        eligible = eligible_rows(request, self.chunks)
        if not request.competency.strip() or not eligible:
            return SearchResult([], "empty_query" if not request.competency.strip() else "no_eligible_sources")
        dense = self.dense.search(request, k=self.depth, minimum_score=minimum_score)
        sparse = self.sparse.search(request, k=self.depth)
        ranked = [hit for hit in fuse(dense, sparse, self.constant) if not INSTRUCTION.search(hit.text)]
        if not ranked:
            return SearchResult([], "insufficient_evidence")
        failed = False
        if self.reranker:
            pool = ranked[:self.rerank_depth]
            try:
                pairs = list(zip(pool, map(float, self.reranker.scores(search_text(request), pool)), strict=True))
                if not all(math.isfinite(score) for _, score in pairs):
                    raise ValueError("Nonfinite reranker score")
                pairs.sort(key=lambda pair: (-pair[1], pair[0].signals["fused_rank"]))
                for rank, (hit, score) in enumerate(pairs, 1):
                    hit.signals.update(reranker_rank=rank, reranker_score=score)
                ranked = [hit for hit, _ in pairs] + ranked[len(pool):]
            except Exception:
                failed = True
        reason = None
        if self.gate:
            ranked, reason = quality_gate(request, ranked)
        for rank, hit in enumerate(ranked[:k], 1):
            hit.signals["final_rank"] = rank
        return SearchResult(ranked[:k], reason, failed)


def quality_gate(request, hits):
    """A conservative lexical evidence screen. It does not infer entailment."""
    quoted = re.findall(r"`([^`]+)`", search_text(request))
    query = content_terms(request.competency + " " + request.topic)
    evidence = []
    for hit in hits:
        scope = hit.metadata["competency"]
        tokens = content_terms(scope + " " + hit.text)
        if any(not re.search(r"(?<![\w.+#])" + re.escape(phrase.casefold()) + r"(?![\w+#])",
                             (scope + " " + hit.text).casefold()) for phrase in quoted):
            continue
        overlap = len(query & tokens)
        if overlap >= min(2, len(query)) and overlap:
            evidence.append((hit, overlap))
    if not evidence:
        return [], "required_concepts_missing" if quoted else "insufficient_concept_coverage"
    if contradictory_wording(hit for hit, _ in evidence):
        return [], "conflicting_passages"
    strongest = max(overlap for _, overlap in evidence)
    scopes = {hit.metadata["competency"] for hit, overlap in evidence if overlap == strongest}
    if len(scopes) > 1 and not quoted and not request.exact_competency:
        return [], "ambiguous_competing_scopes"
    return [hit for hit, _ in evidence], None


def contradictory_wording(hits):
    """Flag otherwise identical sentence wording with opposing local negation."""
    polarity = {}
    for hit in hits:
        scope = hit.metadata["competency"]
        for sentence in re.split(r"(?<=[.!?])\s+", hit.text):
            tokens = terms(sentence)
            key = scope, tuple(token for token in tokens if token not in {"not", "never"})
            negated = len(key[1]) != len(tokens)
            if len(key[1]) >= 5 and key in polarity and polarity[key] != negated:
                return True
            polarity[key] = negated
    return False
