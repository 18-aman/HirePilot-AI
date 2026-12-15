import hashlib
import json
import shutil
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from math import ceil
from pathlib import Path
from statistics import mean
from urllib.parse import quote

from fastapi import HTTPException
from backend.timing import timed

from .invitation_email_proof import require_invitation_proof
from .interview_repository import InterviewLeaseConflict


LEGACY_TIMEOUTS = {
    "[SYSTEM] The interview time limit of 40 minutes has been reached.",
    "[SYSTEM] The interview time limit has been reached.",
}
FINAL_STATUSES = {"COMPLETED", "INCOMPLETE", "TERMINATED"}
INTERVIEW_DURATION_SECONDS = 40 * 60
AUDIO_SUFFIXES = {".wav", ".webm", ".ogg", ".mp4", ".m4a", ".mp3"}


def new_turn(question, competency, parent_turn_id=None, position=1, rubric=None, rubric_status=None, grounding=None):
    turn = {
        "turn_id": rubric["question_id"] if rubric else str(uuid.uuid4()), "competency": competency, "question": question,
        "parent_turn_id": parent_turn_id, "position": position, "answer": None, "evaluation": None,
        "status": "pending", "evaluation_error": None,
    }
    if rubric:
        turn["rubric"] = rubric
    if rubric_status:
        turn["rubric_status"] = rubric_status
    if grounding is not None:
        turn["grounding"] = grounding
    return turn


def assessed_turn(attempt):
    if attempt["key"][0] == "no_speech":
        return {**attempt["turn"], "status": "unanswered", "evaluation": None,
                "evaluation_error": "no_speech"}
    evaluation = attempt["evaluation"]
    unscored = evaluation.get("status") == "unscored"
    turn = {**attempt["turn"], "status": "unscored" if unscored else "scored",
            "evaluation": None if unscored else evaluation, "evaluation_error": evaluation.get("reason")}
    if "evaluator_version" in evaluation:
        turn.update(scoring_version=evaluation["evaluator_version"], scoring_method=evaluation["evaluation_method"])
    return turn


class InterviewWorkflow:
    voice_policy = None
    vary_questions = False
    def __init__(self, repository, graph, session_model, stt, audio):
        self.repository = repository
        self.graph = graph
        self.session_model = session_model
        self.stt = stt
        self.audio = audio

    def _row(self, db, session_id):
        row = db.query(self.session_model).filter(self.session_model.session_id == session_id).first()
        if row is None:
            raise HTTPException(404, "Session not found")
        return row

    @contextmanager
    def _claim(self, db, session_id, **options):
        require_invitation_proof(session_id)
        try:
            with self.repository.claim(db, session_id, **options) as claim:
                yield claim
        except InterviewLeaseConflict as exc:
            raise HTTPException(503, "Another request is processing this interview. Retry shortly.",
                                headers={"Retry-After": "2"}) from exc

    def _session_info(self, db, session_id):
        try:
            row = self._row(db, session_id)
            return row.is_used, row.status, row.created_at, row.job_description, getattr(row, "role_name", None)
        finally:
            db.rollback()

    @staticmethod
    def _invitation_valid(created):
        if created is not None:
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) >= created + timedelta(hours=24):
                raise HTTPException(410, "This interview link has expired.")

    @staticmethod
    def _clock(deadline):
        now = datetime.now(timezone.utc)
        return {"expires_at": deadline.astimezone(timezone.utc).isoformat(), "server_time": now.isoformat(),
                "remaining_seconds": max(0, ceil((deadline - now).total_seconds()))}

    def invitation(self, session_id, db):
        state = self.resume(session_id, db)
        result = {"status": "in_progress" if state["status"] == "success" else state["status"],
                  "server_time": datetime.now(timezone.utc).isoformat()}
        if state["status"] == "ready":
            row = self._row(db, session_id)
            created = row.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            result.update(role_name=row.role_name, email=row.email,
                          expires_at=(created.astimezone(timezone.utc) + timedelta(hours=24)).isoformat())
        elif state["status"] == "success":
            result["expires_at"] = state["expires_at"]
        else:
            result["reason"] = state.get("reason")
        if self.voice_policy and state['status'] in ('ready', 'success'):
            reader = getattr(self.repository, 'job_configuration', None)
            configuration = reader(db, session_id) if reader else None
            duration = configuration['duration_minutes'] if configuration else INTERVIEW_DURATION_SECONDS // 60
            result['voice'] = self.voice_policy.public(session_id, duration)
        return result

    @staticmethod
    def _question_response(session_id, turn):
        return {"status": "success", "turn_id": turn["turn_id"], "question": turn["question"],
                "audio_url": f"/session/{quote(session_id, safe='')}/audio/{turn['turn_id']}"}

    def _without_snapshot(self, db, session_id, *, allow_ready=False):
        used, status, created, _, _ = self._session_info(db, session_id)
        if status in FINAL_STATUSES:
            return self._terminal()
        if used:
            raise HTTPException(410, "This interview started before session recovery was available.")
        self._invitation_valid(created)
        if allow_ready:
            return {"status": "ready"}
        raise HTTPException(404, "Session not found")

    def resume(self, session_id, db):
        require_invitation_proof(session_id)
        snapshot = self.repository.read(db, session_id)
        if snapshot is None or snapshot.state is None:
            return self._without_snapshot(db, session_id, allow_ready=True)
        state = snapshot.state
        if state["status"] == "TERMINATED":
            return self._terminal(state["terminal_reason"])
        clock = self._clock(snapshot.expires_at)
        if not clock["remaining_seconds"]:
            return self.event(session_id, "timeout", db)
        return self._active_response(state, session_id, clock)

    def _active_response(self, state, session_id, clock):
        turn = state["turns"][state["active_turn_id"]]
        return {
            **self._question_response(session_id, turn),
            **clock,
            "pending_submission": state["pending_attempt"] is not None,
            "proctor_consent": state.get("proctor_consent", False),
            "completed_turns": [
                {key: previous[key] for key in ("turn_id", "question", "answer")}
                for previous in sorted(state["turns"].values(), key=lambda item: item["position"])
                if previous["answer"] is not None
            ],
        }

    def question_audio(self, session_id, turn_id, db):
        require_invitation_proof(session_id)
        snapshot = self.repository.read(db, session_id)
        if snapshot is None or snapshot.state is None or turn_id not in snapshot.state["turns"]:
            raise HTTPException(404, "Question not found")
        if snapshot.state["status"] == "TERMINATED" or snapshot.expires_at <= datetime.now(timezone.utc):
            raise HTTPException(410, "The interview is no longer active.")
        try:
            return self.audio.render(session_id, snapshot.state["turns"][turn_id])
        except Exception as exc:
            raise HTTPException(503, "Question audio is unavailable. You can use the text question.") from exc

    def resume_pending(self, session_id, turn_id, db):
        return self._answer(session_id, turn_id, None, None, db)

    def start(self, req, db):
        consent = getattr(req, "proctor_consent", False)
        fields = [req.name, req.email, req.resume_text]
        payload = json.dumps([*fields, True] if consent else fields).encode()
        start_key = hashlib.sha256(payload).hexdigest()
        with self._claim(db, req.session_id, create=True) as claim:
            if claim is None:
                raise HTTPException(404, "Session not found")
            used, _, created, job_description, role = self._session_info(db, req.session_id)
            if used:
                state = claim.state
                if (state and state["status"] == "IN_PROGRESS" and state.get("start_key") == start_key
                        and not state.get("responses") and not state.get("pending_attempt")
                        and datetime.now(timezone.utc) < claim.expires_at):
                    return self._active_response(state, req.session_id, self._clock(claim.expires_at))
                raise HTTPException(403, "This interview link has already been used.")
            self._invitation_valid(created)
            if self.voice_policy and self.voice_policy.requires_devices(req.session_id) and not consent:
                raise HTTPException(422, 'This invitation requires camera consent. Contact your recruiter for an alternative.')
            invitation = self._row(db, req.session_id)
            invited_email = getattr(invitation, "email", None)
            read_configuration = getattr(self.repository, 'job_configuration', None)
            configuration = read_configuration(db, req.session_id) if read_configuration else None
            read_questions = getattr(self.repository, "recent_candidate_questions", None)
            previous_questions = read_questions(
                db, req.session_id, getattr(invitation, "recruiter_id", None), invited_email, role,
            ) if self.vary_questions and read_questions else []
            db.rollback()
            if invited_email and invited_email.strip().casefold() != req.email.strip().casefold():
                raise HTTPException(403, "The email must match the invitation.")

            try:
                state = self.graph.invoke({
                    "phase": "START", "session_id": req.session_id, "resume_text": req.resume_text,
                    "job_description": job_description, "interview_role": role,
                    "turns": {}, "follow_up_count": 0,
                    **({'job_configuration': configuration} if configuration else {}),
                    **({"question_variety_history": previous_questions} if previous_questions else {}),
                })
            except Exception as exc:
                raise HTTPException(503, "Interview setup failed. You can retry this link.") from exc

            turn = new_turn(state["current_question"], state["target_competency"],
                            rubric=state.pop("question_rubric", None),
                            rubric_status=state.pop("question_rubric_status", None),
                            grounding=state.pop("question_grounding", None))
            started_at = datetime.now(timezone.utc)
            duration = configuration['duration_minutes'] * 60 if configuration else INTERVIEW_DURATION_SECONDS
            expires_at = started_at + timedelta(seconds=duration)
            if configuration:
                state['job_configuration'] = configuration
            response = {**self._question_response(req.session_id, turn), **self._clock(expires_at),
                        "proctor_consent": consent}
            state.update(turns={turn["turn_id"]: turn}, active_turn_id=turn["turn_id"],
                         responses={}, pending_attempt=None, status="IN_PROGRESS",
                         start_key=start_key, proctor_consent=consent)
            row = self._row(db, req.session_id)
            row.name = req.name
            row.resume_text = req.resume_text
            row.is_used = True
            row.status = "IN_PROGRESS"
            self.repository.save(db, claim, state, started_at=started_at, expires_at=expires_at)
            return response

    @staticmethod
    def _terminal(reason=None):
        return {"status": "terminated", "reason": reason, "message": "Interview complete."}

    @timed("report_finalization")
    def _finalize(self, row, state, reason):
        transcript = []
        primary_scores = {}
        turns = state["turns"]
        attempt = state["pending_attempt"]
        if attempt is not None:
            staged = assessed_turn(attempt)
            turns = {**turns, staged["turn_id"]: staged}
        for turn in sorted(turns.values(), key=lambda item: item["position"]):
            entry = dict(turn)
            if state.get("evaluator_version"):
                entry.update(interview_evaluator_mode=state["evaluator_mode"],
                             interview_evaluator_version=state["evaluator_version"])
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
        state.update(turns=turns, status="TERMINATED", terminal_reason=reason, pending_attempt=None)
        response = self._terminal(reason)
        if attempt is not None:
            response["answered_turn_id"] = staged["turn_id"]
            if attempt["key"][0] == "audio":
                response["transcript"] = staged["answer"]
            state["responses"] = {**state["responses"], staged["turn_id"]: {
                "key": attempt["key"], "response": response,
            }}
        return response

    def event(self, session_id, event, db, *, wait_seconds=None):
        with self._claim(db, session_id, wait_seconds=wait_seconds) as claim:
            if claim is None or claim.state is None:
                return self._without_snapshot(db, session_id)
            state = claim.state
            if state["status"] == "TERMINATED":
                return self._terminal(state["terminal_reason"])
            if event == "timeout" and claim.expires_at > datetime.now(timezone.utc):
                raise HTTPException(409, {"code": "deadline_not_reached", **self._clock(claim.expires_at)})
            row = self._row(db, session_id)
            integrity_flags = {"tab_switch": "TAB_SWITCH", "left_fullscreen": "LEFT_FULLSCREEN",
                               "multiple_faces_client": "MULTIPLE_FACES_CLIENT",
                               "head_turned_client": "SUSTAINED_HEAD_TURN_CLIENT"}
            if event in integrity_flags:
                if not self.strict_proctoring(session_id, state):
                    raise HTTPException(422, "Browser enforcement is only available for proctored voice interviews.")
                flag = integrity_flags[event]
                row.proctor_flags = list(dict.fromkeys([flag, *(row.proctor_flags or [])]))[:32]
            response = self._finalize(row, state, event)
            self.repository.save(db, claim, state)
            return response

    def expire_due(self, db):
        for session_id in self.repository.due_sessions(db):
            try:
                self.event(session_id, "timeout", db, wait_seconds=0)
            except HTTPException as exc:
                if exc.status_code != 503:
                    raise

    def monitoring_allowed(self, session_id, db):
        require_invitation_proof(session_id)
        snapshot = self.repository.read(db, session_id)
        return bool(snapshot and snapshot.state and snapshot.state["status"] == "IN_PROGRESS"
                    and snapshot.expires_at > datetime.now(timezone.utc)
                    and snapshot.state.get("proctor_consent"))

    def stop_monitoring(self, session_id, db):
        with self._claim(db, session_id) as claim:
            if claim is None or not claim.state:
                raise HTTPException(404, "Active interview not found.")
            if claim.state.get("proctor_consent"):
                self.repository.save(db, claim, {**claim.state, "proctor_consent": False})
            return {"status": "success"}

    def strict_proctoring(self, session_id, state):
        return self.voice_policy and self.voice_policy.requires_devices(session_id) and state.get("proctor_consent")

    def proctor(self, session_id, penalty, flags, db, *, camera_frame=False, local_face_absent=False):
        # Camera findings are separate from scores. Only server-analyzed frames
        # can trigger the repeated-face rule on an opted-in voice interview.
        with self._claim(db, session_id) as claim:
            if claim is None or not claim.state:
                return {"status": "ignored"}
            state = claim.state
            if state["status"] == "TERMINATED":
                return self._terminal(state["terminal_reason"])
            if claim.expires_at <= datetime.now(timezone.utc):
                response = self._finalize(self._row(db, session_id), state, "timeout")
                self.repository.save(db, claim, state)
                return response
            if not state.get("proctor_consent"):
                return {"status": "ignored"}
            missing_seconds = 0
            if camera_frame and self.strict_proctoring(session_id, state):
                now = datetime.now(timezone.utc).timestamp()
                last_absent = state.get("face_absent_last_at", 0)
                if local_face_absent and "NO_FACE_OBSERVED" in flags:
                    since = state["face_absent_since"] if 0 <= now - last_absent <= 5 else now
                    state = {**state, "face_absent_since": since, "face_absent_last_at": now}
                    missing_seconds = int(now - since)
                    if missing_seconds >= 12:
                        row = self._row(db, session_id)
                        row.proctor_flags = list(dict.fromkeys(["FACE_OUT_OF_FRAME", *(row.proctor_flags or [])]))[:32]
                        response = self._finalize(row, state, "face_out_of_frame")
                        self.repository.save(db, claim, state)
                        return response
                elif last_absent:
                    state = {**state, "face_absent_since": 0, "face_absent_last_at": 0}
                count = state.get("multiple_face_frames", 0)
                if "MULTIPLE_FACES_OBSERVED" in flags:
                    last = state.get("multiple_face_observed_at", 0)
                    if now - last >= 3:
                        count = count + 1 if now - last <= 12 else 1
                        state = {**state, "multiple_face_frames": count, "multiple_face_observed_at": now}
                elif count:
                    count = 0
                    state = {**state, "multiple_face_frames": 0, "multiple_face_observed_at": 0}
                if count >= 3:
                    row = self._row(db, session_id)
                    row.proctor_flags = list(dict.fromkeys(["MULTIPLE_FACES_OBSERVED", *(row.proctor_flags or [])]))[:32]
                    response = self._finalize(row, state, "multiple_faces")
                    self.repository.save(db, claim, state)
                    return response
            if not flags:
                if camera_frame:
                    if state is not claim.state:
                        self.repository.save(db, claim, state)
                    return {"status": "success", "observations": []}
                return {"status": "ignored"}
            result = self._save_proctor_flags(db, claim, session_id, state, flags)
            return {**result, "observations": flags, "camera_missing_seconds": missing_seconds} if camera_frame else result

    def _save_proctor_flags(self, db, claim, session_id, state, flags):
        row = self._row(db, session_id)
        row.proctor_flags = list(dict.fromkeys([*(row.proctor_flags or []), *flags]))[:32]
        self.repository.save(db, claim, state)
        return {"status": "success"}

    def answer_text(self, session_id, turn_id, answer, db):
        answer = answer.strip()
        if answer in LEGACY_TIMEOUTS and turn_id is None:
            return self.event(session_id, "timeout", db)
        if not answer or answer.startswith("[SYSTEM]"):
            raise HTTPException(422, "A candidate answer is required. Use the event endpoint for interview events.")
        fingerprint = hashlib.sha256(answer.encode()).hexdigest()
        return self._answer(session_id, turn_id, ["text", fingerprint], lambda: answer, db)

    def answer_audio(self, session_id, turn_id, audio, db):
        if getattr(audio, "size", None) is not None and audio.size > 16 * 1024 * 1024:
            raise HTTPException(413, "The recording exceeds 16 MB. Please use text or a shorter recording.")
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

        return self._answer(session_id, turn_id, ["audio", fingerprint], transcribe, db)

    def skip_silent_turn(self, session_id, turn_id, db):
        if not self.voice_policy or not self.voice_policy.requires_devices(session_id):
            raise HTTPException(422, "Skipping silent questions is only available in proctored voice interviews.")
        return self._answer(session_id, turn_id, ["no_speech"], None, db)

    def _answer(self, session_id, turn_id, key, read_answer, db):
        if not turn_id:
            raise HTTPException(422, "A turn ID is required.")
        with self._claim(db, session_id) as claim:
            if claim is None or claim.state is None:
                return self._without_snapshot(db, session_id)
            state = claim.state
            previous = state["responses"].get(turn_id)
            if previous:
                if key is not None and previous["key"] != key:
                    raise HTTPException(409, "This turn already has a different answer.")
                response = previous["response"]
                if response["status"] == "success" and "server_time" not in response:
                    return {**response, **self._clock(claim.expires_at)}
                return response
            if state["status"] == "TERMINATED":
                return self._terminal(state["terminal_reason"])
            if state["active_turn_id"] != turn_id:
                raise HTTPException(409, "The submitted turn is no longer active.")
            if claim.expires_at <= datetime.now(timezone.utc):
                response = self._finalize(self._row(db, session_id), state, "timeout")
                self.repository.save(db, claim, state)
                return response

            pending = state["pending_attempt"]
            if (pending is None and self.voice_policy and self.voice_policy.requires_devices(session_id)
                    and not state.get("proctor_consent")):
                raise HTTPException(422, "Camera consent is no longer active. Contact your recruiter for an alternative.")
            if key is None:
                if pending is None:
                    raise HTTPException(409, "There is no staged submission for this turn.")
                key = pending["key"]
            if pending and pending["key"] != key:
                raise HTTPException(409, "This turn has a pending answer. Retry the original submission.")
            try:
                if pending is None:
                    turn = state["turns"][turn_id]
                    if key[0] == "no_speech":
                        evaluation = {"status": "unscored", "reason": "no_speech", "requires_followup": False}
                    else:
                        answer = read_answer()
                        if not answer or answer.startswith("[SYSTEM]"):
                            raise HTTPException(422, "No candidate answer could be extracted.")
                        turn = {**turn, "answer": answer}
                        turns = {**state["turns"], turn_id: turn}
                        assessment = self.graph.invoke({**state, "turns": turns, "phase": "ASSESS"})
                        evaluation = assessment["last_evaluation"]
                    pending = {"key": key, "turn": turn, "evaluation": evaluation}
                    state = {**state, "pending_attempt": pending}
                    self.repository.save(db, claim, state)

                evaluation = pending["evaluation"]
                turn = assessed_turn(pending)
                turns = {**state["turns"], turn_id: turn}
                updated = (self.graph.invoke({**state, "turns": turns, "phase": "NEXT", "last_evaluation": evaluation})
                           if claim.expires_at > datetime.now(timezone.utc) else dict(state))
            except (HTTPException, InterviewLeaseConflict):
                raise
            except Exception as exc:
                if claim.expires_at <= datetime.now(timezone.utc):
                    response = self._finalize(self._row(db, session_id), state, "timeout")
                    self.repository.save(db, claim, state)
                    return response
                raise HTTPException(503, "This turn could not be processed. Retry the same turn.") from exc

            updated.update(turns=turns, pending_attempt=None, status="IN_PROGRESS",
                           proctor_consent=state.get("proctor_consent", False))
            if claim.expires_at <= datetime.now(timezone.utc):
                response = self._finalize(self._row(db, session_id), updated, "timeout")
            elif updated["route_token"] == "TERMINATE":
                response = self._finalize(self._row(db, session_id), updated, "completed")
            else:
                parent_id = turn_id if updated["route_token"] == "FOLLOW_UP" else None
                next_turn = new_turn(updated["current_question"], updated["target_competency"],
                                     parent_id, position=len(turns) + 1, rubric=updated.pop("question_rubric", None),
                                     rubric_status=updated.pop("question_rubric_status", None),
                                     grounding=updated.pop("question_grounding", None))
                turns[next_turn["turn_id"]] = next_turn
                updated["active_turn_id"] = next_turn["turn_id"]
                response = {**self._question_response(session_id, next_turn), **self._clock(claim.expires_at)}
            response.update(evaluation=evaluation, answered_turn_id=turn_id)
            if key[0] == "audio":
                response["transcript"] = turn["answer"]
            updated["responses"] = {**state["responses"], turn_id: {"key": key, "response": response}}
            self.repository.save(db, claim, updated)
            return response
