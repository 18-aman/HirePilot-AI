"""Offline pilot adapters and a private, payload-free timing ledger."""

from collections import Counter, deque
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps
from importlib.metadata import version
import json
from math import isfinite
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock
from time import monotonic, perf_counter_ns
from types import SimpleNamespace
from uuid import uuid4
import wave
from xml.sax.saxutils import escape

from langchain_core.callbacks import BaseCallbackHandler

from backend.agents import prompts
from backend.agents.question_variety import VARIED_QUESTION_PROMPT, practice_questions
from backend.timing import measure, request_timing
from dev import phase8f_prompts


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "pilot-artifacts"
INPUT_RESERVATION_LIMIT = 60_000
COMPLETION_LIMIT = 1024
CHAT_REQUEST_LIMIT = 22
COMPLETION_RESERVATION_LIMIT = CHAT_REQUEST_LIMIT * COMPLETION_LIMIT
VOICE_LIMIT_SECONDS = 45
STAGE_LIMITS = {
    "resume_analysis": 1, "job_analysis": 1, "resume_job_matching": 1, "strategy_generation": 1,
    "question_generation": 6, "answer_evaluation": 12, "transcription": 1, "speech_synthesis": 6,
}
OPTIMIZED_COMPLETION_LIMIT = sum(
    cap * STAGE_LIMITS[stage] for stage, cap in phase8f_prompts.COMPLETION_CAPS.items()
)
PROMPT_STAGES = {
    prompts.CANDIDATE_PROFILING_PROMPT: "resume_analysis",
    prompts.JOB_PROFILING_PROMPT: "job_analysis",
    prompts.RESUME_JD_MATCHING_PROMPT: "resume_job_matching",
    prompts.INTERVIEW_STRATEGY_PROMPT: "strategy_generation",
    prompts.QUESTION_GENERATION_PROMPT: "question_generation",
    prompts.RESPONSE_EVALUATION_PROMPT: "answer_evaluation",
}
REQUEST_STAGES = {
    ("POST", "/interview/parse-resume"): "resume_upload",
    ("POST", "/interview/start"): "interview_initialization",
    ("POST", "/interview/answer"): "text_answer_submission",
    ("POST", "/interview/answer/audio"): "audio_answer_submission",
    ("POST", "/interview/resume-pending"): "pending_answer_recovery",
    ("POST", "/interview/event"): "interview_event",
}
QUESTION_AUDIO = re.compile(r"/session/[^/]+/audio/[^/]+")
USAGE_FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens", "queue_time",
                "prompt_time", "completion_time", "total_time")
COMPETENCIES = ["Python correctness", "ML validation", "Model metrics", "Reliable services", "Model monitoring"]
GRAPH_STAGES = {
    "profile_candidate": "resume_analysis",
    "profile_job": "job_analysis",
    "match_resume": "resume_job_matching",
    "generate_strategy": "strategy_generation",
    "generate_question": "question_generation",
    "evaluate_response": "answer_evaluation",
    "adaptive_routing": "follow_up_routing",
}
_wire_permit = ContextVar("phase8f_wire_permit", default=None)


class GraphTimings(BaseCallbackHandler):
    """Observe the compiled original graph without modifying its versioned source."""

    run_inline = True

    def __init__(self):
        self.lock = Lock()
        self.spans = {}

    def on_chain_start(self, serialized, inputs, *, run_id, name=None, **kwargs):
        if name in GRAPH_STAGES:
            span = measure(GRAPH_STAGES[name])
            span.__enter__()
            with self.lock:
                self.spans[run_id] = span

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        self._finish(run_id)

    def on_chain_error(self, error, *, run_id, **kwargs):
        self._finish(run_id, error)

    def _finish(self, run_id, error=None):
        with self.lock:
            span = self.spans.pop(run_id, None)
        if span is not None:
            span.__exit__(type(error) if error is not None else None, error, None)


class BudgetExhausted(RuntimeError):
    pass


class PilotBudget:
    """Conservative reservations count failed attempts and are shared by worker threads."""

    def __init__(self, *, minute_token_limit=None, minute_request_limit=30, clock=monotonic, optimized=False):
        self.lock = Lock()
        self.calls = Counter()
        self.outbound = Counter()
        self.input_reserved = 0
        self.completion_reserved = 0
        self.halted = False
        self.minute_token_limit = minute_token_limit
        self.minute_request_limit = minute_request_limit
        self.clock = clock
        self.minute = deque()
        self.wire_minute = deque()
        self.optimized = optimized
        self.completion_limit = OPTIMIZED_COMPLETION_LIMIT if optimized else COMPLETION_RESERVATION_LIMIT

    def completion_cap(self, stage):
        return phase8f_prompts.COMPLETION_CAPS[stage] if self.optimized else COMPLETION_LIMIT

    def _reserve_minute(self, window, units):
        if self.minute_token_limit is None:
            return
        now = self.clock()
        while window and window[0][0] <= now - 60:
            window.popleft()
        if (len(window) >= self.minute_request_limit or
                sum(reserved for _, reserved in window) + units > self.minute_token_limit):
            self.halted = True
            raise BudgetExhausted("Pilot minute reservation would exceed quota. Stop without holding the interview lease for pacing.")
        window.append((now, units))

    def reserve(self, stage, input_units=0):
        with self.lock:
            if (self.halted or stage not in STAGE_LIMITS or self.calls[stage] >= STAGE_LIMITS[stage]
                    or (self.optimized and stage == "speech_synthesis")):
                self.halted = True
                raise BudgetExhausted("Pilot request budget reached.")
            if type(input_units) is not int or input_units < 0 or self.input_reserved + input_units > INPUT_RESERVATION_LIMIT:
                self.halted = True
                raise BudgetExhausted("Pilot prompt reservation reached.")
            if stage in GRAPH_STAGES.values():
                cap = self.completion_cap(stage)
                if self.completion_reserved + cap > self.completion_limit:
                    self.halted = True
                    raise BudgetExhausted("Pilot completion reservation reached.")
                self._reserve_minute(self.minute, input_units + cap)
                self.completion_reserved += cap
            self.calls[stage] += 1
            self.input_reserved += input_units
            return self.calls[stage]

    def halt(self):
        with self.lock:
            self.halted = True

    def reserve_measured_voice(self, duration_seconds):
        """For a future approved adapter. Require a server-side media duration."""
        if (type(duration_seconds) not in (int, float) or not isfinite(duration_seconds)
                or not 0 < duration_seconds <= VOICE_LIMIT_SECONDS):
            self.halt()
            raise BudgetExhausted("Pilot recording duration is outside the approved envelope.")
        return self.reserve("transcription")

    @contextmanager
    def dispatch(self, stage, input_units=0, *, duration=None, audio_digest=None):
        if stage == "transcription":
            attempt = self.reserve_measured_voice(duration)
            operation = "transcription"
        else:
            if stage not in GRAPH_STAGES.values():
                self.halt()
                raise BudgetExhausted("Unexpected provider operation.")
            attempt = self.reserve(stage, input_units)
            operation = "chat"
        cap = self.completion_cap(stage) if operation == "chat" else None
        token = _wire_permit.set(_WirePermit(self, operation, input_units, cap, stage, attempt, audio_digest))
        try:
            yield attempt
        finally:
            _wire_permit.reset(token)

    def admit_wire(self, operation, input_units=None, completion_cap=None, audio_digest=None):
        permit = _wire_permit.get()
        with self.lock:
            if (self.halted or permit is None or permit.budget is not self
                    or permit.operation != operation or permit.consumed
                    or (operation == "chat" and
                        (input_units != permit.input_units or completion_cap != permit.completion_cap))
                    or (operation == "transcription" and
                        (permit.audio_digest is None or audio_digest != permit.audio_digest))
                    or self.outbound[operation] >= (CHAT_REQUEST_LIMIT if operation == "chat" else 1)):
                self.halted = True
                raise BudgetExhausted("Unreserved or repeated outbound provider request blocked.")
            if operation == "chat":
                self._reserve_minute(self.wire_minute, permit.input_units + permit.completion_cap)
            permit.consumed = True
            self.outbound[operation] += 1


@dataclass
class _WirePermit:
    budget: PilotBudget
    operation: str
    input_units: int
    completion_cap: int | None
    stage: str
    attempt: int
    audio_digest: bytes | None
    consumed: bool = False


def usage_metadata(result):
    usage = getattr(result, "usage", None)
    if usage is None:
        return {}
    fields = {}
    for key in USAGE_FIELDS:
        value = getattr(usage, key, None)
        if type(value) in (int, float) and isfinite(value):
            if key.endswith("_time"):
                fields[f"provider_{key}_ms"] = round(value * 1000, 3)
            else:
                fields[key] = value
    details = getattr(usage, "completion_tokens_details", None)
    reasoning = getattr(details, "reasoning_tokens", None)
    if type(reasoning) is int:
        fields["reasoning_tokens"] = reasoning
    return fields


def input_reservation(messages):
    # Byte-based reservation plus framing headroom, deliberately larger than a token estimate.
    return 256 + sum(32 + len(message["content"].encode("utf-8")) for message in messages)


def bounded_chat(delegate, budget):
    @wraps(delegate)
    def call(**kwargs):
        messages = kwargs["messages"]
        stage = PROMPT_STAGES.get(messages[0]["content"])
        if stage is None or kwargs.get("model") != "openai/gpt-oss-20b":
            budget.halt()
            raise BudgetExhausted("Unexpected pilot model or prompt.")
        if budget.optimized:
            messages = phase8f_prompts.optimized_messages(stage, messages)
            kwargs["messages"] = messages
        units = input_reservation(messages)
        cap = budget.completion_cap(stage)
        with measure("gpt_oss_request") as timing:
            timing.update(operation=stage, input_reservation=units, completion_cap=cap,
                          prompt_profile=phase8f_prompts.PROFILE_VERSION if budget.optimized else "original")
            kwargs["max_completion_tokens"] = cap
            started = perf_counter_ns()
            try:
                with budget.dispatch(stage, units) as attempt:
                    timing["attempt"] = attempt
                    result = delegate(**kwargs)
            except Exception as problem:
                status = getattr(problem, "status_code", None)
                if type(status) is int:
                    timing["provider_status"] = status
                timing["dispatch_wall_ms"] = (perf_counter_ns() - started) / 1_000_000
                if status in (401, 403, 429):
                    budget.halt()
                raise
            wall = (perf_counter_ns() - started) / 1_000_000
            timing["dispatch_wall_ms"] = wall
            timing.update(usage_metadata(result))
            choices = getattr(result, "choices", None)
            if budget.optimized and choices and getattr(choices[0], "finish_reason", None) == "length":
                budget.halt()
                raise BudgetExhausted("Optimized pilot output reached its cap. Stop before using incomplete evidence.")
            if any(timing.get(key, 0) > limit for key, limit in (
                ("prompt_tokens", units), ("completion_tokens", cap),
                ("total_tokens", units + cap),
            )):
                budget.halt()
                raise BudgetExhausted("Provider reported usage above the pilot reservation.")
            if "provider_total_time_ms" in timing:
                accounted = timing["provider_total_time_ms"] + timing.get("provider_queue_time_ms", 0)
                timing["unattributed_wall_ms"] = round(max(0, wall - accounted), 3)
            return result
    return call


OFFLINE_PROMPT_STAGES = {**PROMPT_STAGES, VARIED_QUESTION_PROMPT: "question_generation",
                         **{prompt: stage for stage, prompt in phase8f_prompts.PROMPTS.items()}}


def offline_chat(*, allow_custom_competencies=False, **kwargs):
    messages = kwargs["messages"]
    stage = OFFLINE_PROMPT_STAGES[messages[0]["content"]]
    if stage in ("resume_analysis", "job_analysis"):
        body = "{}"
    elif stage == "resume_job_matching":
        body = "Synthetic match for the AI/ML Engineer rehearsal."
    elif stage == "strategy_generation":
        body = json.dumps({"competencies": COMPETENCIES})
    elif stage == "question_generation":
        request = json.loads(messages[1]["content"])
        competency = request["target_competency"]
        if allow_custom_competencies and "question_variant" in request:
            options = practice_questions(competency)
            body = options[request["question_variant"] % len(options)]
        elif allow_custom_competencies and messages[0]["content"] == VARIED_QUESTION_PROMPT and request["route"] == "FOLLOW_UP":
            body = f"What would you change if your approach to {competency} failed the first test?"
        elif allow_custom_competencies and competency not in COMPETENCIES:
            body = (f"What trade-off would you consider when applying {competency}?"
                    if request["route"] == "FOLLOW_UP" else
                    f"How would you apply {competency} to a practical problem, and how would you validate the result?")
        elif request["route"] == "FOLLOW_UP":
            body = "What goes wrong if you fit a transformer using both train and test data?"
        else:
            question = dict(zip(COMPETENCIES, (
                "What is a safe Python pattern for optional mutable arguments?",
                "How would you split data to estimate performance on unseen customers?",
                "How would you select a metric and threshold for rare positive events?",
                "How would you make an inference job safe to retry?",
                "How would you detect and respond to model drift?",
            )))
            body = question[competency]
    else:
        answer = json.loads(messages[1]["content"])["answer"]
        partial = answer.lower().startswith("i would randomly split the rows")
        body = json.dumps({"technical_correctness_rating": 5 if partial else 8,
                           "feedback": "Synthetic rehearsal feedback.", "requires_followup": partial})
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=body))])


def attach_offline_providers(main, budget):
    main.groq_client.chat.completions.create = bounded_chat(offline_chat, budget)
    main.interview_nodes.interview_graph = main.interview_nodes.interview_graph.with_config(callbacks=[GraphTimings()])

    def transcription(**payload):
        if budget.optimized:
            return "I would fit preprocessing on the training folds to avoid leaking information from the test set."
        with measure("whisper_transcription") as timing:
            timing["uploaded_bytes"] = len(payload["file"][1])
            timing["attempt"] = budget.reserve("transcription")
            # A fabricated transcript to exercise downstream handling, never an accuracy measurement.
            return "I would fit preprocessing on the training folds to avoid leaking information from the test set."

    async def speech(text, **_):
        with measure("edge_tts_synthesis") as timing:
            # XML escaping is conservatively capped below the installed SDK's chunk size.
            if len(escape(text).encode("utf-8")) > 1024 or version("edge-tts") != "7.4.2":
                budget.halt()
                raise BudgetExhausted("Pilot speech chunk or SDK constraint exceeded.")
            timing["attempt"] = budget.reserve("speech_synthesis")
            with NamedTemporaryFile(suffix=".wav", delete=False) as target:
                path = target.name
            with wave.open(path, "wb") as clip:
                clip.setnchannels(1)
                clip.setsampwidth(2)
                clip.setframerate(8000)
                clip.writeframes(b"\x00\x00" * 8000)
            return path

    if budget.optimized:
        from dev.phase8f_transport import bounded_whisper

        main.stt_engine.groq_client.audio.transcriptions.create = bounded_whisper(transcription, budget)
    else:
        main.stt_engine.groq_client.audio.transcriptions.create = transcription
    main.tts_engine.generate_audio = speech
    main.dispatch_invitation_emails = lambda: None
    if budget.optimized:
        disable_question_audio(main)


def disable_question_audio(main):
    workflow = main.interview_workflow
    original_response = workflow._question_response

    def text_question(session_id, current_turn):
        return {**original_response(session_id, current_turn), "audio_url": ""}

    def disabled_audio(*args, **kwargs):
        raise RuntimeError("Question synthesis is disabled for the text-only pilot.")

    workflow._question_response = text_question
    workflow.audio.render = disabled_audio
    main.tts_engine.generate_audio = disabled_audio


class TimingMiddleware:
    def __init__(self, app, emit):
        self.app = app
        self.emit = emit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        stage = REQUEST_STAGES.get((scope["method"], scope["path"]))
        if stage is None and scope["method"] == "GET" and QUESTION_AUDIO.fullmatch(scope["path"]):
            stage = "question_audio"
        if stage is None:
            return await self.app(scope, receive, send)

        request_id = uuid4().hex
        receive_wait_ns = 0
        received_bytes = 0
        response_status = 0

        async def read():
            nonlocal receive_wait_ns, received_bytes
            started = perf_counter_ns()
            event = await receive()
            receive_wait_ns += perf_counter_ns() - started
            received_bytes += len(event.get("body", b""))
            return event

        async def write(event):
            nonlocal response_status
            if event["type"] == "http.response.start":
                response_status = event["status"]
                headers = [(name, value) for name, value in event.get("headers", []) if name != b"server-timing"]
                headers.append((b"server-timing", f'pilot;desc="{request_id}"'.encode("ascii")))
                event = {**event, "headers": headers}
            await send(event)

        with request_timing(self.emit, request_id), measure(stage) as timing:
            try:
                await self.app(scope, read, write)
            finally:
                timing.update(http_status=response_status, request_body_bytes=received_bytes,
                              receive_wait_ms=receive_wait_ns / 1_000_000)


def serve_rehearsal(*, optimized=False):
    os.environ["HIREPILOT_QUESTION_VARIETY"] = "off"
    from backend import main

    attach_offline_providers(main, PilotBudget(optimized=optimized))
    serve_metered(main.app, mode="offline")


def serve_metered(app, *, mode):
    import uvicorn

    ARTIFACTS.mkdir(exist_ok=True)
    ledger = ARTIFACTS / (f"{mode}-{uuid4().hex}.jsonl")
    lock = Lock()
    with ledger.open("x", encoding="utf-8") as output:
        def emit(event):
            with lock:
                output.write(json.dumps({"mode": mode, **event}, allow_nan=False) + "\n")
                output.flush()

        print(f"Pilot timing ledger: {ledger.relative_to(ROOT)}", flush=True)
        uvicorn.run(TimingMiddleware(app, emit), host="127.0.0.1", port=8000, access_log=False)


def create_resume_pdf():
    from PyPDF2 import PdfWriter
    from PyPDF2.generic import DecodedStreamObject, DictionaryObject, NameObject
    from textwrap import wrap

    source = ROOT / "docs" / "phase8f-synthetic-resume.txt"
    writer = PdfWriter()
    writer.add_blank_page(612, 792)
    page = writer.pages[0]
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): DictionaryObject({
                NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }),
        }),
    })
    lines = ["BT /F1 11 Tf 48 740 Td 15 TL"]
    for paragraph in source.read_text(encoding="ascii").splitlines():
        for text in wrap(paragraph, 88) or [""]:
            escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            lines.append(f"({escaped}) Tj T*")
    stream = DecodedStreamObject()
    stream.set_data(("\n".join(lines) + "\nET").encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    ARTIFACTS.mkdir(exist_ok=True)
    destination = ARTIFACTS / "phase8f-synthetic-resume.pdf"
    with destination.open("wb") as output:
        writer.write(output)
    print(destination.relative_to(ROOT))
