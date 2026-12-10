import json
from typing import TypedDict
from langgraph.graph import StateGraph, END
from groq import APIError, Groq
from .scorecards import InterviewPlan, Scorecard
from .prompts import (
    CANDIDATE_PROFILING_PROMPT,
    JOB_PROFILING_PROMPT,
    RESUME_JD_MATCHING_PROMPT,
    INTERVIEW_STRATEGY_PROMPT,
    QUESTION_GENERATION_PROMPT,
    RESPONSE_EVALUATION_PROMPT,
)

groq_client = Groq(max_retries=0, timeout=30)

# Define Graph State
class InterviewState(TypedDict, total=False):
    session_id: str
    phase: str
    resume_text: str
    job_description: str
    candidate_profile: dict
    job_profile: dict
    match_analysis: str
    competencies: list[str]
    competency_index: int
    target_competency: str
    follow_up_reason: str
    current_question: str
    turns: dict[str, dict]
    active_turn_id: str
    last_evaluation: dict
    route_token: str
    follow_up_count: int

def profile_candidate(state: InterviewState):
    response = groq_client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": CANDIDATE_PROFILING_PROMPT},
            {"role": "user", "content": f"Resume Text: {state['resume_text']}"}
        ],
        response_format={"type": "json_object"}
    )
    try:
        profile = json.loads(response.choices[0].message.content)
    except:
        profile = {}
    return {"candidate_profile": profile}

def profile_job(state: InterviewState):
    response = groq_client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": JOB_PROFILING_PROMPT},
            {"role": "user", "content": f"JD Text: {state['job_description']}"}
        ],
        response_format={"type": "json_object"}
    )
    try:
        profile = json.loads(response.choices[0].message.content)
    except:
        profile = {}
    return {"job_profile": profile}

def match_resume(state: InterviewState):
    response = groq_client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": RESUME_JD_MATCHING_PROMPT},
            {"role": "user", "content": f"Candidate Profile: {json.dumps(state['candidate_profile'])}\nJob Profile: {json.dumps(state['job_profile'])}"}
        ]
    )
    return {"match_analysis": response.choices[0].message.content}

def generate_strategy(state: InterviewState):
    response = groq_client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": INTERVIEW_STRATEGY_PROMPT},
            {"role": "user", "content": f"Match Analysis: {state['match_analysis']}"}
        ],
        response_format={"type": "json_object"},
    )
    plan = InterviewPlan.model_validate_json(response.choices[0].message.content)
    return {"competencies": plan.competencies, "competency_index": 0,
            "target_competency": plan.competencies[0], "route_token": "START"}

def generate_question(state: InterviewState):
    turns = state.get("turns", {})
    previous = turns.get(state.get("active_turn_id"), {})
    context = {
        "route": state["route_token"],
        "target_competency": state["target_competency"],
        "previous_answer": previous.get("answer"),
        "previous_competency": previous.get("competency"),
        "follow_up_reason": state.get("follow_up_reason"),
        "competencies": state["competencies"],
        "job_description": state["job_description"],
        "candidate_profile": state.get("candidate_profile", {}),
        "history": [
            {key: turn[key] for key in ("turn_id", "competency", "question", "answer")}
            for turn in sorted(turns.values(), key=lambda item: item["position"]) if turn["answer"] is not None
        ],
    }
    response = groq_client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": QUESTION_GENERATION_PROMPT},
            {"role": "user", "content": json.dumps(context)},
        ]
    )
    question = (response.choices[0].message.content or "").strip()
    if not question:
        raise ValueError("Question generation returned empty text")
    return {"current_question": question}

def evaluate_response(state: InterviewState):
    turn = state["turns"][state["active_turn_id"]]
    parent = state["turns"].get(turn["parent_turn_id"])
    context = {
        "job_description": state["job_description"],
        "competency": turn["competency"],
        "question": turn["question"],
        "answer": turn["answer"],
        "previous_question": parent["question"] if parent else None,
        "previous_answer": parent["answer"] if parent else None,
    }
    for attempt in range(2):
        messages = [
            {"role": "system", "content": RESPONSE_EVALUATION_PROMPT},
            {"role": "user", "content": json.dumps(context)},
        ]
        if attempt:
            messages.append({"role": "system", "content": "Return exactly the requested JSON scorecard."})
        try:
            response = groq_client.chat.completions.create(
                model="openai/gpt-oss-20b", messages=messages, response_format={"type": "json_object"}
            )
        except (APIError, TimeoutError):
            reason = "provider_unavailable"
        else:
            content = response.choices[0].message.content if response.choices else None
            try:
                return {"last_evaluation": Scorecard.from_provider_json(content).model_dump()}
            except (ValueError, TypeError):
                reason = "invalid_scorecard"
    return {"last_evaluation": {"status": "unscored", "reason": reason}}

def adaptive_routing(state: InterviewState):
    index = state["competency_index"]
    evaluation = state["last_evaluation"]
    count = state["follow_up_count"]
    if evaluation.get("requires_followup") and count < 2:
        return {"route_token": "FOLLOW_UP", "target_competency": state["competencies"][index],
                "follow_up_count": count + 1, "follow_up_reason": evaluation["feedback"]}
    if index + 1 == len(state["competencies"]):
        return {"route_token": "TERMINATE", "follow_up_count": 0, "follow_up_reason": ""}
    return {"route_token": "CONTINUE", "competency_index": index + 1,
            "target_competency": state["competencies"][index + 1],
            "follow_up_count": 0, "follow_up_reason": ""}

def route_decision(state: InterviewState):
    return state['route_token']

def route_entry(state: InterviewState):
    if state["phase"] == "ASSESS":
        return ["evaluate_response"]
    if state["phase"] == "NEXT":
        return ["adaptive_routing"]
    return ["profile_candidate", "profile_job"]

# Build the Graph
workflow = StateGraph(InterviewState)

workflow.add_node("profile_candidate", profile_candidate)
workflow.add_node("profile_job", profile_job)
workflow.add_node("match_resume", match_resume)
workflow.add_node("generate_strategy", generate_strategy)
workflow.add_node("generate_question", generate_question)
workflow.add_node("evaluate_response", evaluate_response)
workflow.add_node("adaptive_routing", adaptive_routing)

# Edges for initial setup pipeline
# In LangGraph, when multiple nodes point to a single target node, 
# the target node automatically waits for all upstream dependencies to finish.
workflow.add_edge(["profile_candidate", "profile_job"], "match_resume")
workflow.add_edge("match_resume", "generate_strategy")
workflow.add_edge("generate_strategy", "generate_question")
workflow.add_edge("generate_question", END) # Halts after generating a question

# The evaluation pipeline
workflow.add_edge("evaluate_response", END)

workflow.add_conditional_edges(
    "adaptive_routing",
    route_decision,
    {
        "FOLLOW_UP": "generate_question",
        "CONTINUE": "generate_question",
        "TERMINATE": END
    }
)

# Conditional Entry Point
workflow.set_conditional_entry_point(
    route_entry,
    {
        "profile_candidate": "profile_candidate",
        "profile_job": "profile_job",
        "evaluate_response": "evaluate_response",
        "adaptive_routing": "adaptive_routing",
    }
)

# Compile
interview_graph = workflow.compile()
