# Phase 8D React candidate interface

The React candidate route is `/app/candidate?token=<invitation-token>`. For evaluation, use an existing invitation token from the isolated development database. Recruiter-generated links and previously issued `/candidate.html?token=...` URLs continue to use the HTML candidate interface. The legacy recruiter frontend also remains available.

The candidate route has no recruiter auth context. Its API client uses the Phase 8C candidate endpoints and decodes the invitation, ready, active, pending and terminal responses at runtime. Requests omit credentials, disallow redirects and disable referrers and response caching. Question audio is restricted to the path for the current session and turn. Drafts, extracted text and recordings stay in memory.

The page handles invalid or expired links, resumable interviews and historical terminal states. It validates and uploads the PDF before starting, asks the server to reconcile an uncertain start, and starts the countdown from the persisted server deadline. Visibility and network changes refresh the session. An early timeout rejection rebases the countdown, and terminal confirmation comes from the server.

Candidates can read each question, request playback, type an answer or manually record and submit audio. The client serializes mutations in a tab, keys answers by turn ID, and checks durable state before replay. If the original request committed and the response was lost, the current turn and saved answers come from resume. If assessment was checkpointed, the candidate can finish it without re-uploading. If the request never reached the server, the original text or recording remains available for retry while the page remains open. Reloading discards unsent drafts and recordings.

Camera consent is optional and defaults off. Explicit enablement opens a local preview and makes occasional bounded frame requests while the tab is visible. Withdrawal stops local capture immediately and updates persisted consent. Device denial or playback failure leaves typed answers available. The instructions direct candidates to their recruiter for accommodations. The existing backend treats observations as review context and keeps scoring and disposition independent of device signals.

The staged React route uses the same proxy and history fallback as the recruiter workspace. Keep both candidate entry routes available through canary and rollback. No additional database migration is required. The local setup and offline launcher are documented in [Isolated HirePilot development](local-docker-development.md).

## Verification

- Strict TypeScript and the Vite production build passed. Vitest passed 10 tests, including candidate deadline and transport checks.
- Chrome Playwright passed 20 tests, including eight candidate cases and the existing recruiter and legacy candidate regressions. Candidate cases used local mocked endpoints and simulated devices. Coverage included malformed and expired links, PDF retry, an unconfirmed response, recovery after commit and refresh, clock skew, consent withdrawal, audio upload, and keyboard and 320-pixel layout checks.
- All 210 backend tests passed using the existing isolated PostgreSQL and Redis setup, with synthetic fixtures and offline providers.

Real microphones, cameras, and mobile Safari were outside this verification. Browser tests exercise the frontend against mocked routes. PostgreSQL and Redis durability are covered by the separate backend integration suite.
