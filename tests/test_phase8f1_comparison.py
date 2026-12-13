import json
from math import ceil
from types import SimpleNamespace

import pytest

from backend import schemas
from backend.agents import prompts
from backend.timing import request_timing
from dev import phase8f, phase8f_prompts
from dev.phase8f_schedule import candidate_schedule
from evaluation.source import graph_namespace


ANSWERS = (
    "Use None as the default and allocate in the function.",
    "I would randomly split the rows and report the validation score.",
    "I would fit preprocessing on the training folds to avoid leaking information from the test set.",
    "I would track accuracy and use a default cutoff.",
    "Use a tenant-scoped key and store the result atomically.",
    "Compare baselines with delayed labels and track drift.",
)
RETRY_DIRECTIVE = "Return exactly the requested JSON scorecard."


def count_request(body, stage, optimized):
    system = body["messages"][0]["content"]
    if optimized and stage in phase8f_prompts.STRUCTURE_TEXT:
        structure = " ".join(phase8f_prompts.STRUCTURE_TEXT[stage])
    elif stage in ("resume_analysis", "job_analysis"):
        structure = system.split("EXTRACTION REQUIREMENTS:", 1)[1].split("CONSTRAINTS:", 1)[0].strip()
    elif stage == "resume_job_matching":
        structure = system.split("OUTPUT REQUIREMENTS:", 1)[-1].split("CONSTRAINTS:", 1)[0].strip() if not optimized else ""
    elif stage == "strategy_generation":
        structure = system.split("Return only", 1)[-1].strip()
    else:
        structure = ""
    content = sum(len(item["content"].encode("utf-8")) for item in body["messages"])
    return {
        "stage": stage, "content_bytes": content, "estimated_content_tokens": ceil(content / 4),
        "format_instruction_bytes": len(structure.encode("utf-8")),
        "input_units": phase8f.input_reservation(body["messages"]),
        "completion": body["max_completion_tokens"],
        "json_mode": body.get("response_format") == {"type": "json_object"},
    }


@pytest.mark.parametrize("optimized", [False, True], ids=["archived", "text-v1"])
def test_compare_same_synthetic_interview(app, optimized):
    budget = phase8f.PilotBudget(optimized=optimized)
    captured = []

    def provider(**kwargs):
        stage = phase8f.OFFLINE_PROMPT_STAGES[kwargs["messages"][0]["content"]]
        captured.append(count_request(kwargs, stage, optimized))
        return phase8f.offline_chat(**kwargs)

    graph = graph_namespace(SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=phase8f.bounded_chat(provider, budget)))), compiled=True)["interview_graph"]
    app.workflow.graph = graph
    app.row.job_description = phase8f_prompts.PILOT_JD
    app.db.commit()
    resume = (phase8f.ROOT / "docs" / "phase8f-synthetic-resume.txt").read_text(encoding="ascii")
    actual_groups = []
    events = []
    with request_timing(events.append, "initialization"):
        response = app.http.post("/interview/start", json={
            "session_id": app.session_id, "name": "Taylor Example", "email": app.row.email, "resume_text": resume,
        })
    assert response.status_code == 200
    state = response.json()
    deadline = state["expires_at"]
    actual_groups.append(captured[:])
    turns = []
    for index, answer in enumerate(ANSWERS):
        turns.append(state["turn_id"])
        start = len(captured)
        with request_timing(events.append, f"answer-{index + 1}"):
            result = app.http.post("/interview/answer", json={
                "session_id": app.session_id, "turn_id": state["turn_id"], "answer_text": answer,
            })
        assert result.status_code == 200
        state = result.json()
        actual_groups.append(captured[start:])
        if index != 5:
            assert state["status"] == "success"
            assert state["expires_at"] == deadline
            assert "evaluation" not in state
    assert len(set(turns)) == 6 and state["reason"] == "completed"
    report = schemas.SessionResponse.model_validate(app.row)
    assert report.status == "COMPLETED" and report.final_score == "7.4/10"
    assert [row["answer"] for row in report.transcript] == list(ANSWERS)
    assert report.transcript[2]["parent_turn_id"] == turns[1]
    assert all(set(row["evaluation"]) == {"technical_correctness_rating", "feedback", "requires_followup"}
               for row in report.transcript)
    assert len(captured) == 16

    def units(group, retry=False):
        total = sum(row["input_units"] + row["completion"] for row in group)
        if retry:
            for row in group:
                if row["stage"] == "answer_evaluation":
                    total += row["input_units"] + row["completion"] + 32 + len(RETRY_DIRECTIVE)
        return total

    normal = [units(group) for group in actual_groups]
    worst = [units(group, retry=True) for group in actual_groups]
    print("group reservations:", normal, worst)
    if optimized:
        normal_offsets = candidate_schedule(normal)
        max_offsets = candidate_schedule(worst)
        assert max(worst) <= 8000
        now = [0]
        worst_budget = phase8f.PilotBudget(optimized=True, minute_token_limit=8000, clock=lambda: now[0])
        for offset, group in zip(max_offsets, actual_groups):
            now[0] = offset
            for row in group:
                stage, size, cap = row["stage"], row["input_units"], row["completion"]
                attempts = [size, size + 32 + len(RETRY_DIRECTIVE)] if stage == "answer_evaluation" else [size]
                for attempt_size in attempts:
                    with worst_budget.dispatch(stage, attempt_size):
                        worst_budget.admit_wire("chat", attempt_size, cap)
        assert worst_budget.outbound["chat"] == 22
        assert worst_budget.completion_reserved == phase8f.OPTIMIZED_COMPLETION_LIMIT
    else:
        with pytest.raises(ValueError, match="single candidate action"):
            candidate_schedule(normal)
        normal_offsets = max_offsets = None
    print(json.dumps({
        "profile": "text-v1" if optimized else "archived", "setup": actual_groups[0],
        "normal_group_units": normal, "retry_group_units": worst,
        "normal_offsets_seconds": normal_offsets, "retry_offsets_seconds": max_offsets,
        "input_units": budget.input_reserved, "completion_tokens": budget.completion_reserved,
        "fixture_retry_combined": sum(worst),
        "prompt_bytes": sum(row["content_bytes"] for row in captured),
        "approximate_input_tokens": sum(row["estimated_content_tokens"] for row in captured),
    }))


def test_optimization_keeps_full_source_and_exact_follow_up_evidence():
    context = {
        "route": "FOLLOW_UP", "job_description": "Another job has a mandatory requirement",
        "previous_answer": "Exact earlier answer", "previous_competency": "Python",
        "follow_up_reason": "Clarify earlier evidence", "target_competency": "Python",
        "candidate_profile": {"projects": ["Preserve this project"]},
        "history": [{"question": "Earlier question", "answer": "Exact earlier answer", "turn_id": "1"}],
    }
    original = [
        {"role": "system", "content": prompts.QUESTION_GENERATION_PROMPT},
        {"role": "user", "content": json.dumps(context)},
    ]
    changed = json.loads(phase8f_prompts.optimized_messages("question_generation", original)[1]["content"])
    assert changed["job_description"] == context["job_description"]
    assert changed["candidate_profile"] == context["candidate_profile"]
    assert changed["previous_answer"] == context["previous_answer"]
    assert changed["history"] == ["Earlier question"]
    scorecard = [
        {"role": "system", "content": prompts.RESPONSE_EVALUATION_PROMPT},
        {"role": "user", "content": json.dumps({
            "answer": "Exact candidate answer", "previous_answer": "Parent evidence",
            "job_description": phase8f_prompts.PILOT_JD,
        })},
    ]
    changed = phase8f_prompts.optimized_messages("answer_evaluation", scorecard)
    assert changed[0] == scorecard[0]
    assert json.loads(changed[1]["content"]) == json.loads(scorecard[1]["content"])


def test_optimized_length_stop_keeps_the_attempt_reserved():
    budget = phase8f.PilotBudget(optimized=True)
    reply = SimpleNamespace(choices=[SimpleNamespace(finish_reason="length")])
    call = phase8f.bounded_chat(lambda **_: reply, budget)
    with pytest.raises(phase8f.BudgetExhausted, match="incomplete evidence"):
        call(model="openai/gpt-oss-20b", messages=[{"role": "system", "content": prompts.CANDIDATE_PROFILING_PROMPT}])
    assert budget.halted and budget.calls["resume_analysis"] == 1 and budget.completion_reserved == 512


def test_text_rehearsal_disables_both_audio_entry_points_without_changing_the_question():
    graph = SimpleNamespace(with_config=lambda **_: None)
    workflow = SimpleNamespace(
        _question_response=lambda session_id, turn: {"audio_url": "/unused", "question": turn},
        audio=SimpleNamespace(render=lambda *_: pytest.fail("Synthesizer should be disabled")),
    )
    backend = SimpleNamespace(
        groq_client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace())),
        stt_engine=SimpleNamespace(groq_client=SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace()))),
        tts_engine=SimpleNamespace(), interview_nodes=SimpleNamespace(interview_graph=graph), interview_workflow=workflow,
    )
    budget = phase8f.PilotBudget(optimized=True)
    phase8f.attach_offline_providers(backend, budget)
    assert workflow._question_response("synthetic", "Fixture question") == {
        "audio_url": "", "question": "Fixture question",
    }
    for entry in (workflow.audio.render, backend.tts_engine.generate_audio):
        with pytest.raises(RuntimeError, match="disabled"):
            entry("Fixture")
    with pytest.raises(phase8f.BudgetExhausted):
        budget.reserve("speech_synthesis")
    assert not budget.outbound
