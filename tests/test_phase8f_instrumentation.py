import asyncio
import json
from types import SimpleNamespace

import pytest

from backend.agents import prompts
from backend.services.resume_pdf import extract_resume
from backend.timing import measure, request_timing
from dev import phase8f
from evaluation.source import graph_namespace


def test_original_graph_reports_measured_stages_without_input_text():
    budget = phase8f.PilotBudget()
    delegate = phase8f.bounded_chat(phase8f.offline_chat, budget)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=delegate)))
    graph = graph_namespace(client, compiled=True)["interview_graph"].with_config(callbacks=[phase8f.GraphTimings()])
    events = []
    private_marker = "never serialize this synthetic input"
    with request_timing(events.append, "request-a"):
        state = graph.invoke({"phase": "START", "resume_text": private_marker, "job_description": private_marker,
                              "follow_up_count": 0, "turns": {}})
        assessment = graph.invoke({
            **state, "phase": "ASSESS", "active_turn_id": "fake-turn",
            "turns": {"fake-turn": {"turn_id": "fake-turn", "position": 1, "parent_turn_id": None,
                                    "question": state["current_question"],
                                    "competency": state["target_competency"], "answer": "A synthetic answer."}},
        })
        graph.invoke({**state, **assessment, "phase": "NEXT"})
    stages = {event["stage"] for event in events}
    assert {"resume_analysis", "job_analysis", "resume_job_matching", "strategy_generation",
            "question_generation", "answer_evaluation", "follow_up_routing", "gpt_oss_request"} <= stages
    assert all(event["request_id"] == "request-a" and event["duration_ms"] >= 0 for event in events)
    assert "never serialize" not in json.dumps(events)
    assert budget.calls["question_generation"] == 2


def test_assessment_retries_are_counted_and_stopped_before_dispatch():
    budget = phase8f.PilotBudget()
    forwarded = []

    def delegate(**kwargs):
        forwarded.append(kwargs["max_completion_tokens"])
        raise TimeoutError("Synthetic provider timeout")

    completion = phase8f.bounded_chat(delegate, budget)
    messages = [{"role": "system", "content": prompts.RESPONSE_EVALUATION_PROMPT}]
    for _ in range(12):
        with pytest.raises(TimeoutError):
            completion(model="openai/gpt-oss-20b", messages=messages)
    with pytest.raises(phase8f.BudgetExhausted):
        completion(model="openai/gpt-oss-20b", messages=messages)
    assert forwarded == [1024] * 12


def test_budget_gate_reserves_before_dispatch_and_halts_on_provider_rate_limit():
    budget, events = phase8f.PilotBudget(), []
    forwarded = []

    def delegate(**kwargs):
        forwarded.append(kwargs["model"])
        problem = RuntimeError("body must not appear in timing logs")
        problem.status_code = 429
        raise problem

    completion = phase8f.bounded_chat(delegate, budget)
    questions = [{"role": "system", "content": prompts.QUESTION_GENERATION_PROMPT}]
    with request_timing(events.append, "run-key"):
        with pytest.raises(RuntimeError):
            completion(model="openai/gpt-oss-20b", messages=questions)
        with pytest.raises(phase8f.BudgetExhausted):
            completion(model="openai/gpt-oss-20b", messages=questions)
    assert len(forwarded) == 1
    assert events[0]["provider_status"] == 429 and events[0]["outcome"] == "failed"
    assert "body must not appear" not in json.dumps(events)
    with pytest.raises(phase8f.BudgetExhausted):
        phase8f.PilotBudget().reserve("question_generation", phase8f.INPUT_RESERVATION_LIMIT + 1)


@pytest.mark.parametrize("duration", [None, 0, -1, 45.01, float("nan")])
def test_live_voice_admission_requires_a_valid_server_measured_duration(duration):
    budget = phase8f.PilotBudget()
    with pytest.raises(phase8f.BudgetExhausted):
        budget.reserve_measured_voice(duration)
    assert not budget.calls
    with pytest.raises(phase8f.BudgetExhausted):
        budget.reserve_measured_voice(15)


def test_provider_metadata_keeps_only_counts_and_timings():
    data = phase8f.usage_metadata(SimpleNamespace(usage=SimpleNamespace(
        prompt_tokens=20, completion_tokens=8, total_time=0.1, queue_time=0.025, secret="not logged",
        completion_tokens_details=SimpleNamespace(reasoning_tokens=4),
    )))
    assert data == {"prompt_tokens": 20, "completion_tokens": 8, "provider_total_time_ms": 100,
                    "provider_queue_time_ms": 25, "reasoning_tokens": 4}


def test_middleware_emits_generated_correlation_and_body_counts_without_identifiers():
    async def exercise():
        events, sent = [], []

        async def app(scope, receive, send):
            await receive()
            with measure("database_persistence"):
                pass
            await send({"type": "http.response.start", "status": 200, "headers": []})

        async def receive():
            return {"type": "http.request", "body": b"recording marker"}

        async def send(event):
            sent.append(event)

        middleware = phase8f.TimingMiddleware(app, events.append)
        await middleware({"type": "http", "method": "GET", "path": "/session/private-token/audio/private-turn",
                          "query_string": b"keep-this-private"}, receive, send)
        assert len(events) == 2
        record = events[-1]
        assert record["stage"] == "question_audio" and record["request_body_bytes"] == 16
        assert events[0]["request_id"] == record["request_id"]
        assert record["request_id"].encode() in dict(sent[0]["headers"])[b"server-timing"]
        assert "private" not in json.dumps(events) and "recording marker" not in json.dumps(events)
        with measure("unscoped"):
            pass
        assert len(events) == 2

    asyncio.run(exercise())


def test_synthetic_resume_pdf_passes_the_real_parser(tmp_path, monkeypatch):
    monkeypatch.setattr(phase8f, "ARTIFACTS", tmp_path)
    # Keep artifact output outside the checked-in docs in this test.
    monkeypatch.setattr(phase8f, "ROOT", tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "phase8f-synthetic-resume.txt").write_text("Taylor Example (synthetic)\\test", encoding="ascii")
    phase8f.create_resume_pdf()
    with (tmp_path / "phase8f-synthetic-resume.pdf").open("rb") as pdf:
        text = extract_resume(pdf)
    assert "Taylor Example (synthetic)" in text
