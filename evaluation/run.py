"""Record mocked regression results and optionally run synthetic Groq evaluation."""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import platform
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from evaluation.metrics import average, checked_score, summarize
from evaluation.source import ROOT, graph_namespace

MODEL = "openai/gpt-oss-20b"
REVIEW_FIELDS = ("relevant", "appropriate_follow_up", "retains_context",
                 "unsupported_premise", "hallucination")


def load_fixtures(split, kind):
    return json.loads((ROOT / "evaluation" / "fixtures" / split / f"{kind}.json").read_text(
        encoding="utf-8"
    ))


def hash_value(value):
    return hashlib.sha256(value).hexdigest()


def timed_ms(start):
    return (perf_counter() - start) * 1000


class MeteredClient:
    def __init__(self, client):
        self.client = client
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.calls = []
        self.outputs = []
        self.fixture_id = None
        self.step = None

    def create(self, **kwargs):
        started = perf_counter()
        call = dict(fixture_id=self.fixture_id, step=self.step, model=kwargs["model"],
                    provider_model=None, system_fingerprint=None, error=None,
                    prompt_tokens=None, completion_tokens=None, total_tokens=None)
        try:
            response = self.client.chat.completions.create(**kwargs)
            call["provider_model"] = getattr(response, "model", None)
            call["system_fingerprint"] = getattr(response, "system_fingerprint", None)
            for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
                call[field] = getattr(getattr(response, "usage", None), field, None)
            if (kwargs.get("response_format") or {}).get("type") in {"json_object", "json_schema"}:
                self.outputs.append(response.choices[0].message.content if response.choices else None)
            return response
        except Exception as exc:
            call["error"] = type(exc).__name__
            raise
        finally:
            call["latency_ms"] = timed_ms(started)
            self.calls.append(call)


def live_scores(client, nodes, fixtures, repeats):
    for case in fixtures:
        for repeat in range(1, repeats + 1):
            client.fixture_id, client.step = case["id"], f"score-{repeat}"
            client.outputs.clear()
            started = perf_counter()
            error = None
            production_rating = None
            try:
                output = nodes["evaluate_response"]({
                    "job_description": f"Assess {case['domain']} competency in {case['competency']}.",
                    "active_turn_id": case["id"],
                    "turns": {case["id"]: {**case, "parent_turn_id": None}},
                })
                production_rating = output["last_evaluation"].get("technical_correctness_rating") \
                    if isinstance(output["last_evaluation"], dict) else None
            except Exception as exc:
                error = type(exc).__name__
            latency = timed_ms(started)
            raw = client.outputs[-1] if client.outputs else None
            prediction = checked_score(raw)
            yield dict(
                fixture_id=case["id"], domain=case["domain"], competency=case["competency"],
                variant=case["variant"], pair_id=case["pair_id"], repeat=repeat,
                reference_score=case["reference_score"], label_status=case["label_status"],
                score=prediction, production_rating=production_rating, raw_scorecard=raw,
                structured_valid=prediction is not None if client.outputs else None,
                error=error, latency_ms=latency,
            )


def replay(client, graph, fixture):
    """Replay fixed question/answer pairs while measuring generated next questions."""
    turns = []
    state = dict(
        session_id=fixture["id"], resume_text="", job_description=fixture["job_description"],
        candidate_profile={}, job_profile={}, match_analysis="",
        competencies=fixture["competencies"], competency_index=0, follow_up_count=0, turns={},
    )
    completed = False
    parent_turn_id = None
    for index, scripted in enumerate(fixture["turns"], 1):
        client.fixture_id, client.step = fixture["id"], f"turn-{index}"
        client.outputs.clear()
        started = perf_counter()
        route, question, error = None, None, None
        try:
            if scripted.get("control") == "timeout":
                route = "TERMINATE"
            else:
                turn_id = f"{fixture['id']}-{index}"
                turn = {
                    "turn_id": turn_id, "competency": state["competencies"][state["competency_index"]],
                    "parent_turn_id": parent_turn_id, "question": scripted["question"],
                    "answer": scripted["answer"], "position": index,
                }
                state["turns"][turn_id] = turn
                assessed = graph.invoke({**state, "active_turn_id": turn_id, "phase": "ASSESS"})
                turn["evaluation"] = assessed["last_evaluation"]
                state = graph.invoke({**assessed, "turns": state["turns"], "phase": "NEXT"})
                route = state["route_token"]
                if route != "TERMINATE":
                    question = state["current_question"]
                parent_turn_id = turn_id if route == "FOLLOW_UP" else None
        except Exception as exc:
            error = type(exc).__name__
        latency = timed_ms(started)
        raw = client.outputs[-1] if client.outputs else None
        fingerprint = hash_value(json.dumps([fixture["id"], index, question, raw]).encode())
        turns.append(dict(
            fixture_id=fixture["id"], turn=index, expected_route=scripted["expected_route"],
            expected_competency=scripted["expected_competency"], context_cue=scripted["context_cue"],
            route=route, generated_question=question, raw_scorecard=raw, review_id=fingerprint,
            structured_valid=checked_score(raw) is not None if client.outputs else None,
            latency_ms=latency, error=error,
        ))
        if error or route == "TERMINATE":
            completed = route == "TERMINATE" and index == len(fixture["turns"])
            break
    return turns, dict(
        fixture_id=fixture["id"], completed=completed,
        competencies=sorted({turn["expected_competency"] for turn in fixture["turns"]
                             if turn["expected_competency"]}),
        turn_alignment=all(key == turn["turn_id"] and "evaluation" in turn
                           for key, turn in state["turns"].items()),
        competency_coverage=None,
    )


def apply_reviews(report, annotations):
    turns_by_fixture = {}
    for turn in report["scenario_turns"]:
        review = annotations.get(turn["review_id"], {})
        for field in REVIEW_FIELDS:
            value = review.get(field)
            if value is not None and type(value) is not bool:
                raise ValueError(f"{field} must be a boolean")
            turn[field] = value
        covered = review.get("covered_competencies")
        if covered is not None and (not isinstance(covered, list)
                                    or not all(isinstance(item, str) for item in covered)):
            raise ValueError("covered_competencies must be a list of strings")
        if turn["generated_question"]:
            turns_by_fixture.setdefault(turn["fixture_id"], []).append(covered)
    for session in report["scenario_runs"]:
        reviews = turns_by_fixture.get(session["fixture_id"], [])
        required = set(session["competencies"])
        session["competency_coverage"] = (
            len(set().union(*reviews) & required) / len(required)
            if reviews and required and all(review is not None for review in reviews) else None
        )
    report["metrics"] = summarize(report["score_runs"], report["scenario_turns"],
                                  report["scenario_runs"], report["provider_calls"])


def regression_results(path):
    if path is None:
        return []
    results = []
    for test in ET.parse(path).iter("testcase"):
        outcome, detail = "passed", ""
        for tag in ("failure", "error", "skipped"):
            element = test.find(tag)
            if element is None:
                continue
            outcome = "known_failure" if element.get("type") == "pytest.xfail" else tag
            detail = element.get("message", "")
            break
        results.append(dict(test=test.get("name"), outcome=outcome,
                            detail=detail, seconds=float(test.get("time", 0))))
    return results


def write_reports(output, report):
    output.mkdir(parents=True, exist_ok=True)
    (output / "baseline.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (output / "baseline.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["section", "name", "value", "status", "detail"])
        for name, value in report["metrics"].items():
            status = "unavailable" if value is None else "measured"
            writer.writerow(["live", name, value, status, report["live_status"]])
        for row in report["regressions"]:
            writer.writerow(["mocked", row["test"], row["seconds"], row["outcome"], row["detail"]])
        for row in report.get("integration", []):
            writer.writerow(["integration", row["test"], row["seconds"], row["outcome"], row["detail"]])
        for name, value in report["mocked_metrics"].items():
            writer.writerow(["mocked_summary", name, value,
                             "unavailable" if value is None else "measured", "Test fixtures"])
        for row in report["score_runs"]:
            status = "measured" if row["score"] is not None else "unavailable"
            writer.writerow(["score", f"{row['fixture_id']}/{row['repeat']}", row["score"], status,
                             row["error"] or row["label_status"]])
        for row in report["scenario_turns"]:
            writer.writerow(["route", f"{row['fixture_id']}/{row['turn']}", row["route"],
                             "measured" if row["route"] else "unavailable",
                             row["error"] or f"Expected {row['expected_route']}"])
    lines = [
        "# HirePilot evaluation report", "",
        f"Split **{report['split']}** · model **{report['model']}** · live status **{report['live_status']}**",
        "", "Reference labels are provisional unless explicitly marked human-reviewed.",
        "", "Zero sample counts describe the run inventory. Missing quality and latency results are unavailable.", "",
        "| Live metric | Result |", "|---|---|",
    ]
    for name, value in report["metrics"].items():
        display = "Unavailable" if value is None else f"{value:.6g}"
        lines.append(f"| {name} | {display} |")
    lines += ["", "## Mocked regression results", ""]
    counts = Counter(row["outcome"] for row in report["regressions"])
    if counts:
        lines.append(", ".join(f"{count} {outcome.replace('_', ' ')}" for outcome, count in sorted(counts.items())) + ".")
        lines.append("")
    mocked = report["mocked_metrics"]
    if mocked["report_integrity_pass_rate"] is not None:
        lines.append(f"Report integrity passed in {mocked['report_integrity_pass_rate']:.0%} of "
                     f"{mocked['report_integrity_checks']} mocked report checks. "
                     "The sample consists of a normal completion and a retry after provider failure.")
        lines.append("")
    if not report["regressions"]:
        lines.append("Unavailable. No Pytest result file supplied.")
    for row in report["regressions"]:
        detail = row["detail"].splitlines()[0] if row["detail"] else ""
        lines.append(f"- **{row['outcome']}** `{row['test']}` {detail}")
    if report.get("integration"):
        lines += ["", "## Isolated service integration", ""]
        for row in report["integration"]:
            detail = row["detail"].splitlines()[0] if row["detail"] else ""
            lines.append(f"- **{row['outcome']}** `{row['test']}` {detail}")
    lines += ["", "See the JSON report for run settings, fixture IDs, provider calls, and source hashes.", ""]
    (output / "baseline.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["development", "heldout"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pytest-xml", type=Path)
    parser.add_argument("--integration-xml", type=Path)
    parser.add_argument("--annotations", type=Path)
    parser.add_argument("--review-report", type=Path, help="Apply reviews to an existing JSON run")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    if args.review_report and (args.live or not args.annotations):
        parser.error("--review-report requires --annotations and cannot be combined with --live")
    if args.annotations and not args.review_report:
        parser.error("--annotations requires --review-report")
    if args.review_report:
        report = json.loads(args.review_report.read_text(encoding="utf-8"))
        if report["split"] != args.split:
            parser.error("--split must match the existing report")
        annotations = json.loads(args.annotations.read_text(encoding="utf-8"))
        apply_reviews(report, annotations)
        report["settings"]["annotation_sha256"] = hash_value(args.annotations.read_bytes())
        write_reports(args.output, report)
        return 0
    cases = load_fixtures(args.split, "cases")
    scenarios = load_fixtures(args.split, "scenarios")
    scores, turns, sessions, calls = [], [], [], []
    status = "disabled"
    if args.live:
        from groq import Groq, GroqError

        try:
            sdk = Groq(timeout=45, max_retries=0)
        except GroqError:
            status = "client_initialization_failed"
        else:
            with sdk:
                client = MeteredClient(sdk)
                nodes = graph_namespace(client, compiled=True)
                scores = list(live_scores(client, nodes, cases, args.repeats))
                for scenario in scenarios:
                    scenario_turns, session = replay(client, nodes["interview_graph"], scenario)
                    turns.extend(scenario_turns)
                    sessions.append(session)
                calls = client.calls
                status = "completed_with_errors" if any(row["error"] for row in scores + turns + calls) else "completed"
    files = ["backend/agents/prompts.py", "backend/agents/graph.py", "backend/main.py",
             "backend/agents/scorecards.py", "backend/services/interview.py",
             "backend/services/interview_repository.py", "backend/services/question_audio.py",
             "backend/migrations/0001_interview_states.sql", "backend/db_migrations.py", "backend/orm.py",
             "evaluation/metrics.py", "evaluation/run.py",
             "evaluation/source.py", "tests/conftest.py", "tests/test_workflow_baseline.py",
             "tests/test_evaluation.py", "tests/test_interview_integrity.py", "tests/test_recovery.py",
             "tests/integration/test_persistent_sessions.py",
             *(f"evaluation/fixtures/{args.split}/{kind}.json" for kind in ("cases", "scenarios"))]
    installed = {dist.metadata["Name"].lower(): dist.version for dist in importlib.metadata.distributions()}
    regressions = regression_results(args.pytest_xml)
    report_checks = [row["outcome"] == "passed" for row in regressions
                     if row["test"].startswith("test_report_")
                     and row["outcome"] in {"passed", "known_failure", "failure"}]
    report = dict(
        created_at_utc=datetime.now(timezone.utc).isoformat(), split=args.split, model=MODEL,
        live_status=status, python=platform.python_version(),
        versions={package: installed.get(package)
                  for package in ("fastapi", "groq", "langgraph", "pydantic", "pytest",
                                  "redis", "sqlalchemy", "psycopg2-binary")},
        settings=dict(repeats=args.repeats, provider_timeout_seconds=45, provider_retries=0,
                      model_sampling="production call arguments and provider defaults",
                      annotation_sha256=None),
        source_sha256={path: hash_value((ROOT / path).read_bytes()) for path in files},
        fixtures=dict(cases=[case["id"] for case in cases], scenarios=[case["id"] for case in scenarios]),
        metrics=summarize(scores, turns, sessions, calls),
        regressions=regressions,
        integration=regression_results(args.integration_xml),
        mocked_metrics=dict(report_integrity_checks=len(report_checks),
                            report_integrity_pass_rate=average(report_checks)),
        score_runs=scores, scenario_turns=turns, scenario_runs=sessions, provider_calls=calls,
    )
    write_reports(args.output, report)
    return int(status in {"client_initialization_failed", "completed_with_errors"})


if __name__ == "__main__":
    sys.exit(main())
