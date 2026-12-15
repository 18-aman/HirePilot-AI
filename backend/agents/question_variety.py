"""Primary question variety for the standard interview runtime."""
import hashlib
import json
import re

from .prompts import QUESTION_GENERATION_PROMPT


VARIED_QUESTION_PROMPT = QUESTION_GENERATION_PROMPT + """
For a primary question, use primary_angle to vary the technical task while keeping
the recruiter-selected competency, difficulty and requirements. Avoid questions
and close paraphrases in earlier_questions, including unanswered questions.
For a follow-up, extend the candidate's actual answer. Ignore primary_angle.
"""

PRIMARY_ANGLES = ("explain a trade-off", "diagnose a failure", "design a solution",
                  "validate a solution", "review an implementation")
REHEARSAL_QUESTIONS = {
    "Python correctness": (
        "How would you avoid sharing a mutable default argument across Python calls?",
        "How can two Python variables point at the same list, and how would you prove that a change through one affects the other?",
        "How would you test a Python function that should sort its input without modifying the caller's list?",
    ),
    "ML validation": (
        "How would you split a dataset when multiple rows belong to the same customer?",
        "Why can fitting a scaler before cross-validation inflate validation performance, and where would you fit it instead?",
        "How would you evaluate a model for a time series without leaking future information?",
    ),
    "Model metrics": (
        "Which metric and decision threshold would you choose for rare positive events, and why?",
        "How could two models have the same ROC AUC but perform differently at a fixed operating threshold?",
        "How would you tell whether probabilities from a classification model are calibrated?",
    ),
    "Reliable services": (
        "How would you make an inference job safe to retry after a worker crashes?",
        "How would you prevent duplicate side effects when a client retries after a timeout?",
        "What would you do if a downstream dependency fails intermittently under load?",
    ),
    "Model monitoring": (
        "How would you detect model drift when labels arrive several weeks late?",
        "How would you distinguish feature drift from a change in the relationship between features and labels?",
        "Which signals would tell you that an apparent drop in model quality came from a data pipeline failure?",
    ),
}


def question_key(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def question_variant(session_id, competency):
    seed = f"{session_id}\0{competency}".encode()
    return int.from_bytes(hashlib.sha256(seed).digest()[:4], "big")


def practice_questions(competency):
    return REHEARSAL_QUESTIONS.get(competency, ()) + (
        f"What trade-off would you consider when applying {competency} under a tight deadline?",
        f"How would you diagnose a failure involving {competency} when it only happens under load?",
        f"How would you apply {competency} when designing a service that must tolerate partial failures?",
        f"What tests would you use to validate that you applied {competency} correctly?",
        f"What would you look for when reviewing an implementation that relies on {competency}?",
        f"How would you measure whether using {competency} improved a system after rollout?",
    )


def generate_varied_question(client, state):
    turns = state.get("turns", {})
    previous = turns.get(state.get("active_turn_id"), {})
    ordered = sorted(turns.values(), key=lambda item: item["position"])
    current_questions = [turn["question"] for turn in ordered]
    primary = state["route_token"] != "FOLLOW_UP"
    previous_questions = state.get("question_variety_history", []) if primary else []
    earlier = current_questions + previous_questions
    competency = state["target_competency"]
    variant = question_variant(state["session_id"], competency)
    context = {
        "route": state["route_token"], "target_competency": competency,
        "previous_answer": previous.get("answer"), "previous_competency": previous.get("competency"),
        "follow_up_reason": state.get("follow_up_reason"), "competencies": state["competencies"],
        "job_description": state["job_description"], "candidate_profile": state.get("candidate_profile", {}),
        "history": [{key: turn[key] for key in ("turn_id", "competency", "question", "answer")}
                    for turn in ordered if turn["answer"] is not None],
        "earlier_questions": earlier,
    }
    if primary:
        context.update(primary_angle=PRIMARY_ANGLES[variant % len(PRIMARY_ANGLES)], question_variant=variant)
    response = client.chat.completions.create(model="openai/gpt-oss-20b", messages=[
        {"role": "system", "content": VARIED_QUESTION_PROMPT},
        {"role": "user", "content": json.dumps(context)},
    ])
    question = (response.choices[0].message.content or "").strip()
    if not question:
        raise ValueError("Question generation returned empty text")
    keys = {question_key(item) for item in earlier}
    if primary and question_key(question) in keys:
        alternatives = practice_questions(competency)
        question = next((alternatives[(variant + offset) % len(alternatives)]
                         for offset in range(len(alternatives))
                         if question_key(alternatives[(variant + offset) % len(alternatives)]) not in keys), question)
    return {"current_question": question}
