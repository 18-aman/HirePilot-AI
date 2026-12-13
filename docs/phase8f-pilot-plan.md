# Phase 8F live interview and voice benchmark plan

**Status** — The pilot is prepared for offline rehearsal. Live execution requires explicit budget approval and a fresh check of remaining Free-tier quota. The development launcher has no live-provider switch.

The [quota and outbound preflight](phase8f-quota-preflight.md) records the latest stop findings. In particular, the current estimator exceeds the minute limit during setup, and Edge TTS stream retries cannot be used as a proxy for the approved WebSocket handshake cap.

## Current implementation and request audit

FastAPI validates the invitation, extracts PDF text locally, and claims the interview through PostgreSQL. The default LangGraph runs résumé and job profiling in parallel, matches the profiles, builds a five-competency plan, and generates the first question. The candidate timer starts when initialization succeeds and PostgreSQL saves the first turn and deadline. Question audio is lazy. Redis can serve cached audio, while an uncached playback request uses Edge TTS.

Text answers go directly to the original scorecard evaluator. Recorded answers are temporarily spooled, transcribed by `whisper-large-v3`, then scored the same way. The service checkpoints the assessment before LangGraph performs local follow-up routing. It can request at most two follow-ups per competency. Question generation receives the appropriate previous answer and context. If the interview is terminal, local Python assembles the report and PostgreSQL saves it atomically with the terminal snapshot. No provider writes the final report.

| Stage | Expected six-turn pilot | Approved-envelope maximum | Existing implementation and retries |
|---|---:|---:|---|
| GPT-OSS 20B initialization | 4 | 4 | One résumé profile, one job profile, one match, one strategy. No SDK retry. Repeating a failed initialization can otherwise repeat calls. |
| GPT-OSS 20B question generation | 6 | 6 | The first question is included. One call per published question. No SDK retry. Resuming a staged assessment after next-question failure can otherwise attempt generation again. |
| GPT-OSS 20B answer evaluation | 6 | 12 | The original evaluator tries once, then tries one more time on eligible provider failure or invalid output. SDK retries are disabled. |
| Follow-up routing | 0 | 0 | LangGraph routes locally using the saved scorecard and follow-up counter. |
| Whisper large-v3 | 1 | 1 | One transcription per admitted recording. No SDK retry. Retry before the durable checkpoint could otherwise retranscribe. |
| Edge TTS | Up to 6 synthesis calls | Required cap of 6 calls and 24 actual WebSocket handshakes, unverified | Cache hits make no call. The installed SDK's early-close and 403 retries can enter a single-chunk stream up to four times. Redirects inside aiohttp can add handshakes. The 12-second synthesis timeout does not meter handshakes. |
| Final report and PDF parse | 0 | 0 | Local computation only. |
| **GPT-OSS 20B total** | **16** | **22** | The six possible retries are assessment retries. Every dispatched attempt counts, including timeouts. |

For a single uninterrupted interview with all 15 graph-permitted turns, the original implementation can make 4 initialization, 15 question and 30 assessment requests, totaling **49 GPT requests**. It can transcribe 15 admitted recorded answers. On-demand audio is independent of answer admission, and the application has no session-wide provider budget. Repeated setup failures, expired worker leases, assessment recovery before a checkpoint, cache misses and manual retries make the uncapped lifetime maximum indeterminate. The six-turn ceiling is a pilot limit. If the original router would generate a seventh question, stop provider dispatch, end the session through its normal termination flow, and mark that run incomplete.

## Proposed budget and account check

- **GPT-OSS 20B** — Expect 10,000–20,000 input tokens and 2,000–5,000 completion tokens, including reasoning where reported. This is a planning estimate, since generated profiles, questions and follow-ups enter later prompts. Reserve at most 60,000 input units and 22,528 completion tokens across 22 calls. The rehearsal checks a conservative UTF-8 byte and framing allowance and applies `max_completion_tokens=1024` per request. Byte reservations are a guard, not Groq's token count. Before activation, require pre-dispatch quota checks using the model's input estimate with safety margin and reconcile with actual provider usage after every response.
- **Whisper** — One recording, target 15–30 seconds and hard stop at 45 seconds. Require a trustworthy server-side duration check on the uploaded container before dispatch. An unknown duration, an extra recording or any transcription retry blocks the pilot. Groq lists a 10-second minimum billed length. [Whisper documentation](https://console.groq.com/docs/speech-to-text)
- **Edge TTS** — Up to six short questions, roughly 18–60 seconds of generated playback in total. Use one on-demand attempt per question and count retries within the WebSocket ceiling. This is separate from the Groq quota. Pin and recheck the SDK behavior at activation.
- **Quota windows** — Groq's public Free-plan table currently lists 30 RPM, 1,000 RPD, 8,000 TPM and 200,000 TPD for GPT-OSS 20B. It lists 20 RPM, 2,000 RPD, 7,200 audio seconds/hour and 28,800 audio seconds/day for Whisper large-v3. Organization and project limits can be lower or shared. These are published ceilings. Account-specific headroom was unavailable because the accessible Console view did not expose signed-in usage. No API probe was sent. [Groq rate limits](https://console.groq.com/docs/rate-limits)

Immediately before approval and again before the run:

1. Open [Groq Organization Limits](https://console.groq.com/settings/limits), the selected project's limits, and the account plan or billing page. Verify the account is Free, the approved project permits these exact models, and no paid fallback or premium tier can consume charges. Do not create an API key or enter one into the interview UI.
2. Check [Groq Usage](https://console.groq.com/dashboard/usage) for both models across all projects sharing organization limits. Compare the current reset windows and remaining daily requests and tokens, plus hourly and daily audio seconds. Groq says dashboard usage can lag up to 15 minutes. Account for recent usage outside the dashboard or wait for the relevant reset if precise headroom is unclear.
3. Confirm room for the full proposed envelope of 22 GPT requests and 82,528 conservatively reserved input and completion units, plus one Whisper request and 45 audio seconds. Check the per-minute window separately, including concurrent setup profiling. Run one pilot with no competing requests on the same limits. If initialization alone cannot fit the remaining short-window quota, defer the start. If a later stage would exceed it, record a guard stop rather than hiding a long wait inside an answer request.
4. Share only the tier, model limits, remaining counters and reset times for approval. Once approved, enforce an explicit per-run ledger, require the single approved invite, and read only rate-limit headers returned by the approved calls. A timeout, 429, billing ambiguity, unknown headroom or unexpected service tier stops further dispatch. Never send a quota probe.

## Synthetic AI/ML Engineer interview

The [fictional résumé source](phase8f-synthetic-resume.txt) has no real contact details. The local generator creates a text-based PDF. Use synthetic recruiter and candidate addresses at `example.test` and the name Taylor Example.

Suggested job description:

> Build and operate a Python classification service for support routing. Own train/test separation, customer-grouped or temporal validation, metric and threshold selection for rare events, and production monitoring. Make batch inference safe to retry, add tests for failure modes, and explain model limitations to engineering partners.

Use these response cards, aligned to the questions the original model actually generates. Skip or reorder a card if the generated question differs.

| Turn | Intended response |
|---|---|
| 1 — Python | **Correct.** “Use `None` as the default, then allocate a list inside the function. Python evaluates default arguments when the function is defined, so a mutable default is shared across calls.” |
| 2 — ML validation | **Partial.** “I would randomly split the rows and report the validation score.” Deliberately omit repeated customers and temporal leakage. In rehearsal, begin with that exact sentence to trigger the fixture follow-up. |
| 3 — Follow-up, voice | **Corrective.** “I would keep each customer in one split and put later events in a final holdout when time matters. I would fit all preprocessing on each training fold only. Otherwise the test data can affect feature statistics and make the measured performance look better than it is.” Speak naturally for 15–30 seconds. |
| 4 — Model metrics | **Partial.** “I would track accuracy and use a default probability cutoff of 0.5.” The reviewer checks whether the evaluator explains the precision–recall and threshold trade-offs without misquoting the answer. |
| 5 — Reliable services | **Correct.** “I would use an idempotency key tied to the client and input, store the result atomically under a uniqueness constraint, and reuse that result when a request is retried.” |
| 6 — Monitoring | **Correct.** “Compare current feature and prediction distributions with a baseline, then use delayed labels to check performance and calibration. Pair drift alerts with latency and error rates and define when to roll back.” |

## Timing and data handling

The offline launcher uses monotonic `perf_counter_ns()` and a generated request ID. It emits stage offsets, wall durations, status, attempt counters and body byte counts to ignored `pilot-artifacts/offline-*.jsonl`. It disables backend access logging. The request identifier is independent of invitation, user and session IDs. No URLs, payloads, prompts, reports, recordings, provider response bodies or credentials go into the ledger. Keep pilot runs on loopback and do not capture HAR files or request logs.

| Measurement | Boundary |
|---|---|
| PDF upload and parse | HTTP wall time, ASGI receive wait and bytes, plus a nested PDF parse span. ASGI receive wait is server-observed input wait. It includes framework behavior and is not wire upload time. |
| Initialization | HTTP entry to response, with separate résumé profile, job profile, match, strategy, first-question and database persistence spans. Parallel profile spans overlap, so use offsets and the total rather than adding them. |
| Answer submission | Browser start to response completion, server receipt to response, audio request bytes and receive wait, optional transcription, evaluation, local follow-up routing, question generation, and durable persistence. The browser's network entry excludes time spent speaking and review before submit. |
| Speech and report | Audio endpoint wall time and synthesis-attempt wall time when invoked, with cache hits identified by the absence of that span. Report assembly and its durable commit are separate spans. |
| Provider timings | Capture GPT dispatch wall separately from provider-reported prompt, completion and queue timing fields and token counts, if returned. Residual client wall includes transport, SDK parsing, clock semantics and other uninstrumented work. It is not a direct network latency measurement. Whisper and Edge TTS remain wall-time only unless a documented breakdown is available. |
| Pacing and retries | Record operator waits as a separate pacing column. The offline adapter does not sleep for or test live quotas. Record each provider attempt and classify a retry by operation and request ID, rather than summing nested spans into the end-to-end total. |

## Offline verification results

The real FastAPI routes and the isolated `hirepilot_dev` database completed a six-turn rehearsal with mocked providers and synthetic uploaded audio. It persisted the report, left the invitation email queued, and recorded 16 GPT attempts, one Whisper attempt, six TTS attempts, six local routing spans, 13 persistence spans and one report assembly span. The conservative prompt reservation consumed 32,544 units. That figure is an offline byte-and-framing reservation rather than actual provider token usage. The generated timing events did not contain the synthetic identity, address or invitation token.

The offline backend suite passed 200 tests, including 11 pilot instrumentation and budget cases. The 21 isolated integration cases were deselected for this run. The separate rehearsal exercised the real persistence path against `hirepilot_dev`. The original graph source retained the archived SHA-256, and pilot graph timings are attached through local LangGraph callbacks. [Groq API timing fields](https://console.groq.com/docs/api-reference)

## Exact Windows rehearsal commands

Use the isolated `hirepilot_dev` database and Redis only. Leave the original `.env` untouched. The generated `.env.hirepilot-dev` supplies the explicitly configured development signing secret privately. Use the [local Docker runbook](local-docker-development.md) for installation and service setup.

```powershell
Set-Location 'C:\ai-interview-platform'
$python = '.\.venv\Scripts\python.exe'
$compose = @('--host','npipe:////./pipe/docker_engine','compose',
  '--env-file','.env.hirepilot-dev','-f','docker-compose.dev.yml')
docker @compose up -d --wait --no-recreate db redis
& $python dev\hirepilot.py pilot-resume
& $python dev\hirepilot.py pilot-rehearsal
```

In a second window:

```powershell
Set-Location 'C:\ai-interview-platform\frontend_react'
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev -- --port 5173 --strictPort
```

Stop a previous backend or Vite instance from its own terminal before restarting it. Open [Recruiter login](http://127.0.0.1:5173/app/login). Sign in with a synthetic recruiter, create the AI/ML Engineer invitation with the fixture job description, and confirm that its email is queued. Extract the invitation token locally from the returned URL and open `http://127.0.0.1:5173/app/candidate?token=<token>`. Never paste the real token into the worksheet or a shared report.

Keep camera consent off for this benchmark. Upload `pilot-artifacts\phase8f-synthetic-resume.pdf`, start the interview and work through the response cards. Click **Load question audio**, then use the browser's audio controls. During the voice turn, click **Record answer**, allow the physical microphone when prompted, speak for 15–30 seconds, stop, and submit the recording once. The offline rehearsal uses silent fixture audio and a fixed transcript. It verifies that the physical capture can reach the app, without measuring voice quality or transcription accuracy. After terminal confirmation, open **Interview history** and the synthetic candidate report in the recruiter workspace.

Collect the latest JSONL timings locally. To correlate browser wall time without exporting any request paths, use this DevTools snippet on the candidate page before closing it:

```js
console.table(performance.getEntriesByType('resource').flatMap(entry => {
  const pilot = entry.serverTiming?.find(row => row.name === 'pilot');
  return pilot ? [{ request_id: pilot.description,
    browser_ms: Math.round(entry.responseEnd - entry.startTime),
    request_to_first_byte_ms: Math.round(entry.responseStart - entry.requestStart)
  }] : [];
}));
```

The browser sample includes the Vite proxy and response transfer. Link readings using the generated identifier. Do not export request URLs, HAR files or browser storage. After separate approval, the live pilot will follow the same UI steps through a reviewed isolated launcher with enforced quota and measured duration admission. The current launcher remains offline even if a Groq key exists elsewhere.

## Stop conditions and limitations

Stop before activation if the account tier or remaining quota is unclear, the isolated database target changes, email dispatch or provider tracing is enabled, the original scorer is not active, or the outbox connects to a real mail service. During an approved run, stop before exceeding any stage cap, when a request returns 401, 403, or 429, when the recording fails the duration check, or when completion usage, safety, or billing becomes uncertain. On a worker restart stop the run. The rehearsal budget is in-process, so a restart would reset its counters. An approved live adapter needs a single authorized interview and a restart-safe meter or a launch policy that prevents resuming provider dispatch after restart.

Keep recruiter review manual. Compare the scorecard with the [review worksheet](phase8f-review-worksheet.md). A single synthetic interview cannot estimate population-level accuracy, reliability, or hiring validity. The rehearsal did not measure live inference, network latency, speech recognition or voice clarity. No live request or email was sent.
