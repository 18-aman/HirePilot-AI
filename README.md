# HirePilot AI

HirePilot is an AI interview platform for technical hiring. Recruiters create jobs, invite candidates by email, and review scored reports. Candidates take a timed voice interview in the browser. An LLM asks the questions, adapts follow-ups to each answer, and scores every response against a rubric. Proctoring signals are recorded for a human reviewer to check.

| Recruiter assessment report | Candidate voice interview |
| --- | --- |
| ![Assessment report](docs/screenshots/assessment-report.png) | ![Voice interview](docs/screenshots/voice-interview.png) |

## Features

**Recruiter workspace (React)**
- Jobs with saved competencies, a candidate pool, applications, and side-by-side candidate comparison
- Interview invitations sent by email through a PostgreSQL outbox and Resend
- Assessment reports with per-competency scores, the full transcript, evaluator feedback, and integrity observations
- Review workflow (stages, tags, notes) and recruitment analytics with date and job filters

**Candidate interview**
- A private invitation link, resume upload (PDF), and a microphone, camera, and speaker check before starting
- Questions spoken with Edge TTS; answers spoken or typed, with speech transcribed by Whisper on Groq
- Browser-side voice activity detection and MediaPipe face landmarks, plus server-side OpenCV face checks

**Interview engine**
- A LangGraph workflow: profile the resume and job description, plan competencies, ask, evaluate, then route to a follow-up (up to two per competency) or the next topic. See [the question flow](docs/interview-question-flow.md).
- Questions can be grounded in a technical knowledge base ([`knowledge_base/`](knowledge_base/)) using hybrid BM25 + dense retrieval with rank fusion
- Rubric-based scoring with versioned scorecards, and question variety across repeat attempts

**Evaluation suite**
- Development and held-out fixtures, scoring calibration, and retrieval benchmarks under [`evaluation/`](evaluation/README.md)

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy, LangGraph |
| LLM and speech | Groq (`openai/gpt-oss-20b`, `whisper-large-v3`), Edge TTS |
| Data | PostgreSQL 15 (versioned SQL migrations), Redis 7 |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router |
| Vision | MediaPipe Tasks Vision (browser), OpenCV (server) |
| Email | Resend |
| Testing | Pytest, Vitest, Playwright with axe accessibility checks |
| Deployment | Docker (multi-stage build), Render Blueprint |

## Project structure

```
backend/            FastAPI app
  agents/           LangGraph interview graph, prompts, rubric scoring, scorecards
  knowledge/        Corpus loader and sparse, dense, and hybrid retrieval
  services/         Routers and services: jobs, candidates, interviews, review, analytics, email, voice
  migrations/       Ordered SQL migrations
frontend_react/     React recruiter workspace and candidate interview (served at /app/)
frontend_html/      Legacy HTML workspace, still served at / during the migration
knowledge_base/     Technical notes used to ground interview questions
evaluation/         Evaluation fixtures, benchmarks, and generated reports
dev/                Local development launcher and pilot tooling
tests/              Pytest unit tests; tests/integration needs PostgreSQL and Redis
docs/               Setup, deployment, and design notes
```

## Getting started

### Prerequisites

- Python 3.12
- Node.js 24.15 or later
- Docker (for PostgreSQL and Redis)
- A [Groq API key](https://console.groq.com/keys) for live interviews. A [Resend](https://resend.com) key is optional and only needed to send invitation emails.

### 1. Install dependencies

```bash
git clone https://github.com/18-aman/HirePilot-AI.git
cd HirePilot-AI
python -m venv .venv
.venv/Scripts/activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Start PostgreSQL and Redis, then run migrations

```bash
python dev/hirepilot.py configure        # generates .env.hirepilot-dev with random secrets
docker compose --env-file .env.hirepilot-dev -f docker-compose.dev.yml up -d --wait db redis
python dev/hirepilot.py migrate
```

### 3. Run the backend

```bash
python dev/hirepilot.py serve
```

This starts FastAPI on `http://127.0.0.1:8000` in offline mode, with email and Groq calls disabled. To run live interviews, set `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET` and `GROQ_API_KEY` (plus `RESEND_API_KEY`, `HIREPILOT_EMAIL_FROM` and `FRONTEND_URL` for email) in your shell's environment, then start the app with `uvicorn backend.main:app`.

### 4. Run the frontend

```bash
cd frontend_react
npm ci
HIREPILOT_API_TARGET=http://127.0.0.1:8000 npm run dev   # PowerShell: $env:HIREPILOT_API_TARGET='http://127.0.0.1:8000'; npm run dev
```

Open `http://127.0.0.1:5173/app/`, register a recruiter account, and create a job or invitation.

The full Windows guide, including backup and restore, is in [docs/local-docker-development.md](docs/local-docker-development.md).

## Configuration

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string (required) |
| `JWT_SECRET` | Secret for recruiter auth tokens, at least 32 characters (required) |
| `REDIS_URL` | Redis cache for active interview state |
| `GROQ_API_KEY` | LLM question generation, scoring, and transcription |
| `RESEND_API_KEY`, `HIREPILOT_EMAIL_FROM` | Sending invitation emails. See [docs/candidate-invitation-email.md](docs/candidate-invitation-email.md). |
| `FRONTEND_URL` | Public origin used to build invitation links |
| `HIREPILOT_CORS_ORIGINS` | Extra allowed CORS origins |
| `HIREPILOT_DEPLOYMENT_MODE` | `rehearsal` (offline providers, the default for the container) or `production` |

Never commit `.env` files or keys. `.env*` files are already in `.gitignore`.

## Testing

```bash
# Backend: unit tests, plus integration tests against the dev database
python dev/hirepilot.py test -q

# Frontend
cd frontend_react
npm run build
npm test
npx playwright install chromium
npm run test:e2e
```

## Deployment

The `Dockerfile` builds the React app and serves it from FastAPI at `/app/` on the same origin as the API. `render.yaml` is a Render Blueprint that creates a free web service and a PostgreSQL database, running in `rehearsal` mode with synthetic AI responses and email turned off. See [docs/render-preview.md](docs/render-preview.md).

For a live deployment, set `HIREPILOT_DEPLOYMENT_MODE=production` and provide the provider keys listed above.

## License

MIT
