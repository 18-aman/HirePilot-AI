"""Explicit entry points for the isolated HirePilot Docker development project."""

import argparse
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env.hirepilot-dev"
REDIS_URL = "redis://127.0.0.1:56379/0"
SECRET_KEYS = ("POSTGRES_PASSWORD", "HIREPILOT_DEV_PASSWORD", "HIREPILOT_TEST_PASSWORD", "JWT_SECRET")


def database_url(password):
    return f"postgresql+psycopg2://hirepilot_dev:{password}@127.0.0.1:5433/hirepilot_dev"


def configure():
    values = {key: secrets.token_hex(32) for key in SECRET_KEYS}
    values.update(DATABASE_URL=database_url(values["HIREPILOT_DEV_PASSWORD"]), REDIS_URL=REDIS_URL)
    try:
        with ENV_FILE.open("x", encoding="ascii", newline="\n") as target:
            target.writelines(f"{key}={value}\n" for key, value in values.items())
    except FileExistsError:
        settings()
        print("Using existing .env.hirepilot-dev.")
    else:
        print("Created .env.hirepilot-dev.")


def settings():
    try:
        lines = ENV_FILE.read_text(encoding="ascii").splitlines()
        values = dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))
        valid = (
            set(values) == {*SECRET_KEYS, "DATABASE_URL", "REDIS_URL"}
            and len([line for line in lines if line and not line.startswith("#")]) == len(values)
            and all(re.fullmatch("[0-9a-f]{64}", values[key]) for key in SECRET_KEYS)
            and values["DATABASE_URL"] == database_url(values["HIREPILOT_DEV_PASSWORD"])
            and values["REDIS_URL"] == REDIS_URL
        )
    except (OSError, ValueError, KeyError):
        valid = False
    if not valid:
        raise SystemExit("Invalid isolated development settings. Use 'configure' and confirm the loopback endpoints.")
    return values


def test_database(values, pytest_args):
    env = {
        key: value for key, value in os.environ.items()
        if not key.upper().startswith(("HIREPILOT_", "PG"))
    }
    env.update(
        HIREPILOT_TEST_POSTGRES_PORT="5433",
        HIREPILOT_TEST_REDIS_PORT="56379",
        PGPASSWORD=values["HIREPILOT_TEST_PASSWORD"],
        JWT_SECRET=secrets.token_hex(32),
        DATABASE_URL=values["DATABASE_URL"],
        REDIS_URL=REDIS_URL,
        GROQ_API_KEY="offline-hirepilot-test",
        GROQ_BASE_URL="http://127.0.0.1:1/openai/v1",
        RESEND_API_KEY="",
        PYTHON_DOTENV_DISABLED="1",
        LANGSMITH_TRACING="false",
        LANGCHAIN_TRACING_V2="false",
    )
    with tempfile.TemporaryDirectory(prefix=".hirepilot-test-", dir=ROOT) as temporary:
        env.update(TEMP=temporary, TMP=temporary, TMPDIR=temporary)
        return subprocess.call([sys.executable, "-m", "pytest", *pytest_args], cwd=ROOT, env=env)


def local_application(values):
    for key in list(os.environ):
        if key.upper().startswith(("HIREPILOT_", "PG")):
            del os.environ[key]
    os.environ.update(
        DATABASE_URL=values["DATABASE_URL"],
        REDIS_URL=REDIS_URL,
        JWT_SECRET=values["JWT_SECRET"],
        GROQ_API_KEY="offline-hirepilot-dev",
        GROQ_BASE_URL="http://127.0.0.1:1/openai/v1",
        RESEND_API_KEY="",
        LANGSMITH_TRACING="false",
        LANGCHAIN_TRACING_V2="false",
        PYTHON_DOTENV_DISABLED="1",
        HIREPILOT_EVALUATOR_MODE="original",
        HIREPILOT_QUESTION_RETRIEVAL="off",
    )


def migrate():
    from backend import models
    from backend.database import engine
    from backend.db_migrations import upgrade

    upgrade(engine, models.Base.metadata)
    with engine.connect() as connection:
        versions = connection.exec_driver_sql(
            "SELECT version FROM hirepilot_schema_migrations ORDER BY version"
        ).scalars()
        for version in versions:
            print(version)


def serve(*, voice_fixture=None, host="127.0.0.1", port=8000):
    import uvicorn
    if voice_fixture:
        os.environ["HIREPILOT_CANDIDATE_VOICE"] = voice_fixture
        os.environ["HIREPILOT_INTERVIEW_COMPANY"] = "Synthetic HirePilot Studio"
    from backend import main

    def disabled(*args, **kwargs):
        raise RuntimeError("External interview providers are disabled in isolated development.")

    main.dispatch_invitation_emails = lambda: None
    main.groq_client.chat.completions.create = disabled
    main.stt_engine.groq_client.audio.transcriptions.create = disabled
    main.tts_engine.generate_audio = disabled
    if voice_fixture:
        from functools import partial
        from dev.phase8f import disable_question_audio, offline_chat

        main.groq_client.chat.completions.create = partial(offline_chat, allow_custom_competencies=True)
        main.stt_engine.groq_client.audio.transcriptions.create = lambda **_: "Synthetic recorded answer."
        disable_question_audio(main)
    uvicorn.run(main.app, host=host, port=port, access_log=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("configure", "migrate", "test", "serve", "voice-rehearsal",
                                            "pilot-rehearsal", "pilot-text-rehearsal", "pilot-resume", "pilot-live"))
    parser.add_argument("pytest_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.command == "configure":
        configure()
        return 0
    if args.command == "pilot-resume":
        sys.path.insert(0, str(ROOT))
        from dev.phase8f import create_resume_pdf

        create_resume_pdf()
        return 0

    values = settings()
    if args.command == "test":
        return test_database(values, args.pytest_args or ["-q", "tests/integration"])

    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    local_application(values)
    if args.command == "migrate":
        migrate()
    elif args.command == "pilot-live":
        if len(args.pytest_args) != 1:
            parser.error("pilot-live expects the verified quota snapshot file")
        from dev.phase8f_activation import launch

        launch(Path(args.pytest_args[0]))
    elif args.command in {"pilot-rehearsal", "pilot-text-rehearsal"}:
        from dev.phase8f import serve_rehearsal

        serve_rehearsal(optimized=args.command == "pilot-text-rehearsal")
    elif args.command == "voice-rehearsal":
        if args.pytest_args not in ([], ["--local-speech"]):
            parser.error("voice-rehearsal accepts only --local-speech")
        serve(voice_fixture="local" if args.pytest_args else "fixture")
    else:
        serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
