import os
import json
from typing import TypedDict, Annotated, List
from langgraph.graph import StateGraph, END
import httpx
from groq import Groq
from .prompts import (
    CANDIDATE_PROFILING_PROMPT,
    JOB_PROFILING_PROMPT,
    RESUME_JD_MATCHING_PROMPT,
    INTERVIEW_STRATEGY_PROMPT,
    QUESTION_GENERATION_PROMPT,
    RESPONSE_EVALUATION_PROMPT,
    ADAPTIVE_STRATEGY_PROMPT
)

# Initialize Groq Client
# Ensure GROQ_API_KEY is in the environment
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"), http_client=httpx.Client(verify=False))

import operator
from typing import TypedDict, Annotated, List

# Define Graph State
class InterviewState(TypedDict):
    session_id: str
    resume_text: str
    job_description: str
    candidate_profile: dict
    job_profile: dict
    match_analysis: str
    interview_strategy: str
    current_question: str
    questions_history: Annotated[List[str], operator.add]
    current_answer: str
    answers_history: Annotated[List[str], operator.add]
    last_evaluation: dict
    evaluations_history: Annotated[List[dict], operator.add]
    route_token: str
    follow_up_count: int

def profile_candidate(state: InterviewState):
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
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
        model="llama-3.3-70b-versatile",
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
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": RESUME_JD_MATCHING_PROMPT},
            {"role": "user", "content": f"Candidate Profile: {json.dumps(state['candidate_profile'])}\nJob Profile: {json.dumps(state['job_profile'])}"}
        ]
    )
    return {"match_analysis": response.choices[0].message.content}

def generate_strategy(state: InterviewState):
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": INTERVIEW_STRATEGY_PROMPT},
            {"role": "user", "content": f"Match Analysis: {state['match_analysis']}"}
        ]
    )
    return {"interview_strategy": response.choices[0].message.content}

def generate_question(state: InterviewState):
    history = "\n".join([f"Q: {q}\nA: {a}" for q, a in zip(state['questions_history'], state['answers_history'])])
    jd_context = f"\n\nJOB DESCRIPTION CONTEXT:\n{state.get('job_description', 'General Role')}\n"
    resume_context = f"\n\nCANDIDATE RESUME PROFILE:\n{json.dumps(state.get('candidate_profile', {}), indent=2)}\n"
    
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": QUESTION_GENERATION_PROMPT + jd_context + resume_context},
            {"role": "user", "content": f"Strategy: {state['interview_strategy']}\nHistory: {history}"}
        ]
    )
    question = response.choices[0].message.content.strip()
    return {"current_question": question, "questions_history": [question]} # Reducer needs to handle list appends in LangGraph if set up, here we simplify

def evaluate_response(state: InterviewState):
    jd_context = f"\n\nJOB DESCRIPTION CONTEXT:\n{state.get('job_description', 'General Role')}\n"
    
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": RESPONSE_EVALUATION_PROMPT + jd_context},
            {"role": "user", "content": f"Question: {state['current_question']}\nAnswer: {state['current_answer']}"}
        ],
        response_format={"type": "json_object"}
    )
    try:
        eval_data = json.loads(response.choices[0].message.content)
    except:
        eval_data = {"technical_correctness_rating": 0, "feedback": "Error parsing", "requires_followup": False}
    return {"last_evaluation": eval_data, "evaluations_history": [eval_data]}

def adaptive_routing(state: InterviewState):
    if "[SYSTEM]" in state.get('current_answer', ""):
        return {"route_token": "TERMINATE"}
        
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": ADAPTIVE_STRATEGY_PROMPT},
            {"role": "user", "content": f"Evaluation: {json.dumps(state['last_evaluation'])}\nFollowups: {state['follow_up_count']}"}
        ]
    )
    token = response.choices[0].message.content.strip()
    # Enforce pure token
    if "FOLLOW_UP" in token: token = "FOLLOW_UP"
    elif "TERMINATE" in token: token = "TERMINATE"
    else: token = "CONTINUE"
    return {"route_token": token}

def route_decision(state: InterviewState):
    return state['route_token']

def route_entry(state: InterviewState):
    if state.get("current_answer"):
        return ["evaluate_response"]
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
workflow.add_edge("profile_candidate", "match_resume")
workflow.add_edge("profile_job", "match_resume")
workflow.add_edge("match_resume", "generate_strategy")
workflow.add_edge("generate_strategy", "generate_question")
workflow.add_edge("generate_question", END) # Halts after generating a question

# The evaluation pipeline
workflow.add_edge("evaluate_response", "adaptive_routing")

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
        "evaluate_response": "evaluate_response"
    }
)

# Compile
interview_graph = workflow.compile()
