# Phase 8F live interview report

## Outcome

Stopped at preflight on 13 December 2026, before enabling any live provider. The signed-in Groq Console confirmed the Free plan, but the available usage view did not establish remaining quota for the approved run. It showed organization-wide activity aggregated across December and indicated that data could lag by up to 15 minutes. It did not establish current request, token, and audio balances for each applicable reset window or allow conservative accounting for any recent requests with missing token figures.

| Signed-in check | Finding |
|---|---|
| Billing | Free is the current plan. No billing or plan settings were changed. |
| GPT-OSS 20B organization limits | 30 requests/minute, 1,000 requests/day, 8,000 tokens/minute, 200,000 tokens/day. |
| Whisper large-v3 organization limits | 20 requests/minute, 2,000 requests/day, 7,200 audio seconds/hour, 28,800 audio seconds/day. |
| Selected project | Inherits organization limits. No project-level overrides were shown. |
| Remaining capacity | Unverified. Configured ceilings do not establish capacity remaining after previous usage. |

[Organization limits](https://console.groq.com/settings/limits) · [Project limits](https://console.groq.com/settings/project/limits) · [Organization usage](https://console.groq.com/settings/organization/usage)

## Actual usage and measurements

| Item | Result |
|---|---|
| GPT-OSS 20B | 0 requests, 0 input or completion tokens, 0 retries |
| Whisper large-v3 | 0 requests, 0 audio seconds, 0 retries |
| Edge TTS | 0 syntheses, 0 WebSocket attempts |
| Email | 0 submissions |
| Candidate interview | 0 turns. No invitation was issued and no recording was collected. |
| Performance and quality | No live timings, latency percentiles, question-quality observations, transcription comparison, scorecard or candidate-experience results. |

## Remaining preflight gates

To resume under the existing conditional approval, verify current headroom for 22 GPT requests and the 82,528-unit combined reservation across the relevant daily window, the per-minute admission limits, and one Whisper request plus 45 audio seconds in the applicable windows. Account conservatively for recent usage and requests with missing usage metadata. The account was not queried with an inference probe.

After headroom is established, verify the local database and cache targets, confirm Edge TTS billing requirements, and verify live outbound admission against every attempt, including library retries. The prepared launcher remains offline. The original graph, native PostgreSQL, Supabase, and development interview data were not modified during this attempt.

Voice optimization findings require a measured run. The [pilot plan](phase8f-pilot-plan.md) remains the protocol for the single authorized interview.
