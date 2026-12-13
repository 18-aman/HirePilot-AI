# Phase 8F.1 text-first pilot

The offline six-turn replay uses the archived workflow with a separate `phase8f.1-text-v1` prompt profile. The profile retains GPT-OSS 20B, the original question-generation strategy and scorer, and the full current answer and evaluator evidence. It sends the full résumé and job description for initial analysis, then uses structured results and a reviewed brief for the exact synthetic pilot job. The generator receives earlier question texts, the immediately relevant answer, and follow-up context. Experimental rubric scoring and unreviewed RAG generation stay disabled. A completion that reaches its cap stops the rehearsal before incomplete evidence is used.

## Initialization

Columns show archived → optimized. Estimated content tokens use UTF-8 message bytes divided by four and rounded up per request. Admission input units use the conservative wire estimator with framing allowances. Format bytes measure instructions embedded in the prompts. Both profiles send zero explicit structured-output schema bytes and use JSON mode where indicated by the workflow. Hidden provider framing and actual token counts require live measurement.

| Provider request | Estimated content tokens | Format bytes | Admission input units | Completion reservation | Total reservation | Context reused |
|---|---:|---:|---:|---:|---:|---|
| Résumé analysis | 538 → 309 | 452 → 89 | 2,472 → 1,555 | 1,024 → 512 | 3,496 → 2,067 | Full synthetic résumé retained for profiling |
| Job description analysis | 341 → 154 | 348 → 115 | 1,681 → 935 | 1,024 → 384 | 2,705 → 1,319 | Full job description retained for profiling |
| Résumé–job matching | 313 → 63 | 437 → 0 | 1,572 → 572 | 1,024 → 384 | 2,596 → 956 | Structured candidate and role signals replace repeated context |
| Strategy generation | 106 → 69 | 254 → 48 | 741 → 595 | 1,024 → 320 | 1,765 → 915 | Uses the match result and relevant strategy inputs |
| First question | 357 → 207 | 0 → 0 | 1,747 → 1,145 | 1,024 → 384 | 2,771 → 1,529 | Uses the reviewed synthetic role brief, candidate profile, and strategy |
| Total | 1,655 → 802 | 1,491 → 252 | 8,213 → 4,802 | 5,120 → 1,984 | 13,333 → 6,786 | |

Every individual initialization call fits the account-reported 8,000 TPM ceiling. The archived initialization exceeds it in aggregate within a single application action. The optimized initialization leaves 1,214 units in an otherwise unused window.

## Six-turn budget and pacing

| Offline measurement | Archived | Text profile |
|---|---:|---:|
| Expected GPT-OSS requests, no retries | 16 | 16 |
| Maximum GPT-OSS attempts, including up to one application-level evaluation retry per turn | 22 | 22 |
| Prompt message bytes at 16 requests | 30,813 | 21,464 |
| Approximate content input tokens at 16 requests | 7,710 | 5,373 |
| Conservative input reservation at 16 requests | 35,933 | 26,584 |
| Completion reservation at 16 requests | 16,384 | 6,400 |
| Combined reservation at 16 requests | 52,317 | 32,984 |
| Combined synthetic reservation at 22 attempts | 73,843 | 50,796 |
| Hard pilot input and completion ceiling | 60,000 + 22,528 | 60,000 + 8,896 |

The hard revised daily chat envelope is 68,896 combined reservation units. Actual prompt and generated token consumption remain unmeasured. Budget conservatively from the reserved amounts, including failed attempts and missing usage. Expected setup comprises five calls. The remaining eleven are five next questions and six evaluations. LangGraph routing and final report persistence add zero provider calls. Whisper large-v3 admits one attempted transcription, with a planned 15–30 seconds of speech, a hard 45-second audio limit, and zero retries. Edge TTS remains implemented and disabled for this profile. The experiment makes zero Edge TTS requests and measures no speech synthesis performance or synthesized voice quality.

Rolling-window planning uses 61-second spacing from the previous action where required. The deterministic earliest offsets from initialization in seconds are `0, 61, 122, 183, 244, 305, 305` on the normal path and `0, 61, 122, 183, 244, 305, 366` when every evaluation retries. The largest retry action reserves 7,897 units, leaving 103 units of margin. This is a fixture-specific planning result. Candidate thinking time may absorb some waits, while provider latency, actual content length, prior account use, or reconnects may prevent the schedule from fitting. The 40-minute server-authoritative deadline stays in force. The planner models gaps between actions and reports intentional delay separately. The dispatch guard stops when a reservation cannot fit, and the server does not sleep through quota windows or extend the persisted deadline.

The Groq transport checks the exact outbound route, task cap, and reservation. A single-use permit covers each attempt. Automatic SDK retries, HTTP connection retries, and redirects are disabled. Daily account headroom and rolling per-minute reservations are separate checks. A future run requires verified remaining daily requests and capacity for the 68,896-unit envelope, sufficient minute headroom and model limits, and available Whisper request and audio allowance. The account-wide quota remains unverified. The live launcher also requires trusted server-side media duration and restart-safe admission for exactly one interview.

## Offline commands in Windows PowerShell

Run from the repository root using the isolated development environment documented in [local Docker development](local-docker-development.md).

```powershell
$compose = @('--host', 'npipe:////./pipe/docker_engine', 'compose', '--env-file', '.env.hirepilot-dev', '-f', 'docker-compose.dev.yml')
docker @compose up -d --wait --no-recreate db redis
.\.venv\Scripts\python.exe dev\hirepilot.py pilot-text-rehearsal
```

In a second PowerShell window from the repository root, start React.

```powershell
Set-Location frontend_react
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev -- --port 5173 --strictPort
```

FastAPI uses `http://127.0.0.1:8000`. React uses `http://127.0.0.1:5173`. The candidate route is `/app/candidate?token=<local-fixture-token>`. These commands start an offline rehearsal with mocked providers and disabled live email. No invitation was issued for this comparison.

## Regression coverage

```powershell
.\.venv\Scripts\python.exe dev\hirepilot.py test -q -rs --tb=short -p no:cacheprovider
.\.venv\Scripts\python.exe -m pytest tests/test_phase8f1_comparison.py -q -s
```

The complete backend suite passed 234 tests, including 21 isolated PostgreSQL and Redis integration cases. The earlier 206-test offline selection skipped those 21 integrations. The previous Phase 8E total of 210 covered an earlier revision. Frontend verification passed all 10 Vitest tests, 22 mocked Playwright tests, strict TypeScript validation, and the production build. The earlier invitation-based full-stack browser test was outside this run. The deterministic replay verified six turns, the follow-up relationship, the original deadline, candidate-safe response fields, and the persisted report and score. It establishes contract compatibility under mocked outputs. Question quality, transcription accuracy, live token use, and live latency still require an approved experiment.
