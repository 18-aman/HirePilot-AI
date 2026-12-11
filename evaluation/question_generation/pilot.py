"""Paired Phase 7A question-generation benchmark and approval-gated pilot."""
import argparse
import json
import random
from pathlib import Path
from time import perf_counter, sleep
from types import SimpleNamespace

from backend.agents.grounded_questions import GroundedGraph, POLICY
from backend.agents.prompts import QUESTION_GENERATION_PROMPT
from backend.knowledge.corpus import digest, load_corpus
from backend.knowledge.corrective import CorrectiveRetriever, Vocabulary
from backend.knowledge.hybrid import SparseRetriever
from backend.knowledge.retrieval import DEFAULT_MODEL, DEFAULT_REVISION, DenseRetriever, LocalEncoder, SearchRequest
from evaluation.question_generation.metrics import citation_validity, context_scores, normalized, summary
from evaluation.source import graph_namespace

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "evaluation/question_generation/development.json"
CORPUS = ROOT / "knowledge_base"
MODEL = "openai/gpt-oss-20b"
MAX_COMPLETION = 768
MAX_ATTEMPT_RESERVATION = 4000


def fixture():
    raw = FIXTURE.read_text(encoding="utf-8")
    data = json.loads(raw)
    if data["split"] != "qgen-development":
        raise ValueError("Only the question-generation development fixture is supported")
    return data["cases"], digest(raw)


def state_for(case):
    turns = {f"synthetic-{i}": {"turn_id": f"synthetic-{i}", "position": i, "competency": case["competency"],
                               **turn} for i, turn in enumerate(case["history"], 1)}
    return {"phase": "NEXT", "target_competency": case["competency"], "competencies": [case["competency"]],
            "interview_role": case["role"], "route_token": "FOLLOW_UP" if turns else "CONTINUE",
            "active_turn_id": next(reversed(turns), None), "turns": turns, "candidate_profile": {},
            "job_profile": {"required_experience_level": case["seniority"]},
            "job_description": f"{case['role']}, {case['seniority']}. {case['requirements']} {case['optional_instruction']}",
            "follow_up_reason": case["requirements"] if turns else None}


def preflight(corpus, cases):
    version, fingerprint, chunks = load_corpus(corpus)
    baseline = {chunk.id: chunk.digest for chunk in load_corpus(CORPUS)[2]}
    if {chunk.id: chunk.digest for chunk in chunks} != baseline:
        raise ValueError("A reviewed pilot corpus must preserve frozen chunk IDs and content")
    reviewed = {chunk.id for chunk in chunks if chunk.source.review_status == "reviewed" and chunk.source.review_record}
    for case in cases:
        expected = set(case["provisional_context_ids"])
        eligible = {chunk.id for chunk in chunks if chunk.id in reviewed and chunk.source.difficulty == case["difficulty"]
                    and chunk.source.competency == case["competency"] and chunk.source.domain == case["domain"]}
        if not expected or not expected <= eligible:
            return {"ready": False, "reason": "independent_source_approval_missing", "corpus_version": version,
                    "corpus_fingerprint": fingerprint, "approved_chunks": len(reviewed),
                    "pilot_cases": [item["id"] for item in cases]}
    return {"ready": True, "corpus_version": version, "corpus_fingerprint": fingerprint,
            "approved_chunks": len(reviewed), "pilot_cases": [item["id"] for item in cases]}


class BudgetStop(RuntimeError):
    pass


class Telemetry:
    """Sequential client wrapper. No provider requests are retried automatically."""

    def __init__(self, client, *, live=False, reserved_tokens=0, pace_seconds=0, requests=18):
        self.client, self.live, self.remaining = client, live, reserved_tokens
        self.pace_seconds, self.max_requests = pace_seconds, requests
        self.attempts, self.next_start, self.stopped = [], 0, None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        prompt_bytes = len(json.dumps(kwargs["messages"], ensure_ascii=False).encode("utf-8"))
        reservation = prompt_bytes + MAX_COMPLETION + 128
        if self.live and (self.stopped or len(self.attempts) >= self.max_requests
                          or reservation > min(MAX_ATTEMPT_RESERVATION, self.remaining)):
            self.stopped = self.stopped or "request_or_token_budget"
            raise BudgetStop(self.stopped)
        if kwargs["model"] != MODEL:
            raise ValueError("Unexpected generation model")
        pause = max(0, self.next_start - perf_counter())
        if pause:
            sleep(pause)
        start = perf_counter()
        self.next_start = start + self.pace_seconds
        if self.live:
            self.remaining -= reservation
        record = {"model": kwargs["model"], "prompt_sha256": digest(kwargs["messages"][0]["content"]),
                  "resolved_model": None, "system_fingerprint": None, "latency_ms": None,
                  "prompt_tokens": None, "completion_tokens": None, "total_tokens": None,
                  "reserved_tokens": reservation, "pacing_ms": pause * 1000, "error": None}
        self.attempts.append(record)
        try:
            result = self.client.chat.completions.create(**kwargs, max_completion_tokens=MAX_COMPLETION)
            usage = getattr(result, "usage", None)
            record.update({key: getattr(usage, key, None) for key in ("prompt_tokens", "completion_tokens", "total_tokens")})
            record["resolved_model"] = getattr(result, "model", None)
            record["system_fingerprint"] = getattr(result, "system_fingerprint", None)
            if self.live and record["total_tokens"] is not None and record["total_tokens"] > reservation:
                self.stopped = "unexpected_token_usage"
            return result
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            record["error"] = {"type": type(exc).__name__, "http_status": status}
            if self.live and status in {401, 402, 403, 429}:
                self.stopped = "provider_denied_or_limited"
            raise
        finally:
            record["latency_ms"] = (perf_counter() - start) * 1000


class PairRunner:
    def __init__(self, telemetry, retriever):
        self.provider = telemetry
        self.nodes = SimpleNamespace(**graph_namespace(telemetry, compiled=True))
        self.grounded = GroundedGraph(self.nodes, retriever)

    def run(self, case, mode):
        state = state_for(case)
        first = len(self.provider.attempts)
        question, citations, evidence, retrieval_ms = None, [], [], None
        status, reason, trace = "generation_failed", None, None
        generation_ms = None
        try:
            if mode == "B":
                start = perf_counter()
                state["retrieval_profile"] = self.grounded.profile
                context = self.grounded.retrieve(state)["retrieval_context"]
                retrieval_ms = (perf_counter() - start) * 1000
                state["retrieval_context"] = context
                trace = context.get("assessment")
                evidence = [{**hit.provenance(), "text": hit.text} for hit in context.get("hits", [])]
            start = perf_counter()
            try:
                result = self.nodes.generate_question(state) if mode == "A" else self.grounded.generate(state)
            finally:
                generation_ms = (perf_counter() - start) * 1000
            question = result["current_question"]
            grounding = result.get("question_grounding", {})
            status = grounding.get("status", "original")
            reason = grounding.get("reason")
            citations = grounding.get("citations", [])
        except Exception as exc:
            reason = str(exc) if isinstance(exc, BudgetStop) else type(exc).__name__
        return {"case_id": case["id"], "mode": mode, "question": question, "status": status, "reason": reason,
                "sources": evidence, "citations": citations, "evidence_trace": trace,
                "citation_valid": citation_validity(citations, evidence),
                "duplicates_prior": any(normalized(turn["question"]) == normalized(question)
                                        for turn in case["history"]) if question else None,
                "retrieval_ms": retrieval_ms, "generation_ms": generation_ms,
                **(context_scores([hit["chunk_id"] for hit in evidence], case["provisional_context_ids"])
                   if mode == "B" else {"context_precision": None, "context_recall": None}),
                "attempts": self.provider.attempts[first:]}


def blind(cases, rows, seed):
    rng = random.Random(seed)
    key, quality, citations = {}, [], []
    case_order = list(cases)
    rng.shuffle(case_order)
    for case in case_order:
        pair = [row for row in rows if row["case_id"] == case["id"] and row["question"]]
        rng.shuffle(pair)
        for row in pair:
            ident = f"Q-{rng.getrandbits(80):020x}"
            key[ident] = {"case_id": case["id"], "mode": row["mode"]}
            quality.append({"blind_id": ident,
                            **{k: case[k] for k in ("role", "seniority", "difficulty", "competency",
                                                  "requirements", "history", "optional_instruction")},
                            "question": row["question"]})
            citations.append({"blind_id": ident, "question": row["question"], "citations": row["citations"],
                              "retrieved_evidence": row["sources"]})
    return quality, citations, key


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=2)
        file.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reviewed-vocabulary", type=Path)
    parser.add_argument("--execute-approved-free-tier", action="store_true")
    parser.add_argument("--confirmed-remaining-free-tokens", type=int, default=0)
    parser.add_argument("--confirmed-remaining-free-requests", type=int, default=0)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new output directory")
    cases, fixture_sha = fixture()
    pilot = [case for case in cases if case["pilot"]]
    readiness = preflight(args.corpus, pilot)
    readiness.update(fixture_sha256=fixture_sha, estimated_primary_requests=12, maximum_requests=18,
                     maximum_tokens_reserved=18 * MAX_ATTEMPT_RESERVATION, live_requests=0,
                     model=MODEL, embedding=[DEFAULT_MODEL, DEFAULT_REVISION],
                     prompt_hashes={"A": digest(QUESTION_GENERATION_PROMPT), "B": digest(POLICY)},
                     retrieval={"gate": "scope-coverage-v1", "correction": False, "candidate_depth": 8,
                                "minimum_cosine": .25, "reviewed_only": True})
    write_new(args.out / "preflight.json", readiness)
    if not args.execute_approved_free_tier:
        return
    if (not readiness["ready"] or not args.reviewed_vocabulary
            or args.confirmed_remaining_free_tokens < 18 * MAX_ATTEMPT_RESERVATION
            or args.confirmed_remaining_free_requests < 18):
        parser.error("Reviewed sources, reviewed vocabulary and verified free quota are required before pilot execution")
    vocabulary = Vocabulary.reviewed(args.reviewed_vocabulary)
    encoder = LocalEncoder()
    retriever = CorrectiveRetriever(DenseRetriever(args.corpus, encoder), SparseRetriever(args.corpus),
                                    vocabulary=vocabulary, correction=False)
    for case in pilot:
        probe = retriever.search_with_trace(SearchRequest(case["competency"], domain=case["domain"],
                                             difficulty=case["difficulty"], exact_competency=True))
        if not probe.hits:
            parser.error("Every pilot case must have sufficient reviewed evidence before provider use")
    from groq import Groq

    provider = Telemetry(Groq(max_retries=0, timeout=30), live=True,
                         reserved_tokens=18 * MAX_ATTEMPT_RESERVATION, pace_seconds=35)
    runner, rows = PairRunner(provider, retriever), []
    try:
        for i, case in enumerate(pilot):
            for mode in ("AB" if i % 2 == 0 else "BA"):
                if provider.stopped:
                    break
                rows.append(runner.run(case, mode))
    finally:
        quality, citations, key = blind(pilot, rows, random.SystemRandom().getrandbits(128))
        write_new(args.out / "results.json", {"rows": rows, "summary": {
            mode: summary([row for row in rows if row["mode"] == mode]) for mode in "AB"},
            "assigned_pairs": len(pilot), "unattempted_outputs": 2 * len(pilot) - len(rows),
            "stopped": provider.stopped, "fixture_sha256": fixture_sha, "model": MODEL,
            "corpus_version": readiness["corpus_version"], "retriever": retriever.identity,
            "prompt_hashes": {"A": digest(QUESTION_GENERATION_PROMPT), "B": digest(POLICY)}})
        write_new(args.out / "quality_blind.json", quality)
        write_new(args.out / "citation_review.json", citations)
        write_new(args.out / "private_blinding_key.json", key)


if __name__ == "__main__":
    main()
