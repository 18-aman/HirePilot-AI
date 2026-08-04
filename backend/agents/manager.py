from typing import Dict, Any, List

class InterviewStateManager:
    """
    Deterministic Pure-Python session state registry tracker.
    Contains zero LLM logic.
    """
    def __init__(self):
        # In a real app, this would be backed by Redis for persistence across requests
        self.sessions: Dict[str, Dict[str, Any]] = {}

    def create_session(self, session_id: str, candidate_info: dict, job_description: str, resume_text: str):
        self.sessions[session_id] = {
            "session_id": session_id,
            "resume_text": resume_text,
            "job_description": job_description,
            "candidate_profile": {},
            "match_analysis": "",
            "interview_strategy": "",
            "current_question": "",
            "questions_history": [],
            "current_answer": "",
            "answers_history": [],
            "last_evaluation": {},
            "evaluations_history": [],
            "route_token": "",
            "follow_up_count": 0,
            
            # Non-graph metadata
            "candidate_info": candidate_info,
            "trust_score": 100.0,
            "proctoring_flags": [],
            "status": "INITIALIZED"
        }

    def get_state(self, session_id: str) -> dict:
        return self.sessions.get(session_id, {})

    def update_state(self, session_id: str, key: str, value: Any):
        if session_id in self.sessions:
            self.sessions[session_id][key] = value

    def append_list_state(self, session_id: str, key: str, value: Any):
        if session_id in self.sessions and isinstance(self.sessions[session_id].get(key), list):
            self.sessions[session_id][key].append(value)

# Singleton instance for the app
state_manager = InterviewStateManager()
