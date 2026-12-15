"""Local Playwright fixture. Runs the real FastAPI app with offline providers."""

import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from threading import Thread
from time import sleep
from types import SimpleNamespace
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dev.hirepilot import local_application, settings
from test_candidate_api_hardening import pdf


COMPETENCIES = ["Idempotency", "Transactions", "Recovery", "Isolation", "Observability"]


def completion(**request):
    from backend.agents import prompts
    from backend.agents.question_variety import VARIED_QUESTION_PROMPT

    messages = request["messages"]
    system = messages[0]["content"]
    if system in (prompts.CANDIDATE_PROFILING_PROMPT, prompts.JOB_PROFILING_PROMPT):
        if "Trigger fixture provider outage." in messages[1]["content"]:
            raise TimeoutError("Synthetic setup provider failure")
        body = "{}"
    elif system == prompts.RESUME_JD_MATCHING_PROMPT:
        body = "Synthetic software engineering interview."
    elif system == prompts.INTERVIEW_STRATEGY_PROMPT:
        body = json.dumps({"competencies": COMPETENCIES})
    elif system in (prompts.QUESTION_GENERATION_PROMPT, VARIED_QUESTION_PROMPT):
        context = json.loads(messages[1]["content"])
        if context["target_competency"] == "Recovery" and context["route"] == "FOLLOW_UP":
            raise TimeoutError("Synthetic provider failure")
        prefix = "Follow-up" if context["route"] == "FOLLOW_UP" else "Question"
        body = f"{prefix}: {context['target_competency']}?"
    elif system == prompts.RESPONSE_EVALUATION_PROMPT:
        answer = json.loads(messages[1]["content"])["answer"]
        if answer == "Synthetic slow answer.":
            sleep(5)
        body = json.dumps({
            "technical_correctness_rating": 8,
            "feedback": "Synthetic evaluator feedback.",
            "requires_followup": answer == "Request one follow-up.",
        })
    else:
        raise AssertionError("Unexpected fixture prompt")
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=body))])


async def audio(question):
    if "Observability" in question:
        raise TimeoutError("Synthetic playback failure")
    with NamedTemporaryFile(suffix=".wav", delete=False) as target:
        path = target.name
    with wave.open(path, "wb") as clip:
        clip.setnchannels(1)
        clip.setsampwidth(2)
        clip.setframerate(8000)
        clip.writeframes(b"\x00\x00" * 8000)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema")
    parser.add_argument("--cache-unavailable", action="store_true")
    parser.add_argument("--voice", action="store_true")
    parser.add_argument("--verify-email", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"phase8e_[a-f0-9]{32}", args.schema):
        parser.error("A unique Phase 8E test schema is required.")

    import os
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    import uvicorn

    values = settings()
    local_application(values)
    if args.verify_email:
        os.environ["HIREPILOT_EMAIL_VERIFICATION_SECRET"] = "a1" * 32
    if args.voice:
        os.environ["HIREPILOT_CANDIDATE_VOICE"] = "local"
        os.environ["HIREPILOT_INTERVIEW_COMPANY"] = "Synthetic HirePilot Studio"
    url = URL.create("postgresql+psycopg2", "hirepilot_test", values["HIREPILOT_TEST_PASSWORD"],
                     "127.0.0.1", 5433, "hirepilot_test")
    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'CREATE SCHEMA IF NOT EXISTS "{args.schema}"')
    finally:
        engine.dispose()
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    os.environ["PGOPTIONS"] = f"-c search_path={args.schema}"
    if args.cache_unavailable:
        os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"
    else:
        # Reserve a cache database for the browser fixture.
        os.environ["REDIS_URL"] = "redis://127.0.0.1:56379/1"

    from backend import main
    from backend.database import engine as app_engine

    main.dispatch_invitation_emails = lambda: None
    main.groq_client.chat.completions.create = completion
    main.stt_engine.groq_client.audio.transcriptions.create = lambda **_: "Synthetic spoken answer."
    main.tts_engine.generate_audio = audio
    main.proctor_vision.analyze_frame = lambda _: {"flags": [], "trust_penalty": 0}
    if args.voice:
        from functools import partial
        from dev.phase8f import disable_question_audio, offline_chat

        main.groq_client.chat.completions.create = partial(offline_chat, allow_custom_competencies=True)
        disable_question_audio(main)

    @main.app.get("/__fixture/resume.pdf", include_in_schema=False)
    def synthetic_pdf():
        return main.Response(pdf(with_text=True), media_type="application/pdf")

    main.app.router.routes.insert(0, main.app.router.routes.pop())
    server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=8185, access_log=False))

    def commands():
        for line in sys.stdin:
            command, _, token = line.strip().partition(" ")
            if command == "stop":
                break
            if re.fullmatch(r"[a-f0-9-]{36}", token) and command == "expire-invite":
                with app_engine.begin() as connection:
                    connection.exec_driver_sql(
                        "UPDATE candidate_sessions SET created_at=clock_timestamp()-interval '25 hours' "
                        "WHERE session_id=%s AND is_used=false", (token,))
            if re.fullmatch(r"[a-f0-9-]{36}", token) and command == "short-deadline":
                with app_engine.begin() as connection:
                    connection.exec_driver_sql(
                        "UPDATE interview_states SET expires_at=clock_timestamp()+interval '4 seconds' "
                        "WHERE session_id=%s", (token,))
        server.should_exit = True

    Thread(target=commands, daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
