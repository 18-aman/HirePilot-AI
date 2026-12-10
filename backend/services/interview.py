import asyncio
import hashlib
import json
import shutil
import tempfile
import uuid
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from time import monotonic

from fastapi import HTTPException


LEGACY_TIMEOUTS = {
    "[SYSTEM] The interview time limit of 40 minutes has been reached.",
    "[SYSTEM] The interview time limit has been reached.",
}
FINAL_STATUSES = {"COMPLETED", "INCOMPLETE", "TERMINATED"}
INTERVIEW_DURATION_SECONDS = 40 * 60
AUDIO_SUFFIXES = {".wav", ".webm", ".ogg", ".mp4", ".m4a", ".mp3"}


def new_turn(question, competency, parent_turn_id=None):
    return {
        "turn_id": str(uuid.uuid4()), "competency": competency, "question": question,
        "parent_turn_id": parent_turn_id, "answer": None, "evaluation": None,
        "status": "pending", "evaluation_error": None,
    }


def assessed_turn(attempt):
    evaluation = attempt["evaluation"]
    unscored = evaluation.get("status") == "unscored"
    return {**attempt["turn"], "status": "unscored" if unscored else "scored",
            "evaluation": None if unscored else evaluation, "evaluation_error": evaluation.get("reason")}


class InterviewWorkflow:
    def __init__(self, manager, graph, session_model, stt, tts):
        self.manager = manager
        self.graph = graph
        self.session_model = session_model
        self.stt = stt
        self.tts = tts

    def _row(self, db, session_id):
        row = db.query(self.session_model).filter(self.session_model.session_id == session_id).first()
        if row is None:
            raise HTTPException(404, "Session not found")
        return row

    @staticmethod
    def _commit(db):
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise

    def _audio_url(self, turn):
        async def synthesize():
            return await asyncio.wait_for(self.tts.generate_audio(turn["question"]), timeout=12)

        source = None
        name = f"{turn['turn_id']}.mp3"
        try:
            source = Path(asyncio.run(synthesize()))
            shutil.move(source, Path("backend/static/audio") / name)
        except Exception:
            # The candidate can proceed using the text question.
            return None
        finally:
            if source is not None:
                with suppress(OSError):
                    source.unlink(missing_ok=True)
        return f"/static/audio/{name}"

    def _question_response(self, turn):
        return {"status": "success", "turn_id": turn["turn_id"], "question": turn["question"],
                "audio_url": self._audio_url(turn)}

    def start(self, req, db):
        payload = json.dumps([req.name, req.email, req.resume_text]).encode()
        start_key = hashlib.sha256(payload).hexdigest()
        with self.manager.lock(req.session_id):
            row = self._row(db, req.session_id)
            if row.is_used:
                state = self.manager.get_state(req.session_id)
                if (state and state["status"] == "IN_PROGRESS" and state.get("start_key") == start_key
                        and monotonic() < state["deadline"]):
                    return state["start_response"]
                raise HTTPException(403, "This interview link has already been used.")
            if row.created_at:
                created = row.created_at
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) > created + timedelta(hours=24):
                    raise HTTPException(410, "This interview link has expired.")

            try:
                state = self.graph.invoke({
                    "phase": "START", "session_id": req.session_id, "resume_text": req.resume_text,
                    "job_description": row.job_description, "turns": {}, "follow_up_count": 0,
                })
            except Exception as exc:
                raise HTTPException(503, "Interview setup failed. You can retry this link.") from exc

            turn = new_turn(state["current_question"], state["target_competency"])
            response = {**self._question_response(turn), "match_analysis": state["match_analysis"]}
            state.update(turns={turn["turn_id"]: turn}, active_turn_id=turn["turn_id"],
                         responses={}, pending_attempt=None, status="IN_PROGRESS",
                         deadline=monotonic() + INTERVIEW_DURATION_SECONDS,
                         start_key=start_key, start_response=response)
            row.name = req.name
            row.resume_text = req.resume_text
            row.is_used = True
            row.status = "IN_PROGRESS"
            self._commit(db)
            self.manager.save(req.session_id, state)
            return response

    @staticmethod
    def _terminal(reason=None):
        return {"status": "terminated", "reason": reason, "message": "Interview complete."}

    def _finalize(self, db, row, state, reason):
        transcript = []
        primary_scores = {}
        turns = state["turns"]
        if state["pending_attempt"] is not None:
            staged = assessed_turn(state["pending_attempt"])
            turns = {**turns, staged["turn_id"]: staged}
        for turn in turns.values():
            entry = dict(turn)
            if turn["status"] == "pending":
                entry["status"] = "unanswered"
            elif turn["parent_turn_id"] is None and turn["status"] == "scored":
                primary_scores[turn["competency"]] = turn["evaluation"]["technical_correctness_rating"]
            transcript.append(entry)

        # Each planned competency contributes at most its primary question's score.
        complete = reason == "completed" and len(primary_scores) == len(state["competencies"])
        row.status = "COMPLETED" if complete else "INCOMPLETE"
        row.final_score = f"{mean(primary_scores.values()):.1f}/10" if primary_scores else "N/A"
        row.transcript = transcript
        self._commit(db)
        state.update(turns=turns, status="TERMINATED", terminal_reason=reason, pending_attempt=None)
        return self._terminal(reason)

    def event(self, session_id, event, db):
        with self.manager.lock(session_id):
            row = self._row(db, session_id)
            state = self.manager.get_state(session_id)
            if row.status in FINAL_STATUSES:
                return self._terminal(state.get("terminal_reason") if state else None)
            if not state:
                raise HTTPException(404, "Session not found")
            return self._finalize(db, row, state, event)

    def proctor(self, session_id, penalty, flags, db):
        with self.manager.lock(session_id):
            row = self._row(db, session_id)
            state = self.manager.get_state(session_id)
            if row.status in FINAL_STATUSES:
                return {**self._terminal(state.get("terminal_reason") if state else None),
                        "trust_score": row.trust_score}
            if not state:
                raise HTTPException(404, "Session not found")
            row.trust_score = max(0.0, row.trust_score - penalty)
            row.proctor_flags = list(dict.fromkeys([*(row.proctor_flags or []), *flags]))
            if row.trust_score < 50:
                return {**self._finalize(db, row, state, "proctoring"), "trust_score": row.trust_score}
            self._commit(db)
            return {"status": "success", "trust_score": row.trust_score}

    def answer_text(self, session_id, turn_id, answer, db):
        answer = answer.strip()
        if answer in LEGACY_TIMEOUTS and turn_id is None:
            return self.event(session_id, "timeout", db)
        if not answer or answer.startswith("[SYSTEM]"):
            raise HTTPException(422, "A candidate answer is required. Use the event endpoint for interview events.")
        fingerprint = hashlib.sha256(answer.encode()).hexdigest()
        return self._answer(session_id, turn_id, ("text", fingerprint), lambda: answer, db)

    def answer_audio(self, session_id, turn_id, audio, db):
        fingerprint = hashlib.file_digest(audio.file, "sha256").hexdigest()
        audio.file.seek(0)
        suffix = Path(audio.filename or "").suffix.lower()
        if suffix not in AUDIO_SUFFIXES:
            raise HTTPException(422, "Unsupported recording format.")

        def transcribe():
            with tempfile.TemporaryDirectory(prefix="hirepilot-answer-") as directory:
                path = Path(directory) / f"answer{suffix}"
                with path.open("wb") as target:
                    shutil.copyfileobj(audio.file, target)
                return self.stt.transcribe_audio(str(path)).strip()

        return self._answer(session_id, turn_id, ("audio", fingerprint), transcribe, db)

    def _answer(self, session_id, turn_id, key, read_answer, db):
        if not turn_id:
            raise HTTPException(422, "A turn ID is required.")
        with self.manager.lock(session_id):
            state = self.manager.get_state(session_id)
            if not state:
                raise HTTPException(404, "Session not found")
            previous = state["responses"].get(turn_id)
            if previous:
                if previous["key"] != key:
                    raise HTTPException(409, "This turn already has a different answer.")
                return previous["response"]
            if state["status"] == "TERMINATED":
                return self._terminal(state["terminal_reason"])
            if state["active_turn_id"] != turn_id:
                raise HTTPException(409, "The submitted turn is no longer active.")
            if monotonic() >= state["deadline"]:
                return self._finalize(db, self._row(db, session_id), state, "timeout")

            pending = state["pending_attempt"]
            if pending and pending["key"] != key:
                raise HTTPException(409, "This turn has a pending answer. Retry the original submission.")
            try:
                if pending is None:
                    answer = read_answer()
                    if not answer or answer.startswith("[SYSTEM]"):
                        raise HTTPException(422, "No candidate answer could be extracted.")
                    turn = {**state["turns"][turn_id], "answer": answer}
                    turns = {**state["turns"], turn_id: turn}
                    assessment = self.graph.invoke({**state, "turns": turns, "phase": "ASSESS"})
                    evaluation = assessment["last_evaluation"]
                    pending = {"key": key, "turn": turn, "evaluation": evaluation}
                    state["pending_attempt"] = pending

                evaluation = pending["evaluation"]
                turn = assessed_turn(pending)
                turns = {**state["turns"], turn_id: turn}
                updated = self.graph.invoke({**state, "turns": turns, "phase": "NEXT",
                                             "last_evaluation": evaluation})
            except HTTPException:
                raise
            except Exception as exc:
                raise HTTPException(503, "This turn could not be processed. Retry the same turn.") from exc

            updated.update(turns=turns, pending_attempt=None, status="IN_PROGRESS", deadline=state["deadline"])
            if updated["route_token"] == "TERMINATE":
                response = self._finalize(db, self._row(db, session_id), updated, "completed")
            else:
                parent_id = turn_id if updated["route_token"] == "FOLLOW_UP" else None
                next_turn = new_turn(updated["current_question"], updated["target_competency"], parent_id)
                turns[next_turn["turn_id"]] = next_turn
                updated["active_turn_id"] = next_turn["turn_id"]
                response = self._question_response(next_turn)
            response.update(evaluation=evaluation, answered_turn_id=turn_id)
            if key[0] == "audio":
                response["transcript"] = turn["answer"]
            updated["responses"] = {**state["responses"], turn_id: {"key": key, "response": response}}
            self.manager.save(session_id, updated)
            return response
