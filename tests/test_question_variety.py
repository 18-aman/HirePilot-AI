import json
from types import SimpleNamespace

from backend.agents.question_variety import generate_varied_question


def test_primary_duplicate_is_replaced_without_another_provider_call():
    calls = []

    def create(**request):
        calls.append(json.loads(request["messages"][1]["content"]))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="How do you test a retry??"))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    state = {
        "session_id": "synthetic-repeat",
        "route_token": "START",
        "target_competency": "Retries",
        "competencies": ["Retries"],
        "job_description": "Test technical handling of retries.",
        "question_variety_history": ["How do you test a retry?"],
    }
    result = generate_varied_question(client, state)
    assert len(calls) == 1
    assert calls[0]["earlier_questions"] == state["question_variety_history"]
    assert "primary_angle" in calls[0]
    assert "Retries" in result["current_question"]
    assert result["current_question"] != "How do you test a retry??"


def test_followup_uses_the_actual_answer_and_current_interview_questions():
    def create(**request):
        context = json.loads(request["messages"][1]["content"])
        assert context["previous_answer"] == "I retry three times."
        assert context["earlier_questions"] == ["How do you recover?", "How do you retry?"]
        assert "primary_angle" not in context
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="How would you prevent duplicate writes?"))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    state = {
        "session_id": "synthetic-followup", "route_token": "FOLLOW_UP", "target_competency": "Retries",
        "competencies": ["Retries"], "job_description": "Test retries.", "active_turn_id": "current",
        "question_variety_history": ["Other interview question"],
        "turns": {
            "skipped": {"turn_id": "skipped", "position": 1, "question": "How do you recover?", "answer": None},
            "current": {"turn_id": "current", "position": 2, "question": "How do you retry?",
                        "competency": "Retries", "answer": "I retry three times."},
        },
    }
    assert generate_varied_question(client, state)["current_question"] == "How would you prevent duplicate writes?"
