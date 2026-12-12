# Phase 8C — Candidate API hardening and interview lifecycle reliability

## Findings and changes

The candidate metadata route previously serialized the recruiter session shape, including transcript and score. Client timeout events could finalize a session early. The resume endpoint loaded unbounded input and wrapped useful parser errors in a generic 500. Invitation creation committed sessions and scheduled ephemeral email tasks with no replay contract. Legacy camera denial and browser observations could close an interview. This phase retains the existing interview leases, staged evaluation, PostgreSQL snapshots, evaluator modes, and original/legacy pages while tightening their boundaries.

- Candidate invitation DTOs return state, server time, and the applicable deadline. Only a ready invitation includes the role and invite email required by the legacy form. The active and terminal variants omit identity, assessments, transcript history and JD. A start request verifies the invitation email when present. The UUID is still the bearer capability. An email match alone is not identity verification.
- Answer and lifecycle HTTP routes use typed candidate DTOs that exclude evaluator feedback, technical scores, internal profiles, rubrics, and prompts. Resume retains only candidate-visible question and answer history. The candidate can still see their own audio transcription. The candidate page and sensitive routes use no-store and no-referrer headers. The old public static audio mount is removed. Active interviews use session- and turn-scoped audio. Validation and database errors omit submitted values.
- The server checks the persisted deadline while holding the interview claim. An early timeout returns a conflict and a new server clock. Start and resume use the same deadline. The legacy candidate draws a relative monotonic countdown, refreshes the server clock on reconnect or tab return, and waits for server confirmation before showing completion. A request admitted before the deadline can finish transcription and assessment. If the deadline passes during processing, a successfully staged answer is retained and no new question is published. A late, unprocessed answer cannot enter scoring.
- PDF intake validates the signature, encryption, size (5 MiB), page count (30), selectable text and text length (100,000 characters). Corruption or extraction failure gets a sanitized, actionable error. The updated legacy client supplies its invitation token when uploading, so expired, active and invalid sessions are rejected before parsing. The old multipart-only request remains compatible and bounded. A failed upload or initialization does not consume the invitation.
- Optional monitoring consent is off by default and persists in the interview snapshot. The legacy page explains capture and analysis, permits typed answers and exposes camera withdrawal. No browser-event penalties or automatic microphone start are sent by the updated page. Device failure leaves the interview available. The server records bounded coarse observations only with consent, discards image frames, and does not change trust, score, or interview disposition based on them. Existing historical values remain readable. Human reviewers should consider device and environmental context. Recruiters can arrange accommodations and schedule an appropriate interview before start. Per-invite adjusted deadlines and organization policy controls remain future API work.

## Typed candidate contracts

Candidate endpoints use the existing bearer-link session ID. Request fields and response discriminators are exposed by FastAPI OpenAPI. Omitted optional fields may be absent rather than null.

| Endpoint | Candidate contract |
|---|---|
| GET /session/{session_id} | CandidateInvitation with status ready, in_progress, or terminated. Ready contains role_name and email. Active contains expires_at. Terminal may include reason. Unknown UUID returns 404. Expired unused and historical unrecoverable active links return 410. Previously completed sessions return a terminal state. |
| POST /interview/parse-resume | Multipart file and optional session_id. A supplied session must be ready. Success returns ParsedResume with text. 413 size, 415 file signature, 422 unreadable/encrypted/oversized pages or extracted text, 409 session no longer ready. |
| POST /interview/start | JSON session_id, name, email, resume_text, and optional proctor_consent (default false). Success returns CandidateQuestion with the first turn and the authoritative clock. Identical retries before answer admission return the same question with a refreshed clock. After advancement use resume. 403 indicates an email mismatch or consumed incompatible start. Provider/setup 503 remains retryable. |
| GET /session/{session_id}/resume | CandidateReady, CandidateQuestion, or CandidateTerminal. Active includes turn_id, question, audio_url, expires_at, server_time, remaining_seconds, completed_turns, pending_submission and proctor_consent. This is also the current-question endpoint. |
| GET /session/{session_id}/audio/{turn_id} | No-store audio/mpeg for an active saved question. 404 for an unavailable turn, 410 for an inactive session and 503 for synthesis failure. Text remains available from the session. |
| POST /interview/answer | JSON session_id, turn_id and answer_text. An identical normalized answer can replay its saved receipt. A changed answer or stale turn returns 409. Empty data or missing turn returns 422. |
| POST /interview/answer/audio | Multipart session_id, turn_id and audio (up to 16 MiB). Same semantics as text, plus the candidate transcription when available. Retry the original bytes, and preserve their turn ID. |
| POST /interview/resume-pending | JSON session_id and turn_id. Completes staged work or returns a previously recorded receipt. Consult resume first when transport outcome is unknown. |
| POST /interview/event | JSON session_id and event, timeout or termination. Before the deadline, timeout returns HTTP 409 with detail.code = deadline_not_reached, expires_at, server_time and remaining_seconds. When due, it finalizes idempotently. A normal end or an explicit termination returns CandidateTerminal. |
| POST /interview/monitoring/stop | JSON session_id. Turns off persisted camera consent. The client stops capture locally first. |
| POST /interview/proctor/frame and /interview/proctor | Existing routes serve optional observations. No consent or unsafe frame returns ignored. Browser reports are limited to recognized observation names. The legacy penalty field has no effect. |

Successful answer receipts may contain answered_turn_id and, for voice, transcript. A replay is an acknowledgement of the stored command, which may point to a previously created question. After an ambiguous response, the current turn and clock must come from resume. An unfinished HTTP request can still be processed server-side. A busy lease returns 503 with Retry-After. A staged evaluation survives process failure and is reused on the next eligible request. Late responses may still acknowledge previously accepted work. No database claim can guarantee exactly-once execution of speech or LLM calls before a durable checkpoint.

Use the HTTP status and endpoint to classify errors. Ordinary HTTP errors have a string detail. Invalid request fields return a redacted detail array with loc, type and msg. An early timeout has the structured detail shown above. Reconcile a 409 through resume, let the candidate correct a 413, 415 or 422, and retry a 503 or a lost response using the same command after checking state. Treat a 404 or 410 from invitation validation and a terminated lifecycle response as terminal. A 403 from start can be corrected if the email was mistyped or reconciled through resume if the link was consumed.

## Invitation replay and email lifecycle

Recruiter POST /recruiter/sessions accepts an optional Idempotency-Key. Keys are case sensitive and scoped to the authenticated recruiter. The fingerprint uses the trimmed role and JD plus sorted, deduplicated, case-folded addresses. An explicit key expires after 24 hours; changing the body before expiry returns 409. An identical batch from another tab or a legacy client also reuses a receipt within ten minutes of the original creation. The window does not slide on replay. Different recipient sets are distinct batches. A replay returns the same ordered session IDs and current email status.

All addresses are validated before any inserts. One short owner-scoped PostgreSQL transaction commits the entire batch, its receipt, and one outbox job per new invitation. A crash or database failure before commit leaves no partial batch. Individual email outcomes can differ after the commit. Invitation links work independently of email submission. The existing list endpoint and create response return invitation_created and email_status.

After an ambiguous response, the React recruiter can retry the original payload and key during the replay window while the form remains open. After navigation or a reload, the recruiter can reconcile through interview history. API consumers that need to recover across restarts must retain their request key and original payload for replay before the key expires.

| Email status | Meaning |
|---|---|
| queued | Durable outbox row awaiting submission. |
| submitting | A worker has committed its claim and is attempting the provider request. |
| provider_accepted | The provider acknowledged submission with a message ID. This is not evidence of delivery. |
| delivery_unknown | Ambiguous provider response, transport error, stale in-flight job, or historical invitation without an outbox record. |
| delivery_failed | Definitive submission rejection, unavailable mail configuration, or an expired or used invitation before dispatch. |

Workers claim pending rows with SKIP LOCKED and release the transaction before sending. Each invitation uses its stable ID as the basis of the provider idempotency key. Stale or ambiguous sends are marked unknown and are not automatically resent. No delivery webhook is wired, so the API never reports confirmed delivery. [Resend idempotency](https://resend.com/changelog/idempotency-keys) · [Resend event contract](https://github.com/resend/resend-openapi/blob/main/resend.yaml)

## Migration and compatibility

Migration 0002_invitation_outbox adds two tables and indexes. It leaves existing sessions, evaluation reports and interview deadlines in place. Startup uses the existing PostgreSQL migration lock. Deploy the migration before workers use the new routes and drain old workers before enabling the outbox. Avoid mixed releases during invitation creation because older workers still schedule email directly. If rolling back, stop the new dispatcher and retain tables and receipts for later reconciliation. Invitations created before migration retain their historical links and show delivery unknown. There is no destructive down migration.

The stable /candidate.html?token= URL, role/email fields needed for the ready form, and legacy recruiter JSON list contract are retained. An older candidate page still works for interviewing but cannot enable new consent by omission. The updated HTML version adds server-clock handling, consent and manual microphone activation. The HTML recruiter presents the recorded monitoring indicator without traffic-light thresholds. The recruiter React workspace sends batch keys and can show persisted email submission statuses. The backend selects the installed psycopg2 driver for existing plain postgresql:// URLs and honors URLs with an explicit driver. No React candidate app or changes to evaluator defaults, scoring or retrieval were introduced.

## Verification

| Check | Result |
|---|---|
| Backend regression with a dedicated PostgreSQL 18.4 cluster on loopback | 209 passed, including 20 PostgreSQL integration cases. One Redis-dependent case was skipped because isolated Redis was unavailable. |
| Strict TypeScript and Vite production build | Passed. |
| Vitest | 7 passed. |
| Playwright using installed Chrome and a local stub upstream | 12 passed, including the legacy candidate start and resume flow and replay of the original invitation command. |
| Legacy JavaScript syntax and assembled FastAPI smoke | Passed. The API smoke used synthetic configuration and auth and vision stubs because the verification environment lacked the declared runtime packages. It checked the legacy pages, cache and referrer policy, validation redaction and the OpenAPI audio response. |

The PostgreSQL run covered candidate privacy, invalid and expired links, corrupt PDFs, failed start recovery, deadline enforcement, concurrent batch creation and replay, atomic validation, mixed mail outcomes, ownership, duplicate answers, speech failure, pending work and cross-process recovery. PostgreSQL tests used synthetic records. No production databases, live LLM or speech providers, or email services were used.

## Candidate state diagram

```mermaid
stateDiagram-v2
    [*] --> CheckingInvite
    CheckingInvite --> Closed: invalid or expired
    CheckingInvite --> Ready: unused invitation
    CheckingInvite --> Active: resume current turn
    CheckingInvite --> Closed: already terminal
    Ready --> Starting: accepted PDF and candidate info
    Starting --> Ready: recoverable setup failure
    Starting --> Active: first question and persisted deadline
    Active --> Processing: valid turn admitted before deadline
    Processing --> Pending: assessment durably staged
    Processing --> Active: recoverable failure before staging
    Pending --> Active: next turn before deadline
    Pending --> Closed: completed or deadline reached
    Active --> Closed: verified deadline or explicit termination
    Processing --> Closed: deadline reached, no durable answer
```

## React candidate implementation plan

1. Add a feature-local reducer for checking, ready, starting, active, submitting, pending recovery and terminal. Decode the candidate DTO union from OpenAPI and add fixture-driven contract tests before connecting media.
2. Implement invitation and PDF preflight. Explain resume processing, optional observations, device errors and ways to request accommodations. Keep resume text and recordings in memory and clear them after use.
3. Drive controls from turn ID and authoritative server time. Render questions as text irrespective of TTS. Allow explicit recording and typed fallback. Reconcile unknown POST outcomes on reconnect with resume and resume-pending. Show a saved confirmation only after a terminal result.
4. Verify existing invitations, browser clock skew, late answers, device restrictions, keyboard behavior and mobile accessibility against mocked services and isolated PostgreSQL before candidate canary rollout.

## Remaining limits

Rotate or expire invitations operationally as needed and redact bearer links from reverse proxy access logs and telemetry. Archival audio artifacts in the repository are outside the current runtime route and remain available to repository readers. Request size checks inside FastAPI do not replace edge request limits or an isolated PDF parser for adversarial compressed documents. Apply per-origin and per-token abuse controls before broad rollout. Worker clocks should be synchronized. The expiry sweeper runs periodically and lease recovery can delay finalization after process failure. There is no proactive resend or delivery confirmation until a separately authorized, verified delivery integration is available. Genuine camera observations and speech processing have not been validated on physical devices in this phase.
