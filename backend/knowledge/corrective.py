"""Bounded, local evidence assessment and corrective retrieval."""
import json
import re
from dataclasses import dataclass, field, replace
from time import perf_counter

from .corpus import digest
from .hybrid import INSTRUCTION, contradictory_wording
from .retrieval import eligible_rows

# Draft vocabulary used only for development. Deployment requires a reviewed file.
DRAFT_ALIASES = {
    "mutable defaults": ["list default", "default list", "omitted list argument", "default arguments"],
    "iterators": ["stopiteration", "generator empty", "second loop", "iterator exhaustion", "iterator"],
    "binary search": ["lower bound", "earliest occurrence", "sorted sequence"],
    "graph traversal": ["breadth first search", "bfs", "fewest transfers", "shortest path"],
    "data leakage": ["standardize the entire dataset", "preprocessing", "cross validation", "train validation split"],
    "forecast validation": ["rolling origin", "forecast", "forecasts", "forecasting", "time series", "future observations", "tomorrow", "backtest"],
    "backpropagation": ["chain rule", "gradient accumulation", "gradients", "upstream gradient"],
    "regularization": ["dropout", "random masks", "inverted dropout"],
    "idempotency": ["idempotency key", "duplicate writes", "second order", "lost response"],
    "test isolation": ["fake", "integration tests", "unit testing", "test double"],
    "transactions": ["serializable", "rollback", "commit", "transaction isolation"],
    "join semantics": ["left join", "unmatched rows", "null extension"],
    "virtual memory": ["tlb", "translation lookaside buffer", "page fault", "page tables", "physical memory"],
    "deadlock": ["lock ordering", "opposite orders", "circular wait"],
    "tcp streams": ["tcp recv", "recv", "message boundaries", "framing", "two sends"],
    "dns resolution": ["ttl", "time to live", "dns record", "recursive resolver"],
    "attention": ["causal mask", "future tokens", "dot product attention", "keys queries values"],
    "retrieval grounding": ["citation provenance", "valid citation", "retrieved quotation", "retrieval augmented generation"],
}
ACRONYMS = {"TLB": "translation lookaside buffer", "TTL": "time to live",
            "BFS": "breadth first search", "RAG": "retrieval augmented generation"}
IDENTIFIER = re.compile(r"`([^`]+)`|\b([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+|[A-Za-z]+_[A-Za-z0-9_]+|[A-Za-z_]\w*\(\))")
SCOPE = re.compile(r"^[a-z][a-z0-9 ]{0,79}$")
MAX_FACETS = 3


def normalized(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def contains(text, phrase):
    return f" {normalized(phrase)} " in f" {normalized(text)} "


@dataclass(frozen=True)
class Vocabulary:
    aliases: dict
    acronyms: dict
    review_record: str | None = None

    @classmethod
    def reviewed(cls, path):
        value = json.loads(path.read_text(encoding="utf-8"))
        if set(value) != {"aliases", "acronyms", "review_record"} or not isinstance(value["review_record"], str):
            raise ValueError("Invalid vocabulary review metadata")
        if not value["review_record"].strip() or not isinstance(value["aliases"], dict) or not isinstance(value["acronyms"], dict):
            raise ValueError("A reviewed vocabulary needs a review record and mappings")
        for scope, aliases in value["aliases"].items():
            if not SCOPE.fullmatch(scope) or not isinstance(aliases, list) or not all(
                isinstance(alias, str) and SCOPE.fullmatch(alias) and not INSTRUCTION.search(alias) for alias in aliases
            ):
                raise ValueError("Invalid approved technical alias")
        for token, phrase in value["acronyms"].items():
            if not re.fullmatch(r"[A-Z]{2,8}", token) or not isinstance(phrase, str) or not SCOPE.fullmatch(phrase) or INSTRUCTION.search(phrase):
                raise ValueError("Invalid approved acronym expansion")
        return cls(**value)

    def facets(self, query):
        return tuple(scope for scope, aliases in self.aliases.items()
                     if any(contains(query, phrase) for phrase in (scope, *aliases)))

    def identifiers(self, text):
        explicit = [left or right for left, right in IDENTIFIER.findall(text)]
        acronyms = [token for token in self.acronyms if re.search(r"\b" + token + r"\b", text)]
        return tuple(dict.fromkeys((*explicit, *acronyms)))

    def transformations(self, query, facets):
        compact = " ".join(query.split())
        changes = [{"kind": "normalize", "text": compact}] if compact != query else []
        changes.extend({"kind": "acronym", "from": token, "to": expansion}
                       for token, expansion in self.acronyms.items()
                       if re.search(r"\b" + token + r"\b", query))
        changes.extend({"kind": "alias", "from": alias, "to": scope} for scope in facets
                       for alias in self.aliases.get(scope, ()) if contains(query, alias))
        if len(facets) > 1:
            changes.append({"kind": "decompose", "facets": list(facets)})
        return changes


DRAFT = Vocabulary(DRAFT_ALIASES, ACRONYMS)


@dataclass
class Assessment:
    status: str
    reason: str
    required: tuple = ()
    covered: tuple = ()
    hits: list = field(default_factory=list)


@dataclass
class CorrectiveResult:
    hits: list
    reason: str | None
    trace: dict
    reranker_failed: bool = False


def consolidated(hits):
    ids, texts, safe = set(), set(), []
    for hit in hits:
        text = " ".join(hit.text.casefold().split())
        if hit.id not in ids and text not in texts and not INSTRUCTION.search(hit.text):
            ids.add(hit.id)
            texts.add(text)
            safe.append(hit)
    return safe


def literal(text, identifier):
    return bool(re.search(r"(?<![\w.+#])" + re.escape(identifier) + r"(?![\w+#])", text, re.I))


class EvidenceGate:
    def __init__(self, vocabulary):
        self.vocabulary = vocabulary

    def assess(self, request, hits):
        query = request.competency + " " + request.topic
        facets = (request.competency,) if request.exact_competency else self.vocabulary.facets(query)
        identifiers = self.vocabulary.identifiers(query)
        if not facets and not identifiers:
            return Assessment("insufficient", "unrecognized_technical_scope")
        if len(facets) > MAX_FACETS:
            return Assessment("insufficient", "too_many_competing_scopes", facets)
        supported = []
        covered = set()
        for hit in consolidated(hits):
            scope = hit.metadata["competency"]
            if request.reviewed_only and hit.metadata.get("review_status") != "reviewed":
                continue
            if request.domain is not None and hit.metadata.get("domain") != request.domain:
                continue
            if request.difficulty is not None and hit.metadata.get("difficulty") != request.difficulty:
                continue
            if facets and scope not in facets:
                continue
            content = hit.text
            provided = {ident for ident in identifiers if literal(content, ident)
                        or (ident.upper() in self.vocabulary.acronyms
                            and contains(content, self.vocabulary.acronyms[ident.upper()]))}
            if identifiers and not provided:
                continue
            supported.append(hit)
            if scope in facets:
                covered.add(scope)
            covered.update(provided)
        required = tuple(dict.fromkeys((*facets, *identifiers)))
        matched = tuple(item for item in required if item in covered)
        if not set(required) <= covered:
            return Assessment("ambiguous", "required_evidence_missing", required, matched)
        if contradictory_wording(supported):
            return Assessment("insufficient", "conflicting_passages", required, matched)
        return Assessment("sufficient", "supported_scope", required, matched, supported)


class CorrectiveRetriever:
    def __init__(self, dense, sparse, *, vocabulary=DRAFT, correction=True, depth=8):
        if dense.identity["corpus"] != sparse.identity["corpus"] or not 1 <= depth <= 32:
            raise ValueError("Incompatible corrective retrieval indexes or depth")
        self.dense, self.sparse, self.chunks = dense, sparse, dense.chunks
        self.gate, self.correction, self.depth = EvidenceGate(vocabulary), correction, depth
        self.identity = {**dense.identity, "evidence_policy": "scope-coverage-v1", "correction": correction,
                         "depth": depth, "vocabulary_sha256": digest(json.dumps(vars(vocabulary), sort_keys=True))}

    def search_with_trace(self, request, *, k=3, minimum_score=.25):
        if k < 1:
            raise ValueError("Invalid result depth")
        query = (request.competency + " " + request.topic).strip()
        trace = {"original_query": query, "attempts": 0, "transformations": [], "correction_ms": 0.0}
        if not query or not eligible_rows(request, self.chunks):
            reason = "no_eligible_sources" if query else "empty_query"
            trace.update(initial_status="insufficient", initial_reason=reason, status="insufficient",
                         required=[], covered=[], output_covered=[])
            return CorrectiveResult([], reason, trace)
        initial = self.dense.search(request, k=self.depth, minimum_score=minimum_score)
        assessed = self.gate.assess(request, initial)
        trace.update(initial_status=assessed.status, initial_reason=assessed.reason)
        if assessed.status == "ambiguous" and self.correction:
            start = perf_counter()
            trace["attempts"] = 1
            try:
                additional = self.correct(request, query, trace)
                assessed = self.gate.assess(request, initial + additional)
            except Exception:
                assessed = replace(assessed, reason="correction_failed")
            trace["correction_ms"] = (perf_counter() - start) * 1000
        chosen, covered = [], set()
        # Choose complementary evidence before second passages for the same scope.
        pending = list(assessed.hits)
        while pending and len(chosen) < k:
            def contributes(hit):
                single = set(self.gate.assess(request, [hit]).covered)
                return len(single - covered)
            best = max(pending, key=contributes)
            pending.remove(best)
            chosen.append(best)
            covered.update(self.gate.assess(request, [best]).covered)
        trace.update(status=assessed.status, required=list(assessed.required), covered=list(assessed.covered),
                     output_covered=[item for item in assessed.required if item in covered])
        if assessed.status == "sufficient" and not set(assessed.required) <= covered:
            trace["status"] = "insufficient"
            return CorrectiveResult([], "result_depth_insufficient", trace)
        return CorrectiveResult(chosen, None if chosen else assessed.reason, trace)

    def correct(self, request, query, trace):
        vocabulary = self.gate.vocabulary
        facets = (request.competency,) if request.exact_competency else vocabulary.facets(query)
        trace["transformations"] = vocabulary.transformations(query, facets)
        expansions = [row["to"] for row in trace["transformations"] if row["kind"] == "acronym"]
        if request.exact_competency:
            queries = [replace(request, topic=" ".join([request.topic, *expansions]))]
        else:
            queries = [replace(request, competency=" ".join([*query.split(), *facets, *expansions]), topic="")]
            queries.extend(replace(request, competency=facet, topic="", exact_competency=True) for facet in facets)
        trace["transformations"].append({"kind": "bm25", "requests": [
            {"competency": item.competency, "topic": item.topic, "exact": item.exact_competency} for item in queries]})
        return [hit for item in queries for hit in self.sparse.search(item, k=self.depth)]
