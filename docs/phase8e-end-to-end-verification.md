# Phase 8E end-to-end verification

## Verification boundary

The full-stack browser fixture starts the actual FastAPI app and Vite. It uses a unique schema in the Docker `hirepilot_test` database on `127.0.0.1:5433` and a separate logical Redis database on `127.0.0.1:56379`. The app runs its existing migrations, routes, authentication, graph, evaluator and turn persistence. Deterministic replacements supply Groq completions, transcription, camera analysis and a one-second audio clip. The test disables the invitation dispatcher. The recruiter records, candidate resume, audio and answers are synthetic.

The standard browser regression suite serves a stub upstream and uses browser route mocks. Its results cover client behavior independently of the full-stack fixture. PostgreSQL integration tests use separate test schemas and mocked providers. The Docker setup remains as described in the [Windows runbook](local-docker-development.md).

## Workflow and recovery

The full-stack test registers and signs in the recruiter, creates an invitation, confirms a duplicate POST returns the same session, uploads a synthetic PDF, then completes five competency questions and one follow-up using typed and simulated recorded media. It loads and plays a generated audio fixture and checks for a six-entry PostgreSQL-backed transcript, a linked follow-up and a final score of 8.0/10. The recruiter history and report render the persisted result. The legacy pages also use the running local API.

| Scenario | Assertion |
|---|---|
| Invalid PDF and expired invitation | Malformed upload shows an error and a valid replacement starts one interview. Expired invitations return HTTP 410. |
| Lost response after commit and duplicate submission | The browser discards a successful upstream response, then resumes the next turn. A repeated answer acknowledgement leaves one committed answer. |
| Offline browser, refresh and worker restart | The browser reconnects after a process restart and refreshes into the same follow-up with the original server deadline. |
| Redis unavailable and TTS failure | The restarted app uses an unreachable loopback cache address. On-demand audio still loads through fallback; a separate synthetic TTS exception leaves text available. |
| Microphone and camera denial | Permission denial is simulated through the browser API. Typed answers remain available. Consent withdrawal persists in the interview state, and a later microphone request enables the recording flow. |
| Deadline during processing | A synthetic in-flight assessment completes after the persisted deadline and is retained in the incomplete report. No new question is published. |
| Provider setup failure | A deterministic timeout returns HTTP 503 and leaves the unused invitation ready for retry. |
| Cross-account and cross-candidate access | Another recruiter receives an empty owned list. A foreign session cannot fetch the first candidate's turn audio. Candidate responses omit internal assessment and role data. |

## Browser and interface review

Chrome 158.0.8127.108 was available locally on Windows. The full-stack fixture uses desktop and tablet viewports with reduced motion requested. The browser regression suite covers keyboard navigation and 320, 375, 820 and 1440-pixel widths across recruiter and candidate cases. Firefox and WebKit were unavailable locally. This does not establish mobile Safari, Android hardware, screen-reader or physical media-device compatibility.

| Automated check | Result |
|---|---|
| Python backend, including isolated PostgreSQL and Redis integrations | 210 passed |
| Vitest | 10 passed |
| Playwright with browser API mocks and the local stub upstream | 21 passed |
| Playwright with real FastAPI, PostgreSQL and Redis and offline providers | 1 passed |
| Strict TypeScript, Vite production build, and legacy script syntax | Passed |

The four test runs account for 242 passing cases. Browser-only and real-stack tests cover some of the same behavior at different boundaries.

The synthetic screenshots show the candidate's clock and media controls and the recruiter's competency cards and transcript hierarchy. In the real workflow, advancing through multiple questions revealed duplicate old audio controls caused by a shared React key. Distinct component keys remove the stale controls, and the next question and terminal view now receive focus.

- [Candidate interview at tablet width](phase8e-screenshots/candidate-tablet.png)
- [Recruiter assessment report at desktop width](phase8e-screenshots/recruiter-report.png)

Run the browser suites sequentially from `frontend_react` with the Docker services available and normal development Vite stopped. Set `HIREPILOT_CHROMIUM_PATH` only when using installed Chrome instead of the Playwright-managed binary.

```powershell
$env:HIREPILOT_CHROMIUM_PATH = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
npm.cmd run test:e2e
npm.cmd run test:e2e -- --config playwright.phase8e.config.ts
```

## Feature parity

| Capability | Legacy | React | Notes |
|---|---|---|---|
| Recruiter registration and sign-in UI | Implemented but manually unverified | Implemented and verified | The shared endpoints and authenticated legacy history were covered separately. |
| Batch invitation and email submission status | Partially implemented | Implemented and verified | The legacy page exposes links and uses backend deduplication. React shows queued and provider submission states and replays the original key after ambiguity. |
| Copy invitation links and spreadsheet export | Implemented but manually unverified | Implemented and verified | Spreadsheet formula neutralization is covered by React unit tests. Existing generated URLs still point to the HTML candidate page. |
| Candidate invite validation and PDF intake | Implemented and verified | Implemented and verified | Both use the same parser and public candidate contract. |
| Deadline, text answers and durable resume | Implemented and verified | Implemented and verified | Candidate state and deadlines come from PostgreSQL. |
| Recorded answers and playback | Implemented but manually unverified | Implemented and verified | Synthetic media verifies the browser controls and transport. Physical device and provider performance checks are open. |
| Preview the recorded answer before sending | Missing | Missing | The candidate can discard and record again. Question playback is available separately. |
| Camera consent and privacy | Intentionally changed | Intentionally changed | Consent is off by default. Withdrawal stops local capture and persists the preference. Device failure leaves typed answers available. |
| Recruiter transcript, ratings and follow-ups | Partially implemented | Implemented and verified | Legacy renders a transcript with fewer structured evidence and provenance details. |
| Automatic interview audio and microphone initiation | Intentionally changed | Intentionally changed | Candidates request playback and start recording explicitly. |
| Per-invitation accommodations and adjustable time | Missing | Missing | Candidates are directed to contact the recruiter. |
| Confirmed email delivery | Missing | Missing | The outbox tracks submission, with no verified delivery webhook. |
| Physical mobile browser and screen-reader checks | Implemented but manually unverified | Implemented but manually unverified | CSS reflow and browser automation are separate from physical and assistive-technology testing. |

The Phase 8A roadmap also lists jobs and candidate records as separate entities, account recovery and settings, reviewer notes, and paginated report detail. Those capabilities remain outside the current release. React history still fetches the owner-scoped list for detail pages. Establish payload and latency limits before onboarding larger recruiter datasets.

## Security findings

| Area | Finding and disposition |
|---|---|
| Recruiter JWTs | Removed the known signing fallback. Startup now requires a private `JWT_SECRET` of at least 32 characters. Set one shared random value across workers. Apply the change as a coordinated rollout and expect old sessions to need sign-in again when the key changes. |
| CORS | Same-origin requests are the default. A split-origin deployment can explicitly allow its frontend via comma-separated `HIREPILOT_CORS_ORIGINS`. A wildcard is rejected and browser credentials are disabled in CORS. |
| Legacy recruiter rendering | Replaced interpolated HTML for session fields and invite results with text nodes and DOM controls. Transcript rendering already used text. |
| Legacy API routing and CSV | Removed the fixed hosted API destination from both legacy interfaces. They use the current origin, with the Vite proxy forwarding the legacy paths. Separate static deployments need equivalent edge routing. Legacy CSV now escapes cells and neutralizes spreadsheet formulas. |
| Ownership and candidate scope | Recruiter queries use the authenticated owner. Candidate access uses the invitation bearer token and scoped audio paths. The candidate DTOs exclude scores, evaluation feedback, expected answers and internal prompts. A candidate can still disclose or forward a bearer link. Redact tokenized URLs from reverse-proxy and app access logs before canary. |
| Sensitive data | React recruiter auth uses session storage; the legacy recruiter still uses local storage. Candidate drafts and recordings are held in memory, and the server removes temporary speech files after use. The cache uses expiring question audio. Browser or server crashes still warrant retention checks. |
| Uploads and prompts | PDF intake enforces bounded size, readable text, encryption and corruption rules. Apply edge upload limits and parser isolation before public rollout. Resumes and retrieved evidence are untrusted. The grounded prompt labels evidence as data and retains its existing gates. Model output could still expose instruction-derived content or be influenced by malicious input. This review did not change prompts, scoring defaults or RAG modes, or establish resistance to prompt injection with live providers. |
| Outbox | Replay and ownership stay transaction-scoped. Provider acceptance and confirmed delivery remain distinct. The test dispatcher is disabled, and synthetic outbox rows remain queued. |

## Backup and recovery

Used the container's PostgreSQL 15 tools after a restore with the Windows PostgreSQL 18 tools failed on `transaction_timeout`. The failed restore rolled back. The matching-tool archive was 12,649 bytes and restored into `hirepilot_recovery_20261212_164634`. The source database was preserved. Required tables, both migration ledger timestamps, and synthetic data counts and digests matched. The source and restored databases each held one recruiter, one candidate session, one outbox entry and zero interview snapshots. This verifies recovery for those records; it does not exercise restoring a populated interview snapshot. The archive is under ignored `hirepilot-dev-backups/`. [Updated backup and recovery procedure](local-docker-development.md#back-up-and-restore)

## Physical-device checklist

1. Use a fresh synthetic invite and a short, synthetic text-based PDF. Test on a laptop with a microphone and webcam, Android Chrome, and a physical iPhone running Safari if available. Use a trusted HTTPS test origin when opening the app from another device. Keep email dispatch off.
2. Confirm the invitation role and read the accommodation and camera instructions. Start with camera consent off. Confirm that opening the link does not request device access. Verify PDF errors and that a successful retry starts the interview once.
3. Listen to the question with browser media controls. Record and submit a short spoken answer, then verify the saved transcription in the recruiter report. Deny the microphone, re-enable it in browser or OS settings, and check that typed answers stay available throughout. Try a headset and a disconnected device.
4. In a separate interview, enable camera consent and the local preview. Withdraw consent while the camera is running. Confirm the OS camera indicator turns off and the app still shows the interview after refresh.
5. Refresh or switch networks during a question and during submission. Compare the displayed deadline and verify that a saved answer appears once. Complete the interview and compare the recruiter report with the answers submitted.
6. On each device, record OS, browser version and permission prompts. With a keyboard and a screen reader, check heading focus on turn changes and completion, button names, validation errors, timer announcements and the absence of a focus trap. Check reduced motion and 200% zoom. Record physical-device results separately from Playwright.

## Proposed live-provider pilot

Run one synthetic interview about a fictional task queue engineer. Use a one-page resume describing a local teaching project and a job description covering idempotency, database transactions, recovery, isolation and observability. Answer the first question with an incomplete but relevant response to invite one follow-up. Record a 15–30 second follow-up, then submit typed answers covering atomic updates, durable retries, owner isolation, and queue latency. End the session and inspect the persisted report. If the model chooses a different sequence, stay within the approved budget and record the deviation. Keep all questions, résumé contents and responses synthetic.

- Resume text for the PDF — “Taylor Example, software engineering student. Built a teaching project that stores jobs in PostgreSQL, uses Redis for short-lived cache entries, and exposes a Python API. Implemented per-tenant job lists and recorded retry counts and time to completion. Wrote tests that restart a worker while a job is in progress.”
- Job description — “Build and operate a small worker queue. Explain idempotency, transactional updates, recovery after interruption, tenant isolation, and latency monitoring. Prefer examples with observable failure modes.”
- Prepared responses in topic order — “I would reuse a request ID on retries.” For the spoken follow-up, explain persisting the request ID and result under a unique tenant-scoped key so an uncertain retry sees the saved result. Then explain committing state and the outbox in one transaction, resuming a saved checkpoint after restart, applying the tenant filter on the server, and measuring time in queue separately from execution time.

| Provider | Expected | Proposed hard ceiling |
|---|---|---|
| GPT-OSS 20B | 16 calls for four setup calls, six generated questions and six assessments. Estimate 10–20k input and 2–5k completion tokens, including any reasoning. | 22 requests for six turns with the assessment retry path, 60k cumulative input and 22,528 completion tokens. Enforce `max_completion_tokens=1024` per request in the pilot harness. |
| Whisper large-v3 | One 15–30 second transcription. | One request, at most 45 seconds. No retries. |
| Edge TTS | One audio request per viewed question, up to six. | Six provider attempts, with cache, retries and reconnects counted against the same budget. |

The application itself has no pilot-wide cap, so an approval-gated harness must enforce these counters before any provider call. Stop at any limit, unexpected follow-up count, rate-limit response or billing-scope mismatch. Groq publishes free-plan limits of 30 requests per minute, 1,000 per day, 8,000 tokens per minute and 200,000 tokens per day for GPT-OSS 20B. It lists 20 requests per minute, 2,000 per day, 7,200 audio seconds per hour and 28,800 per day for Whisper large-v3. Confirm remaining organization quota in the console before approval, and pace the pilot using the lower of those limits and the account-specific limits. Edge TTS has a separate service dependency. [Groq rate limits](https://console.groq.com/docs/rate-limits) · [Groq speech-to-text](https://console.groq.com/docs/speech-to-text)

Measure elapsed time for PDF parsing, setup to first question, question audio to playable media, audio upload and transcription, assessment, follow-up generation, durable answer acknowledgement and recruiter report availability. Report measured usage from provider metadata, including reasoning where returned, and aggregate timing without logging candidate text or credentials. No live pilot was executed.

## Cutover recommendation

Keep the React candidate route opt-in and preserve both HTML frontends. Before canary, complete device and assistive-technology checks, set the signing secret in each deployment, confirm token log redaction, and verify rate limits for login and public interview routes. Obtain separate approval for the bounded provider pilot. Keep legacy invitation links routable and test rollback with active interviews.
