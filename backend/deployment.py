"""Container entry point. The public preview defaults to deterministic providers."""
import os


def main():
    if not os.environ.get("DATABASE_URL"):
        raise SystemExit("Set DATABASE_URL for the deployment database.")
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    port = int(os.getenv("PORT", "8000"))
    mode = os.getenv("HIREPILOT_DEPLOYMENT_MODE", "rehearsal")
    if mode == "rehearsal":
        from dev.hirepilot import serve

        os.environ.update(
            GROQ_API_KEY="offline-hirepilot-deployment",
            GROQ_BASE_URL="http://127.0.0.1:1/openai/v1",
            HIREPILOT_EMAIL_DISPATCH="0",
            HIREPILOT_EMAIL_VERIFICATION_SECRET="",
            HIREPILOT_EVALUATOR_MODE="original",
            HIREPILOT_QUESTION_RETRIEVAL="off",
            LANGSMITH_TRACING="false",
            LANGCHAIN_TRACING_V2="false",
        )
        serve(voice_fixture="local", host="0.0.0.0", port=port)
    elif mode == "production":
        import uvicorn

        uvicorn.run("backend.main:app", host="0.0.0.0", port=port, access_log=False)
    else:
        raise SystemExit("HIREPILOT_DEPLOYMENT_MODE must be rehearsal or production.")


if __name__ == "__main__":
    main()
