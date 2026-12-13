"""Transport guard for a future approved run. The launcher never wires this to live providers."""

from dataclasses import dataclass
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from functools import wraps
from hashlib import sha256
import json

import httpx
from groq import Groq
from fastapi import HTTPException

from dev.phase8f import (
    BudgetExhausted, CHAT_REQUEST_LIMIT, COMPLETION_LIMIT, INPUT_RESERVATION_LIMIT, VOICE_LIMIT_SECONDS,
    ROOT, GraphTimings, bounded_chat, disable_question_audio, input_reservation,
)
from dev.phase8f_audio import AudioRejected, decode_recording
from dev.phase8f_ledger import DurablePilotBudget, pilot_session
from dev.phase8f_prompts import PILOT_EMAIL, PILOT_NAME
from backend.timing import measure


PATHS = {
    "/openai/v1/chat/completions": "chat",
    "/openai/v1/audio/transcriptions": "transcription",
}


@dataclass(frozen=True)
class DailyHeadroom:
    chat_requests: int
    chat_tokens: int
    whisper_requests: int
    whisper_day_seconds: int
    whisper_hour_seconds: int
    valid_until: datetime
    # Set only from an account-wide preflight. Zero and False are deliberately offline defaults.
    chat_minute_requests: int = 0
    chat_minute_tokens: int = 0
    whisper_minute_requests: int = 0
    free_combined_tpm_verified: bool = False

    def verify(self, budget, *, halt=True):
        quantities = (self.chat_requests, self.chat_tokens, self.whisper_requests,
                      self.whisper_day_seconds, self.whisper_hour_seconds)
        if (any(type(value) is not int for value in quantities) or self.valid_until.tzinfo is None
                or self.valid_until <= datetime.now(timezone.utc)
                or self.chat_requests < CHAT_REQUEST_LIMIT
                or self.chat_tokens < INPUT_RESERVATION_LIMIT + budget.completion_limit
                or self.whisper_requests < 1
                or min(self.whisper_day_seconds, self.whisper_hour_seconds) < VOICE_LIMIT_SECONDS):
            if halt:
                budget.halt()
            raise BudgetExhausted("Verified daily or audio quota headroom is insufficient or expired.")

    def verify_live(self, budget, *, halt=True):
        self.verify(budget, halt=halt)
        limits = (self.chat_minute_requests, self.chat_minute_tokens, self.whisper_minute_requests)
        if (self.free_combined_tpm_verified is not True or any(type(value) is not int for value in limits)
                or self.chat_minute_requests < budget.minute_request_limit
                or self.chat_minute_tokens < budget.minute_token_limit or self.whisper_minute_requests < 1):
            if halt:
                budget.halt()
            raise BudgetExhausted('Verified Free-plan minute headroom is insufficient.')


class BudgetedTransport(httpx.BaseTransport):
    def __init__(self, budget, next_transport, headroom=None):
        self.budget = budget
        self.next_transport = next_transport
        self.headroom = headroom

    def handle_request(self, request):
        if self.headroom is not None:
            if isinstance(self.budget, DurablePilotBudget):
                self.headroom.verify_live(self.budget)
            else:
                self.headroom.verify(self.budget)
        url = request.url
        operation = PATHS.get(url.path)
        if (operation is None or request.method != "POST" or url.scheme != "https"
                or url.host != "api.groq.com" or url.port not in (None, 443) or url.query or url.userinfo):
            self.budget.halt()
            raise BudgetExhausted("Unexpected outbound provider destination blocked.")
        units = None
        if operation == "chat":
            try:
                payload = json.loads(request.read())
                if (payload["model"] != "openai/gpt-oss-20b" or
                        type(payload["max_completion_tokens"]) is not int or
                        not 0 < payload["max_completion_tokens"] <= COMPLETION_LIMIT or
                        payload.get("stream") or payload.get("n", 1) != 1):
                    raise ValueError
                units = input_reservation(payload["messages"])
            except (KeyError, ValueError, TypeError, AttributeError):
                self.budget.halt()
                raise BudgetExhausted("Unapproved outbound chat payload blocked.") from None
        if operation == "chat":
            self.budget.admit_wire(operation, units, payload["max_completion_tokens"])
        else:
            message = BytesParser(policy=policy.default).parsebytes(
                b'Content-Type: ' + request.headers["content-type"].encode('ascii') + b'\r\n\r\n' + request.read()
            )
            parts = list(message.iter_parts())
            models = [part.get_payload(decode=True) for part in parts
                      if part.get_param('name', header='content-disposition') == 'model']
            files = [part for part in parts if part.get_param('name', header='content-disposition') == 'file']
            if (message.defects or models != [b'whisper-large-v3'] or len(files) != 1
                    or files[0].get_filename() != 'pilot.wav' or files[0].get_content_type() != 'audio/wav'):
                self.budget.halt()
                raise BudgetExhausted('Unapproved outbound transcription payload blocked.')
            self.budget.admit_wire(operation, audio_digest=sha256(files[0].get_payload(decode=True)).digest())
        return self.next_transport.handle_request(request)

    def close(self):
        self.next_transport.close()


def guarded_groq(api_key, budget, *, transport=None, headroom=None):
    if budget.minute_token_limit is None or not 0 < budget.minute_token_limit <= 8000:
        raise ValueError("A verified per-minute token limit is required.")
    if transport is None and headroom is None:
        raise ValueError("Verified daily and audio quota headroom is required for a network transport.")
    if transport is None and not isinstance(budget, DurablePilotBudget):
        raise ValueError("The network transport requires durable pilot admission.")
    if transport is None and budget.engine.url.database != 'hirepilot_dev':
        raise ValueError("The network transport requires the isolated development database.")
    if headroom is not None:
        if isinstance(budget, DurablePilotBudget):
            headroom.verify_live(budget)
        else:
            headroom.verify(budget)
    wire = transport if transport is not None else httpx.HTTPTransport(retries=0, trust_env=False)
    client = httpx.Client(transport=BudgetedTransport(budget, wire, headroom), follow_redirects=False, trust_env=False)
    return Groq(api_key=api_key, base_url="https://api.groq.com", max_retries=0,
                timeout=30, http_client=client)


def bounded_whisper(delegate, budget):
    def call(**payload):
        if payload.get("model") != "whisper-large-v3":
            budget.halt()
            raise BudgetExhausted("Unexpected pilot speech model.")
        try:
            encoded = payload["file"][1]
        except (KeyError, IndexError, TypeError):
            raise BudgetExhausted("The uploaded recording duration could not be verified.") from None
        with measure('audio_validation'):
            audio, duration = decode_recording(encoded)
        with measure('whisper_transcription') as timing:
            timing['decoded_duration_seconds'] = duration
            with budget.dispatch("transcription", duration=duration, audio_digest=sha256(audio).digest()) as attempt:
                timing['attempt'] = attempt
                try:
                    return delegate(model="whisper-large-v3", file=("pilot.wav", audio, "audio/wav"),
                                    response_format="text")
                except Exception as error:
                    status = getattr(error, 'status_code', None)
                    if type(status) is int:
                        timing['provider_status'] = status
                    if status in (401, 403, 429):
                        budget.halt()
                    raise
    return call


def bind_text_pilot(main, budget, client):
    """Install scoped adapters only on the explicitly activated pilot app."""
    if not isinstance(budget, DurablePilotBudget):
        raise ValueError('A durable pilot budget is required.')
    workflow = main.interview_workflow
    expected_resume = (ROOT / 'docs' / 'phase8f-synthetic-resume.txt').read_text(encoding='ascii').split()

    def scoped(method, session_id_of):
        @wraps(method)
        def call(first, *args, **kwargs):
            session_id = session_id_of(first)
            if session_id != budget.identity['session']:
                raise HTTPException(404, 'Session not found')
            with pilot_session(session_id):
                return method(first, *args, **kwargs)
        return call

    start = workflow.start

    def start_synthetic(request, db):
        if (request.resume_text.split() != expected_resume or request.name.strip() != PILOT_NAME
                or request.email.strip() != PILOT_EMAIL):
            raise HTTPException(422, 'Use the reviewed synthetic résumé and candidate identity.')
        return start(request, db)

    workflow.start = scoped(start_synthetic, lambda request: request.session_id)
    for name in ('answer_text', 'answer_audio', 'resume_pending'):
        setattr(workflow, name, scoped(getattr(workflow, name), lambda session_id: session_id))
    main.groq_client.chat.completions.create = bounded_chat(client.chat.completions.create, budget)
    transcribe = bounded_whisper(client.audio.transcriptions.create, budget)

    def candidate_transcription(**payload):
        try:
            return transcribe(**payload)
        except AudioRejected as error:
            raise HTTPException(422, str(error)) from None

    main.stt_engine.groq_client.audio.transcriptions.create = candidate_transcription
    main.interview_nodes.interview_graph = main.interview_nodes.interview_graph.with_config(callbacks=[GraphTimings()])
    main.dispatch_invitation_emails = lambda: None
    disable_question_audio(main)
