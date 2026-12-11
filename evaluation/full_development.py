"""Resumable Phase 5C run using only the development benchmark and the Free tier."""

import argparse
import csv
import json
import os
from collections import Counter
from pathlib import Path
from time import sleep

from groq import Groq

from backend.agents.rubric_scoring import (ASSESSMENT_PROMPT, RUBRIC_PROMPT, AnchorScorecard, QuestionRubric,
                                          RubricDraft, aggregate, compile_rubric, generate_rubric, header)
from backend.agents.scorecards import _unique_fields
from evaluation.development_rubric_scopes import DEVELOPMENT_SCOPES
from evaluation.run import MODEL, hash_value, load_fixtures
from evaluation.scoring_baseline import (ATTEMPTS, COMPLETION_CAP, FREE_TPD, PILOT, TIMEOUT_SECONDS,
                                         FreeQuotaExhausted, FreeTierTransport, ScoringMeter, groq_key, measure,
                                         parsed_output, rubric_scorer, score_case)
from evaluation.source import ROOT


MAX_REQUESTS = 102
FIXTURE = "evaluation/fixtures/development/cases.json"
PILOT_FILE = ROOT / "evaluation/reports/phase5/rubric_evaluation/run-03/pilot/results.json"
ORIGINAL_FILE = ROOT / "evaluation/reports/phase5/live_baseline/run-01/development/results.json"
OUT = ROOT / "evaluation/reports/phase5/rubric_evaluation/run-03/development"


def atomic_json(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temp.replace(path)


def configuration(pilot):
    hashes = {name: hash_value((ROOT / name).read_bytes()) for name in pilot["source_sha256"]}
    if hashes != pilot["source_sha256"] or pilot["status"] != "completed":
        raise ValueError("Run-03 scorer, prompts, pilot scopes, or development fixture differ from the archive")
    rubric_hash = hash_value(RUBRIC_PROMPT.encode())
    assessor_hash = hash_value(ASSESSMENT_PROMPT.encode())
    if pilot["prompt_sha256"] != assessor_hash or pilot["config"]["rubric_prompt_sha256"] != rubric_hash:
        raise ValueError("Run-03 prompt hashes do not match")
    hashes["evaluation/development_rubric_scopes.py"] = hash_value(
        (ROOT / "evaluation/development_rubric_scopes.py").read_bytes()
    )
    return {"source_sha256": hashes, "pilot_archive_sha256": hash_value(PILOT_FILE.read_bytes()),
            "model": MODEL, "evaluator": "rubric-v2/anchor-v2", "rubric_version": "2",
            "rubric_prompt_sha256": rubric_hash, "assessment_prompt_sha256": assessor_hash,
            "model_and_transport": pilot["config"], "additional_request_cap": MAX_REQUESTS,
            "acceptance": {"required_distinct_rubrics": 18, "planned_first_runs": 36, "planned_repeats": 6,
                           "scoring_fallbacks_allowed": 0, "invalid_accepted_quotes_allowed": 0,
                           "decision_basis": "paired provisional agreement plus separate technical review"}}


class Journal:
    def __init__(self, path, pilot):
        self.path = path
        config = configuration(pilot)
        if path.exists():
            self.data = json.loads(path.read_text(encoding="utf-8"))
            if self.data["configuration"] != config:
                raise ValueError("Frozen Phase 5C configuration has changed")
        else:
            self.data = {"configuration": config, "rubrics": pilot["rubrics"], "rows": {}, "calls": [],
                         "reused": pilot["cases"], "status": "awaiting_daily_quota"}
            self.save()

    def save(self):
        atomic_json(self.path, self.data)


class BatchTransport(FreeTierTransport):
    def __init__(self, sdk, journal, token_budget, request_budget, tokenizer=None):
        super().__init__(sdk, [])
        self.journal = journal
        self.token_budget = token_budget
        self.remaining_requests = request_budget
        self.batch_requests = request_budget
        self.processed = 0
        self.pending = None
        self.tokenizer = tokenizer
        self.daily_used = 0
        self.daily_reservation = None

    def reservation(self, kwargs):
        byte_bound = super().reservation(kwargs)
        if self.tokenizer is None:
            return byte_bound
        wire = json.dumps({"messages": kwargs["messages"], "response_format": kwargs.get("response_format")})
        # Count the serialized request plus conservative room for provider chat framing.
        return min(byte_bound, COMPLETION_CAP + 512 + len(self.tokenizer.encode_ordinary(wire)))

    def create(self, **kwargs):
        self.daily_reservation = super().reservation(kwargs)
        result = None
        try:
            result = super().create(**kwargs)
            return result
        finally:
            if self.pending is not None:
                tokens = getattr(getattr(result, "usage", None), "total_tokens", None)
                self.quota_tokens = tokens if tokens is not None else self.daily_reservation
                self.daily_used += self.quota_tokens

    def before_request(self, reserve):
        calls = self.journal.data["calls"]
        daily_reserve = self.daily_reservation or reserve
        if (self.daily_used + daily_reserve > self.token_budget or self.processed >= self.batch_requests
                or len(calls) >= MAX_REQUESTS
                or (self.remaining_requests is None and self.processed > 0)
                or (self.remaining_requests is not None and self.remaining_requests <= 1)):
            raise FreeQuotaExhausted
        calls.append({**self.key, "error": "interrupted_request_outcome_unknown", "quota_tokens": daily_reserve,
                      "structured_valid": None, "pending": True})
        self.pending = len(calls) - 1
        self.processed += 1
        self.journal.save()


class BatchMeter(ScoringMeter):
    def __init__(self, transport):
        super().__init__(transport, MAX_REQUESTS)
        self.last_index = None

    def create(self, **kwargs):
        transport = self.client
        transport.key = {"fixture_id": self.fixture_id, "step": self.step}
        already = matching_calls(transport.journal, self.fixture_id, self.step)
        if len(already) >= ATTEMPTS:
            raise TimeoutError("No provider attempts remain for this operation")
        transport.pending = None
        try:
            return super().create(**kwargs)
        finally:
            if transport.pending is not None:
                self.last_index = transport.pending
                transport.journal.data["calls"][self.last_index] = {**self.calls[-1], "pending": False}
                transport.journal.save()

    def record_validation(self, accepted):
        super().record_validation(accepted)
        self.client.journal.data["calls"][self.last_index]["validation_accepted"] = accepted
        self.client.journal.save()


def matching_calls(journal, fixture_id, step):
    return [c for c in journal.data["calls"] if c["fixture_id"] == fixture_id and c["step"] == step]


def restore_rubric(calls, metadata, scope):
    for call in reversed(calls):
        draft = parsed_output(RubricDraft, call.get("raw_scorecard"))
        if draft is not None:
            try:
                return compile_rubric(draft, metadata, scope)
            except ValueError:
                pass
    return None


def freeze(journal, meter):
    frozen = journal.data["rubrics"]
    meter.validator = lambda raw: parsed_output(RubricDraft, raw)
    for pair, (competency, question, scope) in DEVELOPMENT_SCOPES.items():
        if pair in frozen:
            continue
        fixture_id, step = f"{pair}-1", "prepare/rubric"
        previous = matching_calls(journal, fixture_id, step)
        metadata = header(question, competency, question_id=pair, role=pair.split("-")[0])
        rubric = restore_rubric(previous, metadata, scope)
        if rubric is None and len(previous) < ATTEMPTS and not meter.halt_reason:
            meter.fixture_id, meter.step = fixture_id, step
            rubric, _ = generate_rubric(meter, metadata, scope=scope, on_validation=meter.record_validation)
        if rubric:
            frozen[pair] = rubric.model_dump()
        elif len(matching_calls(journal, fixture_id, step)) >= ATTEMPTS:
            frozen[pair] = None
        journal.save()
        if rubric or pair in frozen:
            print(f"Rubrics checkpointed: {len(frozen)}/18", flush=True)
        if meter.halt_reason:
            return False
    return len(frozen) == len(DEVELOPMENT_SCOPES)


def prior_assessment(calls, frozen, case):
    rubric = QuestionRubric.model_validate(frozen)
    for call in reversed(calls):
        try:
            payload = AnchorScorecard.model_validate(json.loads(call.get("raw_scorecard"), object_pairs_hook=_unique_fields))
            score = aggregate(rubric, payload.materialize(), case["answer"])
        except (ValueError, TypeError):
            continue
        return score
    return None


def plan():
    return [(f"{pair}-{variant}", 1) for pair in DEVELOPMENT_SCOPES for variant in (1, 2)] + [
        (fixture_id, 2) for fixture_id in PILOT
    ]


def assess(journal, meter):
    frozen = journal.data["rubrics"]
    cases = {c["id"]: c for c in load_fixtures("development", "cases")}
    if {case_id for case_id, repeat in plan() if repeat == 1} != cases.keys():
        raise ValueError("Frozen question catalog does not cover the development fixtures")
    for case in cases.values():
        competency, question, _ = DEVELOPMENT_SCOPES[case["pair_id"]]
        if (question, competency) != (case["question"], case["competency"]):
            raise ValueError("Frozen question scope is not the exact fixture question and competency")
    scorer = rubric_scorer(meter, frozen)
    for fixture_id, repeat in plan():
        key = f"{fixture_id}/{repeat}"
        if key in journal.data["rows"] or (repeat == 1 and fixture_id in PILOT):
            continue
        case = cases[fixture_id]
        row = {k: case[k] for k in ("domain", "classification", "pair_id", "variant", "reference_score", "label_status")}
        row.update(fixture_id=fixture_id, repeat=repeat, status="unscored", score=None)
        rubric = frozen[case["pair_id"]]
        previous = matching_calls(journal, fixture_id, f"score-{repeat}")
        if not rubric:
            row["reason"] = "rubric_unavailable"
        elif (recovered := prior_assessment(previous, rubric, case)) is not None:
            elapsed = [c["latency_ms"] for c in previous if c.get("latency_ms") is not None]
            row.update(status="scored", score=recovered["technical_correctness_rating"],
                       evaluation_details=recovered["criterion_assessments"], feedback=recovered["feedback"],
                       latency_ms=sum(elapsed) if len(elapsed) == len(previous) else None, recovered=True)
        elif len(previous) >= ATTEMPTS:
            row["reason"] = "assessment_attempts_exhausted"
        else:
            row = score_case(meter, scorer, case, row)
            if meter.halt_reason and len(matching_calls(journal, fixture_id, f"score-{repeat}")) < ATTEMPTS:
                return
        calls = matching_calls(journal, fixture_id, f"score-{repeat}")
        row["attempt_count"] = len(calls)
        row["invalid_response_count"] = sum(c.get("validation_accepted") is False for c in calls)
        if previous and not row.get("recovered"):
            prior_time = [c["latency_ms"] for c in previous if c.get("latency_ms") is not None]
            row["latency_ms"] = sum(prior_time) + row["latency_ms"] if (
                row.get("latency_ms") is not None and len(prior_time) == len(previous)
            ) else None
        journal.data["rows"][key] = row
        journal.save()
        print(f"Assessments checkpointed: {len(journal.data['rows']) + len(PILOT)}/42", flush=True)
        if meter.halt_reason:
            return


def summarize_rows(rows, calls):
    # A crash may leave a durable score but no complete latency observation.
    with_latency = [{**r, "latency_ms": r.get("latency_ms") or 0} for r in rows]
    result = measure(with_latency, calls)
    from evaluation.metrics import percentile
    for p in (50, 95):
        result[f"evaluation_p{p}_ms"] = percentile(
            [r["latency_ms"] for r in rows if r.get("latency_ms") is not None], p / 100)
    return result


def audit_rejected_answers(journal, calls):
    if len(journal.data["rubrics"]) != len(DEVELOPMENT_SCOPES):
        return []
    cases = {c["id"]: c for c in load_fixtures("development", "cases")}
    rejected = []
    for call in calls:
        if call["step"].endswith("/rubric") or call.get("validation_accepted") is not False:
            continue
        case = cases[call["fixture_id"]]
        rubric = journal.data["rubrics"][case["pair_id"]]
        issue = "invalid_schema"
        projected = parsed_output(AnchorScorecard, call.get("raw_scorecard"))
        if projected is not None and rubric:
            try:
                aggregate(QuestionRubric.model_validate(rubric), projected.materialize(), case["answer"])
            except ValueError as exc:
                issue = ("quotation_provenance" if "quotation" in str(exc) or "current answer evidence" in str(exc)
                         else "criterion_coverage")
            else:
                issue = "unclassified_local_rejection"
        rejected.append({"fixture_id": case["id"], "step": call["step"], "failure": issue})
    return rejected


def report(out, journal, pilot):
    old = json.loads(ORIGINAL_FILE.read_text(encoding="utf-8"))
    first = {r["fixture_id"]: r for r in old["cases"] if r["repeat"] == 1}
    collected = {(r["fixture_id"], r["repeat"]): r for r in
                 [*journal.data["reused"], *journal.data["rows"].values()]}
    rows = []
    for fixture_id, repeat in plan():
        r = collected.get((fixture_id, repeat), {"fixture_id": fixture_id, "repeat": repeat,
                                                 "status": "not_run", "score": None})
        reference = r.get("reference_score")
        rows.append({**r, "reference_score": reference, "label_status": "provisional",
                     "pair_id": fixture_id.rsplit("-", 1)[0], "domain": fixture_id.split("-")[0],
                     "variant": "original" if fixture_id.endswith("-1") else "paraphrase",
                     "reused_run_03": repeat == 1 and fixture_id in PILOT,
                     "original_score": first.get(fixture_id, {}).get("score") if repeat == 1 else None,
                     "signed_reference_delta": r["score"] - reference if r["score"] is not None else None})
    calls = journal.data["calls"]
    inherited = pilot["provider_calls"]
    matched = [r for r in rows if r["repeat"] == 1 and r["score"] is not None and r["original_score"] is not None]
    comparative = {}
    old_repeats = {(r["fixture_id"], r["repeat"]): r for r in old["cases"]}
    shared_repeat_ids = {r["fixture_id"] for r in rows if r["repeat"] > 1 and r["score"] is not None
                         and old_repeats.get((r["fixture_id"], r["repeat"]), {}).get("score") is not None
                         and any(x["fixture_id"] == r["fixture_id"] for x in matched)}
    for domain in ("all", "python", "ml", "se"):
        sample = [r for r in matched if domain == "all" or r["domain"] == domain]
        repeat_rows = [r for r in rows if r["repeat"] > 1 and r["fixture_id"] in shared_repeat_ids
                       and (domain == "all" or r["domain"] == domain)]
        comparative[domain] = {
            "case_ids": [r["fixture_id"] for r in sample],
            "original": summarize_rows([first[r["fixture_id"]] for r in sample]
                                       + [old_repeats[r["fixture_id"], r["repeat"]] for r in repeat_rows], []),
            "rubric": summarize_rows(sample + repeat_rows, []),
        }
    all_calls = inherited + calls
    evidence_audit = audit_rejected_answers(journal, all_calls)
    groups = {"rubric": [c for c in all_calls if c["step"].endswith("/rubric")],
              "assessment": [c for c in all_calls if not c["step"].endswith("/rubric")]}
    from evaluation.metrics import percentile
    stage_metrics = {}
    for name, stage in groups.items():
        first_attempts = {}
        for call in stage:
            first_attempts.setdefault((call["fixture_id"], call["step"]), call)
        durations = [c["provider_latency_ms"] for c in stage if c.get("provider_latency_ms") is not None]
        accepted = sum(c.get("validation_accepted") is True for c in stage)
        stage_metrics[name] = {
            "requests": len(stage), "distinct_operations": len(first_attempts),
            "operations_retried": sum(n > 1 for n in Counter((c["fixture_id"], c["step"]) for c in stage).values()),
            "first_attempt_valid": sum(c.get("validation_accepted") is True for c in first_attempts.values()),
            "returned_responses": sum(c.get("response_received") is True for c in stage),
            "schema_valid_responses": sum(c.get("structured_valid") is True for c in stage),
            "locally_accepted_responses": accepted,
            "schema_valid_but_locally_rejected": sum(c.get("structured_valid") is True and
                                                   c.get("validation_accepted") is False for c in stage),
            "provider_p50_ms": percentile(durations, 0.5), "provider_p95_ms": percentile(durations, 0.95),
            "pacing_ms": sum(c.get("pacing_ms") or 0 for c in stage),
        }
    result = {"status": journal.data["status"], "configuration": journal.data["configuration"],
              "cases": rows, "provider_calls": calls, "reused_provider_calls": inherited,
              "metrics": summarize_rows(rows, all_calls), "paired_by_domain": comparative, "stage_metrics": stage_metrics,
              "assessment_rejections": evidence_audit,
              "usage": {"additional_requests": len(calls), "additional_reported_tokens":
                        sum(c.get("total_tokens") or 0 for c in calls),
                        "additional_calls_missing_token_usage": sum(c.get("total_tokens") is None for c in calls),
                        "additional_quota_tokens_accounted": sum(c.get("quota_tokens") or 0 for c in calls),
                        "additional_intentional_pacing_ms": sum(c.get("pacing_ms") or 0 for c in calls)},
              "failure_categories": Counter(r.get("reason") or r["status"] for r in rows if r["score"] is None),
              "valid_rubrics": sum(bool(r) for r in journal.data["rubrics"].values()), "fallback_count": 0}
    atomic_json(out / "results.json", result)
    fields = ("fixture_id", "domain", "repeat", "status", "reference_score", "original_score", "score",
              "signed_reference_delta", "reason", "attempt_count", "invalid_response_count", "reused_run_03")
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    markdown_report(out, result)
    return result


def markdown_report(out, result):
    usage, metrics = result["usage"], result["metrics"]
    display = lambda value: "Unavailable" if value is None else f"{value:.5g}"
    lines = ["# Phase 5C development benchmark", "", f"Status **{result['status']}**.",
             "", f"Reused Run-03 first runs **6**. Additional requests **{usage['additional_requests']}**. "
             f"Additional reported tokens **{usage['additional_reported_tokens']}**.",
             "", f"Accepted question rubrics **{result['valid_rubrics']}/18**. "
             f"Unscored rows **{metrics['unscored_evaluations']}**. Not-run rows **{metrics['not_run_evaluations']}**.",
             "", "Agreement uses provisional synthetic labels on identical scored case subsets. "
             "Pending rows are excluded from agreement and remain visible below.", "",
             "| Subset | Cases | Evaluator | MAE | RMSE | Quadratic κ | Exact | Within one | Signed error |",
             "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for domain, group in result["paired_by_domain"].items():
        for method in ("original", "rubric"):
            m = group[method]
            values = " | ".join(display(m[k]) for k in ("mae", "rmse", "quadratic_weighted_kappa",
                                                       "exact_agreement", "within_one_agreement", "mean_signed_error"))
            lines.append(f"| {domain} | {len(group['case_ids'])} | {method} | {values} |")
    lines += ["", "| Fixture | Repeat | Original | Rubric | Status | Source |",
              "| --- | ---: | ---: | ---: | --- | --- |"]
    for row in result["cases"]:
        lines.append(f"| {row['fixture_id']} | {row['repeat']} | {display(row['original_score'])} | "
                     f"{display(row['score'])} | {row['status']} | {'Run-03 pilot' if row['reused_run_03'] else 'Phase 5C'} |")
    lines += ["", "See the JSON for retry and evidence telemetry, failure categories, tokens, and timing. "
              "See the runbook for the Free-tier resume command.", ""]
    lines += ["## Per-case criterion audit", "",
              "These are the model's criterion judgments. Technical interpretation and reference quality require review.", ""]
    for row in result["cases"]:
        details = row.get("evaluation_details") or []
        if details:
            lines.append(f"- **{row['fixture_id']} / {row['repeat']}** "
                         + " · ".join(f"{c['concept']} ({c['status']}, {c['score']}/4)" for c in details))
    lines.append("")
    (out / "results.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--confirm-free-tier", action="store_true")
    parser.add_argument("--remaining-tokens", type=int, help="Fresh confirmed daily balance for this invocation")
    parser.add_argument("--remaining-requests", type=int,
                        help="Optional daily balance. If absent, the first rubric request must return the quota header.")
    parser.add_argument("--batch-requests", type=int, default=102)
    parser.add_argument("--tokenizer-pacing", action="store_true",
                        help="Use cached GPT-OSS tokenizer for minute pacing; keep conservative daily reservations")
    args = parser.parse_args()
    if args.live and (not args.confirm_free_tier or not args.remaining_tokens or
                      not 0 < args.remaining_tokens <= FREE_TPD or
                      (args.remaining_requests is not None and not 1 < args.remaining_requests <= 1000)):
        parser.error("Live use requires confirmed Free-tier status and a fresh daily token balance")
    if not 1 <= args.batch_requests <= MAX_REQUESTS:
        parser.error("--batch-requests must be in 1..102")
    OUT.mkdir(parents=True, exist_ok=True)
    pilot = json.loads(PILOT_FILE.read_text(encoding="utf-8"))
    lock = OUT / "benchmark.lock"
    with lock.open("x", encoding="utf-8") as handle:
        handle.write(f"{os.getpid()}\n")
    try:
        journal = Journal(OUT / "checkpoint.json", pilot)
        if args.live:
            key = groq_key()
            if not key:
                parser.error("Groq credential unavailable")
            with Groq(api_key=key, base_url="https://api.groq.com", timeout=TIMEOUT_SECONDS, max_retries=0) as sdk:
                tokenizer = None
                if args.tokenizer_pacing:
                    import tiktoken
                    tokenizer = tiktoken.get_encoding("o200k_harmony")
                if journal.data["calls"]:
                    print("Waiting for the previous one-minute request window to clear.", flush=True)
                    sleep(60.1)
                transport = BatchTransport(sdk, journal, max(0, args.remaining_tokens - 1000),
                                           args.batch_requests, tokenizer=tokenizer)
                transport.remaining_requests = args.remaining_requests
                meter = BatchMeter(transport)
                journal.data.setdefault("batch_history", []).append({
                    "first_request_index": len(journal.data["calls"]),
                    "confirmed_daily_tokens_at_batch_start": args.remaining_tokens,
                    "minute_reservation": "o200k_harmony_plus_framing" if tokenizer else "byte_bound",
                })
                journal.data["status"] = "in_progress"
                journal.save()
                if freeze(journal, meter):
                    assess(journal, meter)
                complete = len(journal.data["rows"]) == len(plan()) - len(PILOT)
                journal.data["status"] = meter.halt_reason or ("completed" if complete else "incomplete")
                if complete and any(r["score"] is None for r in journal.data["rows"].values()):
                    journal.data["status"] = "completed_with_unscored"
                journal.save()
        report(OUT, journal, pilot)
        print(journal.data["status"])
    finally:
        lock.unlink()


if __name__ == "__main__":
    main()
