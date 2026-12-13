# Phase 8F quota and outbound preflight

**Status — keep the launcher offline.** The account is confirmed Free. Available records cannot establish account-wide headroom, the current conservative admission rule cannot fit the initialization burst, and Edge TTS billing and wire-attempt requirements are unresolved. This review made no provider requests, invitations, recordings, email submissions, or account changes.

## Limits and reset windows

| Model | Requests | Tokens | Audio |
|---|---|---|---|
| GPT-OSS 20B | 30 RPM and 1,000 RPD | 8,000 TPM and 200,000 TPD | — |
| Whisper large-v3 | 20 RPM and 2,000 RPD | — | 7,200 seconds/hour and 28,800 seconds/day |

These published Free-plan ceilings match the earlier signed-in organization view. The selected project inherits them. A split input/output minute limit, when present, must be checked separately. Groq documents `x-ratelimit-remaining-requests` and `x-ratelimit-reset-requests` as **RPD**. The corresponding generic token headers describe **TPM**, so a token reset is not evidence that TPD has reset. The signed-in dashboard uses UTC and warns that activity can lag by 15 minutes. A dashboard date boundary does not prove that all limits have reset. [Official Groq rate limits](https://console.groq.com/docs/rate-limits)

## Local usage audit

At the 13 December 2026 preflight, the 24-hour lookback began around 13:00 IST on 12 December. The live archives below were produced or already present in the repository on 11 December. Most contain a run timestamp rather than per-request timestamps. The Run 03 checkpoint has no per-attempt timestamps, but its unchanged contents were already committed at 12:26 IST on 11 December. The reports tree was last committed at 15:07 IST that day. No newer genuine provider ledger was found in the inspected workspace. Phase 8F rehearsal calls were mocked.

| Unique GPT-OSS 20B archive | Attempts | Missing token totals | Reported tokens | Full reserves charged for missing totals |
|---|---:|---:|---:|---:|
| Original pilot Run 01 | 6 | 0 | 5,509 | 0 |
| Original development Run 01 | 43 | 1 | 37,046 | 4,040 |
| Rubric pilot Run 01 | 6 | 0 | 9,943 | 0 |
| Rubric pilot Run 02 | 11 | 0 | 14,747 | 0 |
| Rubric pilot Run 03 | 13 | 2 | 18,781 | 12,556 |
| Rubric development Run 03 | 63 | 14 | 59,968 | 79,656 |
| **Total** | **142** | **17** | **145,994** | **96,252** |

All failed or ambiguous attempts count as requests. Missing token totals were charged their full recorded reservations, producing a conservative historical tally of **242,246 tokens or reserved units**. The development checkpoint and results repeat the same 63 rows, and reused pilot rows were counted at their source only. The total covers archived activity, not a single quota window.

The upper bound **attributable to these local archives** in the current 24-hour lookback is zero requests, zero tokens, and zero Whisper seconds. The records cannot bound requests from other keys, projects, the Playground, or activity that was never recorded locally. Account-wide headroom remains unverified.

### Establishing a fresh window without a probe

1. If authoritative counters and resets are available, verify the selected Free project has at least 22 GPT requests and 82,528 conservatively reserved units across the relevant daily windows. Verify one Whisper request and 45 audio seconds in the applicable windows, and check minute admission independently.
2. Otherwise, pause every request producer sharing the organization limits. Start the clock at the latest possible request or the verified account-wide pause if older timestamps are unknown. Wait **at least 24 hours and 15 minutes of verified inactivity**. A full day covers a daily reset or rolling lookback, and the additional 15 minutes covers the documented dashboard delay. The shorter minute and Whisper hourly windows also clear during that time. Restart the clock if another request might have run, and keep other producers paused during the pilot. Midnight or an empty local log alone is insufficient.

## Groq outbound enforcement

The existing GPT and Whisper clients already set SDK `max_retries=0`. The new guarded transport is prepared for future activation and is **not wired into the offline launcher**.

- It also sets connection retries to zero, disables redirects and environment proxies, and allows only POSTs to the approved HTTPS endpoints. A reservation issues one permit, consumed before outbound transport. An SDK retry cannot reuse that permit, even if SDK retries are deliberately enabled in a test. An application-level retry must obtain its own reservation.
- The chat guard checks the actual payload's model, input reservation and `max_completion_tokens=1024`. It reserves prompt and completion capacity before invoking the delegate and checks the rolling minute again immediately before transport. It retains reservations on failures or missing metadata and halts on usage above the reservation. The ceilings are 22 chat attempts, 60,000 input units, and 22,528 completion tokens.
- Whisper has one permit and a 45-second admission check. The guard requires a trusted server-side media duration reader. That reader still needs to be wired and validated against browser recordings before activation.
- These are pre-dispatch controls for the guarded path, exercised with the installed SDK over a mock transport. The live adapter, single-invite binding and restart-safe admission still need validation before any live startup.

[Groq SDK retry documentation](https://github.com/groq/groq-python#retries)

## Minute feasibility and deadline

The offline replay used the original graph, synthetic résumé and job description, deterministic provider responses, and the current UTF-8 byte-and-framing admission rule.

| Request boundary | Calls, no retry | Combined reserved units | With one assessment retry |
|---|---:|---:|---:|
| Initialization and first question | 5 | 13,333 | 13,333 |
| Answer 1 and next question | 2 | 6,514 | 10,074 |
| Answer 2 and follow-up | 2 | 6,776 | 10,350 |
| Answer 3 and next question | 2 | 7,186 | 10,923 |
| Answer 4 and next question | 2 | 7,160 | 10,718 |
| Answer 5 and next question | 2 | 7,353 | 10,904 |
| Final answer and local report | 1 | 3,470 | 7,016 |

The no-retry rehearsal reserved 35,408 input units and 16,384 completion tokens. Setup reserves **13,333 against 8,000 TPM**, including 8,213 input units alone. Lowering completion caps alone would still leave setup over the limit. The no-retry answer groups fit an empty minute. An assessment retry makes the first five groups exceed it. These are guard measurements, not claims about Groq's actual tokenizer or generated output.

The current guard therefore cannot complete the planned run safely, even with fresh daily headroom. Validate a model-aware estimator with conservative framing headroom and replay setup and retries under the revised guard. If needed, consider pacing across separate server requests. Neither change was applied. The browser timeout is 30 seconds, and the persisted interview deadline is 40 minutes from successful initialization. Spacing whole answer actions by a minute would take roughly six minutes if each action fit its own window. It cannot fix an action that is too large. The guard stops instead of sleeping inside an active request or extending the deadline.

## Edge TTS

Installed `edge-tts` 7.4.2 documents keyless access to Edge's online speech service. Microsoft documents Read Aloud as a browser feature. Neither establishes a billing or usage commitment for direct access by this Python client. Free use for this exact integration remains unverified. [edge-tts documentation](https://github.com/rany2/edge-tts) · [Microsoft Edge Read Aloud](https://www.microsoft.com/en-us/edge/features/read-aloud)

Installed-source inspection and offline simulation showed two default early-close retries and a separate 403 recovery per text chunk. A single chunk can enter the stream four times. Even with `max_retries=0`, a 403 can cause a second stream entry. The installed aiohttp 3.14.5 WebSocket layer follows redirects by default, and Edge TTS does not turn that off. Four stream entries are therefore not a hard cap of four actual handshakes. The 24-handshake ceiling remains unverified.

Keep the original Edge benchmark blocked until service terms and billing are established and a supported transport meters every handshake and controls redirects. A **separately approved GPT and Whisper pilot with text questions** could omit Edge TTS, with synthesis timing and voice quality explicitly outside its scope. No benchmark configuration was changed.

## Offline verification

206 non-integration backend tests passed, including six new transport and Edge retry cases. The 21 database integration cases were deselected. The original graph still matches its archived SHA-256. No application server or provider was started.
