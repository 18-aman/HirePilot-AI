# Phase 10 · Live AI and manual product testing

Major feature development is frozen. The manual rehearsal uses the existing Phase 8F text-first launcher, with deterministic question and assessment responses, local audio validation, a synthetic transcript, and disabled question synthesis and email. Preserve the original graph, scoring, deadline enforcement, and production provider settings.

## Local setup and first checks

Run from the repository root in PowerShell. If the rehearsal servers are already running, open the React URL directly.

```powershell
$compose = @('--host','npipe:////./pipe/docker_engine','compose','--env-file','.env.hirepilot-dev','-f','docker-compose.dev.yml')
docker @compose up -d --wait --no-recreate db redis
.\.venv\Scripts\python.exe dev\hirepilot.py pilot-text-rehearsal
```

In a second PowerShell window from the same root:

```powershell
Set-Location frontend_react
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

React uses `http://127.0.0.1:5173/app/` and FastAPI uses `http://127.0.0.1:8000`. Use the prepared synthetic PDF at `pilot-artifacts/phase8f-synthetic-resume.pdf`. If the file is missing, `.\.venv\Scripts\python.exe dev\hirepilot.py pilot-resume` generates it.

Actual automated checks on the running local rehearsal returned `200` from FastAPI health, the React route, and health through the Vite proxy. The unauthenticated recruiter summaries endpoint returned `401`. Chromium rendered the recruiter login redirect and showed the missing-invitation message on the opt-in candidate route. The isolated PostgreSQL target is `hirepilot_dev`, PostgreSQL 15.20 on `127.0.0.1:5433`, with migrations `0001`–`0006`. Redis responded on `127.0.0.1:56379`. The pilot and outbound reservation tables each contained zero rows. The complete backend suite passed **265 tests**, including PostgreSQL and Redis integration and the new compatibility case for job-linked invitations. These are automated observations.

## Recruiter and candidate walkthrough

1. Register a synthetic recruiter at `/app/register`, for example `phase10-recruiter@example.test`, with a unique local test password. Sign out and back in. Inspect the overview and the recruitment metrics before creating records.
2. Create and activate a job named `Synthetic AI/ML Engineer — Phase 10 rehearsal`. Use an AI/ML description such as “Build and test Python models and reliable inference services.” Enter `Python correctness`, `ML validation`, `Model metrics`, `Reliable services`, and `Model monitoring` as five separate competency lines. Use a 40-minute duration. These exact competency labels are supported by the existing deterministic rehearsal questions.
3. Create `Taylor Example` (`phase10-candidate@example.test`) under **Candidates**. Link the profile to the active job, then issue an invitation from the application. This job-linked invitation is for offline product testing. Keep the invitation bearer link private.
4. Copy the issued link and open a private window in the same local browser. Change only `/candidate.html` to `/app/candidate`, retaining the query string. Confirm the opt-in welcome page. Upload the synthetic PDF, enter `Taylor Example`, and opt into the camera only if testing consent. Start the interview. The deadline comes from the server; refreshing does not restart it.
5. Answer the first question in text, then refresh when the next question appears. Check that the question, saved answer history, and remaining time are consistent. To exercise a follow-up, start the validation answer with `I would randomly split the rows`. For the recorded answer, speak for 15–30 seconds and submit one recording. The offline transcript is deterministic and cannot establish transcription quality. Use text for the other responses, finish the interview, and check the completion screen.
6. Return to the recruiter window and open the persisted report from the candidate profile or interview history. Check that the transcript, competency results, and final score appear. From Job Details, open **Compare candidates** and explicitly select the completed attempt. To see missing-evidence behavior side by side, associate an optional second synthetic profile with the same job and leave it without an interview. The workspace presents assessment evidence and recruiter decisions separately.

## Physical-device checklist and observation record

| Check | What to observe | Tester result |
|---|---|---|
| Microphone | Allow or deny access, record a short synthetic answer, check that the microphone releases after stop, and submit one recording. Confirm typed answers still work after denial. The app does not replay your own recording. For a separate hardware playback check, use your OS recorder with synthetic words. | Awaiting your observation |
| Camera | Opt in on setup, allow permissions, and check the local preview. Aim at a blank test card. Withdraw consent, then reload to confirm the camera stays off. | Awaiting your observation |
| Mobile browser | Check the welcome page, PDF picker, keyboard, timer, answer submission, and reload recovery in portrait and landscape. The running loopback URL serves this computer only. Physical phone access requires a separately approved private HTTPS setup. Browser emulation remains an optional layout check. | Awaiting your observation |
| Keyboard | Tab through login, the recruiter sidebar, forms, comparison, and the candidate controls. Check visible focus, dialog Escape, and focus restoration. | Awaiting your observation |
| Screen reader | Check form labels, error and submission announcements, question focus, timer warnings, and comparison table headers. | Awaiting your observation |

Record the browser, OS or device, observed behavior, and any error wording. Omit links, tokens, credentials, and media. No personal tester observations, physical-device results, or real screen-reader results have been received. The lack of in-app recording playback and the loopback-only mobile access are confirmed product-testing limitations.

## Live pilot status and compatibility

**Pending.** There is no verified organization-wide quota snapshot. The account's published limits or earlier Free-plan confirmation cannot establish the remaining allowance. This phase makes no provider probes and leaves the live launcher inactive. The next live gate is authoritative organization-wide evidence for the existing Free account, followed by your explicit final approval. [Existing activation runbook](phase8f-activation.md)

The job workflow added after Phase 8F can issue a job-linked invitation with the same role, description, and email as the pilot while changing question planning and duration. The activation check now rejects job-linked invitations before reading an API key or authorizing the pilot. Use the sidebar's ad hoc **New invitation**, with the exact reviewed data from the corresponding runbook, for any later approved pilot. The isolated regression confirms both the eligible and ineligible cases without creating a pilot ledger row. No architecture, provider budget, or database changes were required.

The approved envelope remains one synthetic interview, up to six turns and 22 GPT-OSS 20B attempts, 60,000 reserved input units and 8,896 reserved completion tokens. It permits one Whisper large-v3 request with a 45-second decoded limit and zero retries. Edge TTS and real email are excluded. The interview uses the existing 40-minute deadline. The runbook requires headroom for all daily reservations, the existing 8,000 combined TPM window, and the Whisper request and audio windows.

## Measurements and deployment handoff

No live provider timing, token usage, question-quality, or transcription-quality results are available. If the single pilot proceeds, capture initialization and each question, transcription, evaluation, and end-to-end answer-submission interval, with actual token use and intentional pacing reported separately. Check relevance, correctness, follow-ups, the transcript against the synthetic spoken answer, and score and report integrity. Evidence from one interview cannot establish hiring effectiveness.

No voice latency bottleneck has been demonstrated. Browser-native speech synthesis, asynchronous generation, and streaming remain separate possible evaluations after measurement. The existing Edge TTS implementation remains available outside the controlled pilot.

Close the manual and device checks with your observations, then move to deployment readiness. Until quota and approval are available, the live benchmark and its provider-performance findings remain pending.
