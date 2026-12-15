# Phase 10A candidate voice interview

## Offline rehearsal

From the repository root in Windows PowerShell, start the existing isolated services and the voice rehearsal backend. Stop any earlier HirePilot backend on port 8000 from its terminal before starting a new one.

```powershell
$compose = @('--host', 'npipe:////./pipe/docker_engine', 'compose',
             '--env-file', '.env.hirepilot-dev', '-f', 'docker-compose.dev.yml')
docker @compose up -d --wait db redis
.\.venv\Scripts\python.exe dev\hirepilot.py voice-rehearsal --local-speech
```

Start React in a second terminal.

```powershell
Set-Location frontend_react
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open <http://127.0.0.1:5173/app/> as a synthetic recruiter. Create an invitation with a synthetic role, job description, and an `example.test` candidate email. Open the invitation through the React candidate route using the private link. Enter a synthetic name and upload a text-based synthetic PDF. From the repository root, `.\.venv\Scripts\python.exe dev\hirepilot.py pilot-resume` prepares the synthetic PDF at `pilot-artifacts/phase8f-synthetic-resume.pdf`. Use the device check to grant microphone and camera permission, view the preview and input level, and confirm that the speaker tone is audible. Read the camera disclosure before consenting and starting. With `--local-speech` the rehearsal uses an installed English voice that the browser identifies as local. If unavailable, the interface shows a notice and the written question. Omit the flag to use the labeled offline tone for every question.

For physical-device testing, use headphones for one run and speakers for another. Try a quiet answer, a pause shorter than ten seconds, and a pause that reaches ten seconds. Reload mid-interview and confirm the device check appears before listening resumes and the deadline and saved answer count are retained. Use End test and confirm that preview and microphone capture stop. Check a phone's layout and browser media permissions, keyboard order, and status announcements with a screen reader. Record your browser, operating system, device, and observations. The rehearsal fabricates transcripts.

## Candidate and media flow

The invitation provides employer display name, job title, duration, and server-authorized mode. Standard voice mode requires ready camera and microphone tracks, a speaker check, and explicit camera consent. Permission starts from a button. Authorized invitations can use the existing text and manual recording form. Authorization is deployment-controlled through an invitation-ID allowlist kept out of source control.

On the React frontend origin, existing `/candidate.html` links forward voice-enabled invitations to `/app/candidate`, including in-progress sessions. Ordinary text invitations retain their previous entry point. The offline voice rehearsal supports custom competencies from job-linked invitations. If the first question cannot be prepared, the React form retains the candidate’s entered details for retry.

The voice controller transitions through device readiness, interviewer playback, waiting for speech, recording, silence detection, submission, next question, and completion. A new question owns its audio resources. Epoch checks fence delayed audio and microphone callbacks. The microphone track is disabled during playback. Listening starts as soon as playback ends and turns into recording only after sustained speech. Candidates can think quietly or answer immediately, with no thinking countdown displayed. A submission uploads one finished WAV through the existing turn-ID endpoint. The server currently processes transcription and evaluation in one request, so the UI describes the combined operation. Durable state controls the remaining time and saved answers after refresh.

An AudioWorklet processes mono PCM. Detection uses RMS with initial noise calibration, an adaptive pre-speech noise floor, and browser noise suppression where supported. Onset requires 160 ms of sustained signal and retains about 350 ms of pre-roll. Candidates have ten seconds after playback to start speaking, with a short allowance for detecting speech at the boundary. If no speech is detected, the server records the turn as unanswered and advances without uploading audio, transcribing, or scoring it. Once speech starts, ten consecutive seconds of silence ends the answer. Resumed speech resets that timer. Each question has at most 120 seconds after playback, including initial quiet, and the capture cannot exceed 16 MiB. The original Whisper and scoring path handles spoken answers.

End test is the only action during an uninterrupted proctored question. Reconnection and submission recovery show controls when needed. Confirming End test marks the interview incomplete immediately and keeps saved answers and their earned score. Closing the tab leaves it recoverable until the configured deadline, after which an unfinished interview is marked incomplete. Completing all required turns can finish the interview early with completed status.

Audio stays in memory until submission. Camera preview uses the permissioned stream and the existing consented snapshot path. Ending the test releases local media and closes monitoring. Browser-level camera permission withdrawal also interrupts the standard voice flow. The server blocks fresh answers on standard voice invitations after revocation and permits recovery of previously staged submissions. No media or private invitation links belong in screenshots or test reports.

The proctored voice flow requires browser fullscreen. Leaving fullscreen or switching tabs ends the attempt when the browser reports the event. An ordinary reload can resume the same attempt. Three consecutive server-analyzed frames showing multiple faces also end the attempt. These events mark the interview incomplete, record a factual flag, and preserve earned scores. Repeated missing frontal views prompt the candidate to face the screen. Side-profile observations can be recorded for review. The face detector cannot establish identity, gaze, or intent. Browser signals can be missed during a crash or abrupt disconnect, and camera detections can be affected by lighting, reflections, or faces in the background.

Standard proctored interviews also run MediaPipe Face Landmarker in the browser. The version-pinned JavaScript and WebAssembly come from the installed package, and the versioned Google model is served with the frontend. Local camera checks sample approximately every 350 ms. Four continuous seconds of multiple-face detections end the interview and record `MULTIPLE_FACES_CLIENT`. Head turns of about 12 degrees can trigger a warning after roughly a second. A clear turn of at least 25 degrees sideways or 22 degrees up or down triggers a stronger warning after three seconds and ends the attempt after eight continuous seconds, recording `SUSTAINED_HEAD_TURN_CLIENT`. The timer resets when the face returns, detection is lost, or there is a gap in observations. This is a camera-position rule. It does not identify what a candidate is looking at. The existing server-side camera checks still run if MediaPipe is unavailable. The local model needs no API key.

If both MediaPipe and the server camera detector continuously report no visible face, the candidate receives a stronger warning after four seconds. At twelve seconds, the server ends the interview as incomplete and records `FACE_OUT_OF_FRAME`. A detected face, a disagreement, or a gap of more than five seconds between observations resets the timer. Previously earned scores are preserved. The rule is limited to the standard proctored voice flow.

## Provider configurations

| Configuration | Question playback | Answer transcription |
| --- | --- | --- |
| `dev/hirepilot.py voice-rehearsal` | Labeled local tone and displayed question | Deterministic fixture |
| `dev/hirepilot.py voice-rehearsal --local-speech` | Installed local browser voice and displayed question | Deterministic fixture |
| Normal voice with `HIREPILOT_CANDIDATE_VOICE=local` | Browser voice reporting local service. Written question remains available when none is installed. | Existing deployment transcription provider |
| Normal voice with `HIREPILOT_CANDIDATE_VOICE=server` | Existing per-question audio endpoint. Introductory, transition, and closing speech use a local voice where available. | Existing deployment transcription provider |
| Restricted Phase 8F | Existing text-first benchmark with Edge TTS disabled | Existing one-request, 45-second decoded maximum and zero retries |

The general application defaults to voice off. The proctored React screen uses the ten-second initial window described above. `HIREPILOT_INTERVIEW_COMPANY` supplies the display name. Use the same voice policy and accommodation allowlist across workers. No new database migration is required.

## Limitations

Browser track status reports readiness to the UI. The backend can enforce consent and invitation policy, but cannot attest physical hardware. The energy detector can mistake changing background noise for speech, or miss a low-volume voice near the noise floor. Its threshold and browser media permissions need physical-device validation. Local voice availability and autoplay vary by browser. The rehearsal does not measure recognition accuracy or live voice quality.

## Verification and screenshots

- 269 backend tests passed through the isolated launcher, including the PostgreSQL and Redis integration tests.
- 18 Vitest tests and 22 mocked Chromium tests passed. Strict TypeScript validation and the production build passed.
- Full-stack Chromium scenarios use isolated PostgreSQL and Redis and deterministic providers. The voice scenario covers permission denial and retry, a device setup accessibility audit, speech at the ten-second boundary, fan-like background noise with no audio upload, silence-based submission, the two-minute cap, and recovery after a camera interruption and refresh.
- The archived interview graph's SHA-256 remained `a267fee0682bc3a19a9a3ba5fcfcb390768e45744e9a958574eb44bb35ca9434`.

[Synthetic device check](phase10a-screenshots/voice-device-check.png) · [Synthetic waiting-for-speech stage](phase10a-screenshots/voice-thinking.png)
