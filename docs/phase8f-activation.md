# Phase 8F.1 final activation checklist

The text-first pilot stays offline until there is explicit final approval and verified organization-wide Free-plan quota. The application source, archived graph, evaluator defaults, and earlier comparison artifacts remain available. The activation command binds the original strategy and scorer with the separately versioned Phase 8F.1 prompts, disables experimental scoring and question retrieval, and blocks Edge TTS and email dispatch.

## Quota and deadline

- Establish at least **22 GPT-OSS 20B daily requests** and **68,896 daily token reservation units** from the existing organization. This is 60,000 input units plus 8,896 completion tokens. A failed call or ambiguous timeout retains the full debit.
- Verify at least **30 requests/minute and 8,000 combined tokens/minute**, with no separate input/output cap for this configuration. Check that other clients on the same organization will be idle during the run. If separate caps appear, or the available model limits are lower, leave this launcher offline.
- Establish **one Whisper large-v3 request** in the daily and minute windows, and at least **45 audio seconds** in both the hourly and daily windows. One transcription attempt is permitted. Use a 15–30 second recording during the approved pilot. Speech synthesis, email, and provider retries for Whisper are disabled.
- Use authoritative organization usage/reset evidence or verifiable inactivity across the whole organization for at least a full 24-hour quota period, with a buffer and confirmation of any provider-specific reset rules. Published maxima alone cannot establish remaining quota. The official remaining-request header is daily and the remaining-token header is per minute. Neither proves daily token headroom, and no probe requests are needed or authorized. [Groq rate limits and headers](https://console.groq.com/docs/rate-limits)
- Keep the existing **40-minute server deadline**, established once after initialization. Allow at least 61 seconds after the first question appears and between subsequent submissions if needed. The deterministic replay planned about 5–6 minutes of intentional pacing within that duration. Intentional waiting is separate from measured provider and application latency, and takes place between actions. If live payload growth or a retry cannot fit the available window, dispatch stops without moving the deadline. Completed turns and any committed checkpoint remain recoverable under the existing workflow.

The new PostgreSQL ledger binds the fixed pilot identity to one existing synthetic session. A transaction serializes authorization and writes each reservation before the request can reach the provider. The transport consumes that reservation once, and shares the rolling request and token window with every worker. A replacement worker can recover the same session, and a halted pilot remains halted. Malformed and oversized audio is blocked before reservation. The local decoder accepts WebM/Matroska, Ogg, fragmented MP4, and PCM WAV inputs used by the supported flow and verifies up to 16 MiB of uploaded data. Whisper receives only measured 16 kHz mono WAV bytes. The transport verifies those bytes, the model, and the request path. The 45-second cap uses decoded sample count. The packaged decoder runs with local pipes and a timeout.

## Windows PowerShell commands

From the repository root, use the isolated setup in [local Docker development](local-docker-development.md).

```powershell
$compose = @('--host', 'npipe:////./pipe/docker_engine', 'compose', '--env-file', '.env.hirepilot-dev', '-f', 'docker-compose.dev.yml')
docker @compose up -d --wait --no-recreate db redis
.\.venv\Scripts\python.exe -m pip install -r dev\requirements-phase8f.txt
.\.venv\Scripts\python.exe dev\hirepilot.py test -q -rs --tb=short -p no:cacheprovider
```

For an offline rehearsal, start FastAPI with `.\.venv\Scripts\python.exe dev\hirepilot.py pilot-text-rehearsal`. In a second PowerShell window from the repository root, start React.

```powershell
Set-Location frontend_react
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev -- --port 5173 --strictPort
```

The offline backend is at `http://127.0.0.1:8000` and React is at `http://127.0.0.1:5173`. The candidate route is `/app/candidate?token=<private-local-invitation-token>`.

Only after final approval and verified headroom, stop the rehearsal and run the following from the repository root. The migration adds the two pilot tables to `hirepilot_dev` without authorizing a session. Prepare the synthetic invitation through **New invitation** in the offline sidebar after approval. Use role `AI/ML Engineer`, the exact `PILOT_JD` from `dev/phase8f_prompts.py`, and `candidate@example.test`. A job-linked invitation uses the job's question plan and deadline and is ineligible for this benchmark. The candidate uses the generated PDF and name `Taylor Example`. The launcher receives the existing account's key and the local invitation token through hidden interactive prompts.

```powershell
.\.venv\Scripts\python.exe dev\hirepilot.py migrate
.\.venv\Scripts\python.exe dev\hirepilot.py pilot-resume
.\.venv\Scripts\python.exe dev\hirepilot.py pilot-live .\pilot-artifacts\verified-quota.json
```

The quota file is an operator attestation based on authoritative evidence. It contains no key, token, or candidate data. The zero values below show the format and keep the launcher offline. Fill the file only from verified organization evidence. Supply `valid_until` as an ISO 8601 timestamp with timezone offset through which the evidence remains valid.

```json
{
  "chat_requests": 0,
  "chat_tokens": 0,
  "whisper_requests": 0,
  "whisper_day_seconds": 0,
  "whisper_hour_seconds": 0,
  "chat_minute_requests": 0,
  "chat_minute_tokens": 0,
  "whisper_minute_requests": 0,
  "free_combined_tpm_verified": false,
  "valid_until": "1970-01-01T00:00:00+00:00"
}
```

The live timing ledger is written under `pilot-artifacts` without invitation tokens, recordings, résumé text, or credentials. After the approved run, stop the live process and restart `pilot-text-rehearsal` to return to mocked providers. Keep the persisted pilot ledger for the report and for enforcing the one-interview limit.

## Offline browser verification

Use a free Vite fixture port and release any earlier test Vite lock before starting. Run from the repository root after starting the isolated Compose services.

```powershell
Set-Location frontend_react
$env:HIREPILOT_CHROMIUM_PATH = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:HIREPILOT_FIXTURE_SCREENSHOTS = Join-Path (Get-Location) 'test-results\phase8f-activation-screens'
npm.cmd run test:e2e -- --config playwright.phase8e.config.ts --reporter=line --output test-results/phase8f-activation
```

The full-stack fixture creates synthetic invitations in a separate `hirepilot_test` schema. It uses deterministic provider responses and simulated browser microphone behavior. The archived Phase 8E screenshots are kept separately.
