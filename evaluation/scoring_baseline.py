"""Measure the frozen Phase 4 scorer on synthetic development fixtures."""

import argparse
import csv
import json
import math
import os
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace

from dotenv import dotenv_values
from groq import Groq, GroqError

from backend.agents.prompts import RESPONSE_EVALUATION_PROMPT
from backend.agents.rubric_scoring import (
    ASSESSMENT_PROMPT, RUBRIC_PROMPT, RUBRIC_TIMEOUT_SECONDS, AnchorScorecard, QuestionRubric, RubricDraft,
    assess_turn, generate_rubric, header,
)
from backend.agents.scorecards import _unique_fields
from evaluation.metrics import average, checked_score, percentile, quadratic_kappa
from evaluation.run import MODEL, MeteredClient, hash_value, load_fixtures
from evaluation.source import ROOT, graph_namespace
from evaluation.pilot_rubric_scopes import PILOT_SCOPES


CHECKPOINT = "1f1da69"
PILOT = ("python-1-1", "python-1-2", "ml-6-1", "ml-6-2", "se-5-1", "se-5-2")
INTERVAL_SECONDS = 3.0
TIMEOUT_SECONDS = 30
ATTEMPTS = 2
FREE_TPM = 8_000
FREE_TPD = 200_000
COMPLETION_CAP = 2_048


class FreeTierTransport:
    def __init__(self, sdk, prior_calls):
        self.raw = sdk.chat.completions.with_raw_response
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.window = []
        self.used = sum(c.get("quota_tokens") or 0 for c in prior_calls)
        self.remaining_requests = None
        self.remaining_tokens = None
        self.quota_tokens = None
        self.provider_latency_ms = None
        self.quota_wait_ms = None

    @staticmethod
    def reservation(kwargs):
        # Message bytes plus framing allowance conservatively bound input tokens.
        schema = kwargs.get("response_format") or {}
        schema_bytes = len(json.dumps(schema).encode()) if schema.get("type") == "json_schema" else 0
        return COMPLETION_CAP + 128 + schema_bytes + sum(len(m["content"].encode()) for m in kwargs["messages"])

    def create(self, **kwargs):
        reserve = self.reservation(kwargs)
        self.quota_tokens = None
        waiting = monotonic()
        if reserve > FREE_TPM or self.used + reserve > FREE_TPD or self.remaining_requests == 0:
            raise FreeQuotaExhausted
        while True:
            now = monotonic()
            self.window = [(when, n) for when, n in self.window if now - when < 60.1]
            if self.remaining_tokens is not None and self.remaining_tokens < reserve:
                sleep(60.1)
                self.remaining_tokens = None
            elif sum(n for _, n in self.window) + reserve > FREE_TPM:
                sleep(max(0, self.window[0][0] + 60.1 - now))
            else:
                break
        started = monotonic()
        self.quota_wait_ms = (started - waiting) * 1000
        used = reserve
        try:
            self.before_request(reserve)
            response = self.raw.create(**kwargs, max_completion_tokens=COMPLETION_CAP)
            self.remaining_requests = self.header_number(response, "x-ratelimit-remaining-requests")
            self.remaining_tokens = self.header_number(response, "x-ratelimit-remaining-tokens")
            result = response.parse()
            used = getattr(result.usage, "total_tokens", None) or reserve
            return result
        finally:
            self.quota_tokens = used
            self.provider_latency_ms = (monotonic() - started) * 1000
            self.window.append((started, used))
            self.used += used

    def before_request(self, reserve):
        """Hook for experiment-specific daily quota and durable request reservations."""
        pass

    @staticmethod
    def header_number(response, name):
        value = response.headers.get(name, "")
        return int(value) if value.isdecimal() else None


class FreeQuotaExhausted(Exception):
    pass


def groq_key():
    # Read the selected value without exporting the dotenv file or expanding references.
    value = dotenv_values(ROOT / ".env", interpolate=False).get("GROQ_API_KEY")
    return (value or os.getenv("GROQ_API_KEY") or "").strip()


class ScoringMeter(MeteredClient):
    def __init__(self, sdk, budget):
        super().__init__(sdk)
        self.budget = budget
        self.next_request = 0
        self.halt_reason = None
        self.validator = checked_score

    def record_validation(self, accepted):
        self.calls[-1]["validation_accepted"] = accepted

    def create(self, **kwargs):
        if len(self.calls) >= self.budget or self.halt_reason:
            raise TimeoutError("Transport stopped by benchmark guard")
        waiting = monotonic()
        sleep(max(0, self.next_request - waiting))
        pacing_ms = (monotonic() - waiting) * 1000
        self.next_request = monotonic() + INTERVAL_SECONDS
        output_count = len(self.outputs)
        try:
            return super().create(**kwargs)
        except FreeQuotaExhausted:
            self.calls.pop()
            self.halt_reason = "free_quota_exhausted"
            raise TimeoutError("Free quota guard stopped the transport") from None
        except GroqError as exc:
            status = getattr(exc, "status_code", None)
            self.calls[-1]["http_status"] = status
            if status in {401, 403, 429}:
                self.halt_reason = "rate_limited" if status == 429 else "authorization_failed"
            raise
        finally:
            call = self.calls[-1] if self.halt_reason != "free_quota_exhausted" else {}
            for key in ("remaining_requests", "remaining_tokens", "quota_tokens"):
                call[key] = getattr(self.client, key, None)
            call["provider_latency_ms"] = getattr(self.client, "provider_latency_ms", None)
            call["pacing_ms"] = pacing_ms + (getattr(self.client, "quota_wait_ms", None) or 0)
            call["response_received"] = call["error"] is None
            raw = self.outputs[-1] if len(self.outputs) > output_count else None
            call["raw_scorecard"] = raw
            call["structured_valid"] = (
                self.validator(raw) is not None
                if call["response_received"] else None
            )


def parsed_output(schema, raw):
    try:
        return schema.model_validate(json.loads(raw, object_pairs_hook=_unique_fields))
    except (ValueError, TypeError):
        return None


def rubric_scorer(meter, rubrics, scopes=PILOT_SCOPES):
    def score(state):
        turn = state["turns"][state["active_turn_id"]]
        pair = turn["pair_id"]
        if pair not in rubrics:
            meter.validator = lambda raw: parsed_output(RubricDraft, raw)
            step = meter.step
            meter.step = f"{step}/rubric"
            try:
                rubric, _ = generate_rubric(meter, header(turn["question"], turn["competency"],
                                                           question_id=pair, role=turn["domain"]),
                                            scope=scopes.get((turn["question"], turn["competency"])),
                                            on_validation=meter.record_validation)
                rubrics[pair] = rubric.model_dump() if rubric else None
            finally:
                meter.step = step
        data = rubrics[pair]
        if data is None:
            return {"last_evaluation": {"status": "unscored", "reason": "rubric_unavailable"}}
        rubric = QuestionRubric.model_validate(data)
        meter.validator = lambda raw: parsed_output(AnchorScorecard, raw)
        return {"last_evaluation": assess_turn(meter, {
            **turn, "turn_id": rubric.question_id, "rubric": rubric.model_dump(),
        }, on_validation=meter.record_validation)}
    return score


def freeze_pilot_rubrics(meter):
    # This question-only manifest contains no benchmark answers or reference labels.
    question_pairs = {"mutability": ("python-1", "python"), "validation": ("ml-6", "ml"),
                      "timeouts": ("se-5", "se")}
    frozen = {}
    meter.validator = lambda raw: parsed_output(RubricDraft, raw)
    for (question, competency), scope in PILOT_SCOPES.items():
        if meter.halt_reason:
            break
        pair, domain = question_pairs[competency]
        meter.fixture_id, meter.step = f"{pair}-1", "prepare/rubric"
        rubric, _ = generate_rubric(meter, header(question, competency, question_id=pair, role=domain),
                                    scope=scope, on_validation=meter.record_validation)
        frozen[pair] = rubric.model_dump() if rubric else None
    return frozen


def score_case(meter, scorer, case, row):
    meter.fixture_id, meter.step = case["id"], f"score-{row['repeat']}"
    start = len(meter.calls)
    started = monotonic()
    error = None
    result = {}
    try:
        result = scorer({
            "job_description": f"Assess {case['domain']} competency in {case['competency']}.",
            "active_turn_id": case["id"],
            "turns": {case["id"]: {**case, "parent_turn_id": None}},
        })["last_evaluation"]
    except Exception as exc:
        error = type(exc).__name__
    attempts = meter.calls[start:]
    return {
        **row, "status": "scored" if "technical_correctness_rating" in result else "unscored",
        "score": result.get("technical_correctness_rating"), "feedback": result.get("feedback"),
        "requires_followup": result.get("requires_followup"), "reason": result.get("reason") or error,
        "evaluation_details": result.get("criterion_assessments"),
        "latency_ms": (monotonic() - started) * 1000, "attempt_count": len(attempts),
        "invalid_response_count": sum(call["structured_valid"] is False for call in attempts),
        "raw_scorecards": [call.get("raw_scorecard") for call in attempts],
    }


def measure(rows, calls):
    attempted = [r for r in rows if r["status"] != "not_run"]
    first = [r for r in rows if r["repeat"] == 1]
    scores = {(r["fixture_id"], r["repeat"]): r["score"] for r in rows if r.get("score") is not None}
    pairs = [(r["reference_score"], r["score"]) for r in first
             if r.get("score") is not None and r["label_status"] == "provisional"]
    repeat_deltas = [abs(scores[(r["fixture_id"], 1)] - r["score"]) for r in rows
                     if r["repeat"] == 2 and r.get("score") is not None and (r["fixture_id"], 1) in scores]
    variants = {}
    for row in first:
        variants.setdefault(row["pair_id"], {})[row["variant"]] = row.get("score")
    paraphrase_deltas = [abs(v["original"] - v["paraphrase"]) for v in variants.values()
                         if v.get("original") is not None and v.get("paraphrase") is not None]
    grading = [c for c in calls if not c.get("step", "").endswith("/rubric")]
    validated = [c["validation_accepted"] for c in grading if "validation_accepted" in c]
    invalid = [not c["structured_valid"] for c in grading if c["structured_valid"] is not None]
    errors = [abs(a - b) for a, b in pairs]
    result = {
        "planned_evaluations": len(rows), "attempted_evaluations": len(attempted),
        "unscored_evaluations": sum(r["status"] == "unscored" for r in attempted),
        "first_run_cases": len(first),
        "not_run_evaluations": len(rows) - len(attempted), "provisional_first_run_pairs": len(pairs),
        "mae": average(errors), "rmse": math.sqrt(average(e ** 2 for e in errors)) if errors else None,
        "mean_signed_error": average(b - a for a, b in pairs),
        "below_reference_count": sum(b < a for a, b in pairs),
        "above_reference_count": sum(b > a for a, b in pairs),
        "quadratic_weighted_kappa": quadratic_kappa(pairs),
        "exact_agreement": average(e == 0 for e in errors),
        "within_one_agreement": average(e <= 1 for e in errors),
        "repeat_planned_pairs": sum(r["repeat"] == 2 for r in rows),
        "repeat_valid_pairs": len(repeat_deltas), "repeat_mean_absolute_delta": average(repeat_deltas),
        "repeat_exact_agreement": average(d == 0 for d in repeat_deltas),
        "paraphrase_planned_pairs": len(variants), "paraphrase_valid_pairs": len(paraphrase_deltas),
        "paraphrase_mean_absolute_delta": average(paraphrase_deltas),
        "paraphrase_exact_agreement": average(d == 0 for d in paraphrase_deltas),
        "provider_requests": len(calls), "returned_scorecards": len(invalid),
        "rubric_requests": len(calls) - len(grading),
        "structured_output_validity": average(not item for item in invalid),
        "evidence_and_coverage_validity": average(validated),
        "evidence_and_coverage_responses": len(validated),
        "invalid_output_rate": average(invalid),
        "unscored_rate": average(r["status"] == "unscored" for r in attempted),
        "provider_error_rate": average(c["error"] is not None for c in calls),
        "unsupported_feedback_rate": None, "hallucination_rate": None,
    }
    for name in ("prompt_tokens", "completion_tokens", "total_tokens"):
        values = [c.get(name) for c in calls if c.get(name) is not None]
        result[name] = sum(values) if values else None
        result[f"{name}_reported_calls"] = len(values)
    for p in (50, 95):
        result[f"evaluation_p{p}_ms"] = percentile([r["latency_ms"] for r in attempted], p / 100)
        result[f"provider_p{p}_ms"] = percentile(
            [c["provider_latency_ms"] for c in calls if c.get("provider_latency_ms") is not None], p / 100
        )
        result[f"pacing_p{p}_ms"] = percentile(
            [c["pacing_ms"] for c in calls if c.get("pacing_ms") is not None], p / 100
        )
    return result


def save(report, directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (directory / "results.csv").open("w", newline="", encoding="utf-8") as file:
        fields = ("fixture_id", "domain", "classification", "pair_id", "variant", "label_status", "repeat",
                  "reference_score", "score", "signed_reference_delta", "status", "reason", "attempt_count", "invalid_response_count",
                  "latency_ms", "requires_followup")
        writer = csv.DictWriter(file, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(report["cases"])
    lines = ["# Phase 5A scoring baseline", "", f"Stage **{report['stage']}** · Status **{report['status']}**",
             "", "Development only. All reference scores are provisional synthetic labels.",
             "", "| Metric | Value |", "| --- | --- |"]
    for name, value in report["metrics"].items():
        lines.append(f"| {name} | {'Unavailable' if value is None else format(value, '.6g')} |")
    lines += ["", "Agreement uses valid first-run score pairs and the ordinal integer scale 1–10.",
              "Quadratic κ uses squared category distance, with no value when expected disagreement is zero.",
              "Output validity uses returned responses. Unscored rate uses initiated evaluations. Provider errors use requests.",
              "Latency includes evaluator retries and harness pacing. Repeats do not enter the reference agreement metrics.",
              "", "| Fixture | Repeat | Reference | Score | Outcome |", "| --- | ---: | ---: | ---: | --- |"]
    for row in report["cases"]:
        score = row.get("score")
        lines.append(f"| {row['fixture_id']} | {row['repeat']} | {row['reference_score']} | "
                     f"{score if score is not None else '—'} | {row['status']} |")
    lines += ["", "See results.json for source hashes, provider configuration and attempt telemetry.",
              "See the Phase 5A README for reproduction instructions and interpretation limits.", ""]
    (directory / "results.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("pilot", "development"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--pilot-report", type=Path)
    parser.add_argument("--evaluator", choices=("original", "rubric-v1", "rubric-v2"), default="original")
    parser.add_argument("--reviewed-labels", type=Path, help="Optional adjudicated development-label sidecar")
    parser.add_argument("--live", action="store_true", help="Send synthetic input once usage is authorized")
    parser.add_argument("--check-credential", action="store_true", help="Check local availability without networking")
    parser.add_argument("--confirm-free-tier", action="store_true",
                        help="Confirm you checked the key's organization is on the Free plan and has quota")
    args = parser.parse_args()
    if args.check_credential:
        if args.live:
            parser.error("--check-credential cannot be combined with --live")
        available = bool(groq_key())
        print("Groq credential is configured." if available else "Groq credential is unavailable.")
        return int(not available)
    if not args.stage or not args.output:
        parser.error("--stage and --output are required for a report")
    if args.live and not args.confirm_free_tier:
        parser.error("Check the key's organization in Groq Console before using --live --confirm-free-tier")
    paths = ("backend/agents/graph.py", "backend/agents/prompts.py", "backend/agents/scorecards.py",
             "evaluation/fixtures/development/cases.json")
    improved = args.evaluator != "original"
    if args.evaluator == "rubric-v1":
        parser.error("Rubric v1 is archived. Use rubric-v2 for a new pilot.")
    if improved and args.stage != "pilot":
        parser.error("Rubric v2 has scope definitions only for the six-case pilot")
    if improved:
        paths += ("backend/agents/rubric_scoring.py", "evaluation/pilot_rubric_scopes.py")
    if improved and args.reviewed_labels:
        parser.error("Rubric pilot uses only provisional references")
    cases = {} if improved else {c["id"]: c for c in load_fixtures("development", "cases")}
    fixture_path = "evaluation/fixtures/development/cases.json"
    hashes = {p: hash_value((ROOT / p).read_bytes()) for p in paths if not (improved and p == fixture_path)}
    reviewed = {}
    if args.reviewed_labels:
        sidecar = json.loads(args.reviewed_labels.read_text(encoding="utf-8"))
        reviewed = sidecar["human_reviewed_labels"]
        if (sidecar["split"] != "development"
                or sidecar["fixture_sha256"] != hashes["evaluation/fixtures/development/cases.json"]
                or not reviewed.keys() <= cases.keys()
                or any(row["label_status"] != "human_reviewed" or type(row["score"]) is not int
                       or not 1 <= row["score"] <= 10 for row in reviewed.values())):
            parser.error("Reviewed labels must match this version of the development fixture")
    config = dict(model=MODEL, timeout_seconds=TIMEOUT_SECONDS, sdk_retries=0,
                  maximum_attempts=ATTEMPTS, minimum_request_interval_seconds=INTERVAL_SECONDS,
                  free_tokens_per_minute=FREE_TPM, free_tokens_per_day=FREE_TPD,
                  max_completion_tokens=COMPLETION_CAP,
                  response_format="json_object", sampling="provider defaults")
    plan = [(i, 1) for i in (PILOT if args.stage == "pilot" else cases)]
    if args.stage == "development":
        plan.extend((i, 2) for i in PILOT)
    pairs = {i.rsplit("-", 1)[0] for i, _ in plan} if improved else {cases[i]["pair_id"] for i, _ in plan}
    request_cap = ATTEMPTS * (len(plan) + (len(pairs) if improved else 0))
    if improved:
        config.update(evaluator=args.evaluator, rubric_prompt_sha256=hash_value(RUBRIC_PROMPT.encode()),
                      rubric_timeout_seconds=RUBRIC_TIMEOUT_SECONDS, rubric_response_format="strict_json_schema",
                      assessment_contract="anchor-v2", assessment_response_format="strict_json_schema")
    pilot_rows, prior_calls = {}, []
    rubrics = {}
    ready = args.stage == "pilot"
    if args.stage == "development" and args.pilot_report:
        pilot = json.loads(args.pilot_report.read_text(encoding="utf-8"))
        ready = (pilot["stage"] == "pilot" and pilot["source_sha256"] == hashes and pilot["config"] == config
                 and pilot["status"] == "completed" and len(pilot["cases"]) == len(PILOT)
                 and {(r["fixture_id"], r["repeat"]) for r in pilot["cases"]} == {(i, 1) for i in PILOT}
                 and all(r["status"] == "scored" for r in pilot["cases"])
                 and 6 <= len(pilot["provider_calls"]) <= (18 if improved else 12))
        if ready:
            pilot_rows = {(r["fixture_id"], r["repeat"]): r for r in pilot["cases"]}
            prior_calls = pilot["provider_calls"]
            rubrics = pilot.get("rubrics", {})
    key = groq_key() if ready and args.live else ""
    status = ("pilot_required" if not ready else "live_not_authorized" if not args.live
              else "credential_unavailable" if not key else "ready")
    additional_cap = ATTEMPTS * (len(plan) - len(pilot_rows)
                                 + (len(pairs - rubrics.keys()) if improved else 0))
    if status == "ready" and prior_calls and (prior_calls[-1].get("remaining_requests") or 0) < additional_cap:
        status = "insufficient_verified_daily_request_quota"
    rows = []
    meter = None
    scorer = None
    if status == "ready":
        try:
            sdk = Groq(api_key=key, base_url="https://api.groq.com",
                       timeout=TIMEOUT_SECONDS, max_retries=0)
        except GroqError:
            status = "client_initialization_failed"
        else:
            meter = ScoringMeter(FreeTierTransport(sdk, prior_calls), additional_cap)
            scorer = rubric_scorer(meter, rubrics) if improved else graph_namespace(meter)["evaluate_response"]
    rubric_gate_failed = False
    try:
        if improved:
            if meter:
                rubrics.update(freeze_pilot_rubrics(meter))
                rubric_gate_failed = rubrics.keys() != pairs or not all(rubrics.values())
            cases = {c["id"]: c for c in load_fixtures("development", "cases") if c["id"] in PILOT}
            hashes[fixture_path] = hash_value((ROOT / fixture_path).read_bytes())
            for fixture_id, case in cases.items():
                frozen = rubrics.get(case["pair_id"])
                if frozen and (frozen["question"], frozen["competency"]) != (case["question"], case["competency"]):
                    raise ValueError("Pilot manifest does not match the development fixture")
        for fixture_id, repeat in plan:
            case = cases[fixture_id]
            if (fixture_id, repeat) in pilot_rows:
                rows.append(pilot_rows[fixture_id, repeat])
                continue
            row = {k: case[k] for k in ("domain", "classification", "pair_id", "variant", "reference_score", "label_status")}
            row.update(fixture_id=fixture_id, repeat=repeat, status="not_run", score=None)
            if meter and not meter.halt_reason and not rubric_gate_failed:
                scored = score_case(meter, scorer, case, row)
                if scored["score"] is not None:
                    scored["signed_reference_delta"] = scored["score"] - scored["reference_score"]
                rows.append(scored)
            else:
                reason = (meter.halt_reason or "rubric_gate_failed") if meter else status
                rows.append({**row, "reason": reason})
    finally:
        if meter:
            sdk.close()
    calls = prior_calls + (meter.calls if meter else [])
    if meter:
        status = meter.halt_reason or ("completed" if all(r["status"] == "scored" for r in rows) else "completed_with_unscored")
    human_pairs = [(reviewed[r["fixture_id"]]["score"], r["score"]) for r in rows
                   if r["repeat"] == 1 and r.get("score") is not None and r["fixture_id"] in reviewed]
    metrics = measure(rows, calls)
    metrics.update(human_reviewed_score_pairs=len(human_pairs),
                   human_reviewed_mae=average(abs(a - b) for a, b in human_pairs),
                   human_reviewed_quadratic_kappa=quadratic_kappa(human_pairs))
    report = dict(stage=args.stage, split="development", status=status, checkpoint=CHECKPOINT,
                  recorded_at=datetime.now(timezone.utc).isoformat(), source_sha256=hashes,
                  prompt_sha256=hash_value((ASSESSMENT_PROMPT if improved else RESPONSE_EVALUATION_PROMPT).encode()),
                  config=config, evaluator=args.evaluator, rubrics=rubrics,
                  versions={p: version(p) for p in ("groq", "pydantic")},
                  request_cap=request_cap, reused_pilot_requests=len(prior_calls),
                  group_metrics={domain: measure([r for r in rows if r["domain"] == domain], [])
                                 for domain in sorted({r["domain"] for r in rows})},
                  cases=rows, provider_calls=calls, metrics=metrics)
    save(report, args.output)
    return int(args.live and status != "completed")


if __name__ == "__main__":
    raise SystemExit(main())
