import asyncio
from datetime import datetime, timedelta, timezone
import json

import aiohttp
import edge_tts
import httpx
import pytest
from groq import APIConnectionError, APIStatusError

from backend.agents import prompts
from dev.phase8f import (
    BudgetExhausted, COMPLETION_LIMIT, COMPLETION_RESERVATION_LIMIT, PilotBudget, bounded_chat, input_reservation,
)
from dev.phase8f_transport import DailyHeadroom, bounded_whisper, guarded_groq
from test_phase8f_audio import silent_wav


QUESTION = [{"role": "system", "content": prompts.QUESTION_GENERATION_PROMPT}]
ASSESSMENT = [{"role": "system", "content": prompts.RESPONSE_EVALUATION_PROMPT}]
MODEL = "openai/gpt-oss-20b"


def completion_response():
    return httpx.Response(200, json={
        "id": "synthetic", "model": MODEL, "object": "chat.completion", "created": 0,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "{}"}, "finish_reason": "stop"}],
    })


def test_sdk_retry_and_unauthorized_direct_call_cannot_reach_underlying_transport():
    def reject(_):
        attempted.append(1)
        return httpx.Response(500, headers={"Retry-After": "0.01"}, json={"error": {"message": "fixture"}})

    attempted = []
    budget = PilotBudget(minute_token_limit=8000)
    with guarded_groq("synthetic", budget, transport=httpx.MockTransport(reject)) as groq:
        assert groq.max_retries == 0
        overridden = groq.with_options(max_retries=2)
        call = bounded_chat(overridden.chat.completions.create, budget)
        with pytest.raises(APIConnectionError):
            call(model=MODEL, messages=ASSESSMENT)
        with pytest.raises(APIConnectionError):
            groq.chat.completions.create(model=MODEL, messages=QUESTION, max_completion_tokens=COMPLETION_LIMIT)
    assert attempted == [1]
    assert budget.outbound["chat"] == 1 and budget.completion_reserved == COMPLETION_LIMIT
    assert budget.halted


def test_redirects_and_connection_errors_do_not_retry():
    for outcome in (307, None):
        calls = []
        budget = PilotBudget(minute_token_limit=8000)

        def dispatch(request):
            calls.append(request.url.path)
            if outcome is None:
                raise httpx.ConnectError("synthetic", request=request)
            return httpx.Response(307, headers={"location": "https://api.groq.com/openai/v1/chat/completions"})

        with guarded_groq("synthetic", budget, transport=httpx.MockTransport(dispatch)) as groq:
            with pytest.raises((APIConnectionError, APIStatusError)):
                bounded_chat(groq.chat.completions.create, budget)(model=MODEL, messages=QUESTION)
        assert calls == ["/openai/v1/chat/completions"]


def test_rolling_window_reserves_full_completion_and_unknown_usage():
    clock = [0]
    input_units = input_reservation(QUESTION)
    per_call = input_units + COMPLETION_LIMIT
    budget = PilotBudget(minute_token_limit=per_call * 2, clock=lambda: clock[0])
    observed = []

    def dispatch(request):
        observed.append(request.url.path)
        return completion_response()

    with guarded_groq("synthetic", budget, transport=httpx.MockTransport(dispatch)) as groq:
        call = bounded_chat(groq.chat.completions.create, budget)
        for timestamp in (0, 0, 60, 60):
            clock[0] = timestamp
            call(model=MODEL, messages=QUESTION)
        with pytest.raises(BudgetExhausted, match="minute reservation"):
            call(model=MODEL, messages=QUESTION)
    assert len(observed) == 4 and budget.outbound["chat"] == 4
    assert budget.completion_reserved == 4 * COMPLETION_LIMIT and budget.input_reserved == 4 * input_units


def test_completion_ceiling_and_whisper_duration_precede_dispatch():
    budget = PilotBudget(minute_token_limit=8000)
    budget.completion_reserved = COMPLETION_RESERVATION_LIMIT
    with pytest.raises(BudgetExhausted, match="completion reservation"):
        bounded_chat(lambda **_: pytest.fail("excess completion dispatched"), budget)(model=MODEL, messages=QUESTION)
    sent = []
    budget = PilotBudget(minute_token_limit=8000)
    with guarded_groq("synthetic", budget, transport=httpx.MockTransport(
        lambda request: sent.append(request.url.path) or httpx.Response(200, text="fixture transcript")
    )) as groq:
        call = bounded_whisper(groq.audio.transcriptions.create, budget)
        payload = {"file": ("synthetic.wav", silent_wav(45)), "model": "whisper-large-v3", "response_format": "text"}
        assert call(**payload) == "fixture transcript"
        with pytest.raises(BudgetExhausted):
            call(**payload)
    assert sent == ["/openai/v1/audio/transcriptions"]
    assert budget.outbound["transcription"] == 1


@pytest.mark.parametrize(("early_retries", "attempts"), [(0, 2), (2, 4)])
def test_installed_edge_sdk_can_retry_403_even_with_zero_early_close_retries(monkeypatch, early_retries, attempts):
    from edge_tts import communicate

    calls = []

    async def inner_stream(_):
        calls.append(1)
        if len(calls) == 1:
            raise aiohttp.ClientResponseError(None, (), status=403)
        if len(calls) <= early_retries + 1:
            raise communicate.ConnectionClosedBeforeAudio("synthetic")
        yield {"type": "audio", "data": b"fixture"}

    async def no_sleep(_):
        pass

    monkeypatch.setattr(edge_tts.Communicate, "_Communicate__stream", inner_stream)
    monkeypatch.setattr(communicate.DRM, "handle_client_response_error", lambda _: None)
    monkeypatch.setattr(communicate.asyncio, "sleep", no_sleep)

    async def run():
        return [chunk async for chunk in edge_tts.Communicate("Synthetic", max_retries=early_retries).stream()]

    assert asyncio.run(run()) == [{"type": "audio", "data": b"fixture"}]
    assert len(calls) == attempts


def test_text_profile_wire_checks_the_exact_reserved_task_cap():
    captured = []
    budget = PilotBudget(optimized=True, minute_token_limit=8000)
    question = [*QUESTION, {"role": "user", "content": json.dumps({
        "route": "START", "job_description": "Fixture", "history": [],
        "previous_answer": None, "previous_competency": None, "follow_up_reason": None,
    })}]

    def dispatch(request):
        captured.append(json.loads(request.read())["max_completion_tokens"])
        return completion_response()

    with guarded_groq("synthetic", budget, transport=httpx.MockTransport(dispatch)) as groq:
        delegate = groq.chat.completions.create
        bounded_chat(delegate, budget)(model=MODEL, messages=question)

        def inflate(**body):
            body["max_completion_tokens"] = COMPLETION_LIMIT
            return delegate(**body)

        with pytest.raises(APIConnectionError):
            bounded_chat(inflate, budget)(model=MODEL, messages=question)
    assert captured == [384] and budget.outbound["chat"] == 1 and budget.halted


def test_daily_headroom_is_required_separately_from_minute_admission():
    budget = PilotBudget(optimized=True, minute_token_limit=8000)
    with pytest.raises(ValueError, match="daily and audio"):
        guarded_groq("synthetic", budget)
    insufficient = DailyHeadroom(22, 68_895, 1, 45, 45, datetime.now(timezone.utc) + timedelta(hours=1))
    with pytest.raises(BudgetExhausted, match="daily or audio"):
        guarded_groq("synthetic", budget, headroom=insufficient,
                     transport=httpx.MockTransport(lambda _: pytest.fail("quota check reached wire")))
    with pytest.raises(ValueError, match="durable pilot admission"):
        guarded_groq("synthetic", PilotBudget(optimized=True, minute_token_limit=8000), headroom=insufficient)


def test_live_launcher_stays_offline_without_valid_quota_evidence(tmp_path):
    from dev.phase8f_activation import launch

    snapshot = tmp_path / 'quota.json'
    for contents in ('{}', '{"valid_until": [], "chat_requests": 22}'):
        snapshot.write_text(contents, encoding='utf-8')
        with pytest.raises(SystemExit, match='verified quota snapshot'):
            launch(snapshot)


def test_daily_capacity_alone_cannot_authorize_without_verified_free_minute_limits():
    quota = DailyHeadroom(22, 68896, 1, 45, 45, datetime.now(timezone.utc) + timedelta(hours=1))
    budget = PilotBudget(optimized=True, minute_token_limit=8000)
    with pytest.raises(BudgetExhausted, match='minute headroom'):
        quota.verify_live(budget, halt=False)
    assert not budget.halted
    assert not budget.outbound
