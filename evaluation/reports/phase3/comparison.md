# Phase 3 score integrity and interview reliability

The comparison uses the synthetic Phase 2 baseline at commit `25e0325` on `feature/llm-evaluation`. The baseline reports and both benchmark partitions match that commit.

| Check | Phase 2 | Phase 3 |
| --- | ---: | ---: |
| Passing tests | 32 | 65 |
| Confirmed expected failures | 11 | 1 |
| Original defects resolved | — | 10 of 11 |
| Original mocked report-integrity checks passing | 1 of 2 | 2 of 2 |
| Live GPT-OSS 20B calls | 0 | 0 |

The full Phase 3 suite exited successfully with 65 passing tests and one strict expected failure. Running the original workflow regression file with `--runxfail` produced 11 passes and one failure. After the test clears process-local state, the next answer returns `Session not found`. JavaScript syntax checks, Python compilation, and `git diff --check` passed.

## Resolved defects

| Baseline defect | Verified Phase 3 behavior |
| --- | --- |
| Timeout text entered the scoring pipeline | Both the explicit timeout endpoint and the exact legacy timeout message finalize without invoking the evaluator. |
| Invalid JSON became a zero | An invalid scorecard gets one retry. If both attempts fail, the turn is unscored and the report contains no synthetic rating. |
| Ratings below 1 and above 10 reached the report | Both original out-of-range fixtures now produce unscored turns. Strict validation also rejects coerced types, missing or extra fields, blank feedback, and duplicate keys. |
| Follow-up count stayed at zero | The graph increments on a follow-up, enforces two consecutive probes, and resets when it advances. The question prompt receives the route, competency, previous answer, and assessment feedback. |
| Duplicate answer scored twice | Same-turn retries with the same payload return the cached response. Conflicting payloads receive HTTP 409. Concurrent duplicates and multipart audio replay were tested. |
| Provider failure left the Q&A history misaligned | Turn IDs keep question, answer, and scorecard together. Failed assessments leave previously committed turns intact. |
| Failed start consumed the link | A failed setup leaves the link usable. The same successful start is replayable on the same worker before the first answer advances. |
| Retrying an answer could add a second evaluation | A staged assessment is reused after next-question generation or finalization fails. |
| Report used the failed draft with the retry's rating | The report now contains the successful answer and rating under the matching turn ID. It also preserves a staged assessment when a timeout follows a next-question provider failure. |

## Architectural decisions

- Keep FastAPI, LangGraph, GPT-OSS 20B, and the existing browser screens. LangGraph profiles the candidate and job, builds a five-competency plan, assesses answers, and generates questions. Routing is deterministic from the validated follow-up flag, the plan position, and the probe limit.
- A turn ID identifies a pending question and its eventual answer, scorecard, feedback, and optional parent turn. Per-session locks serialize transitions in a single worker. Same-turn replay is based on the normalized text or the uploaded audio bytes. Regular text and audio requests require the server-issued turn ID.
- Timeout, explicit termination, and proctoring use the same finalizer. The final report preserves unanswered and unscored turns alongside scored turns. The final rating averages scored primary questions with equal weight per competency. Follow-ups remain visible as diagnostic evidence. Partial scores are labeled through `INCOMPLETE`, and sessions with no scored primaries show `N/A`.
- Scorecards get at most two evaluation calls. Speech synthesis failure leaves the text question usable. The worker checks the 40-minute deadline on new answer submissions. The browser sends the timeout event when its timer expires.

## Remaining issues and measurement limits

- Active turn state, idempotency responses, and locks live in one worker. Recovery after worker changes or restarts remains a Phase 4 item. There is no background deadline finalizer for an idle session whose client disappears.
- The tests exercised the production graph and selected FastAPI HTTP and multipart contracts with synthetic providers and a fake database. They did not exercise a real PostgreSQL transaction, browser media capture, deployed traffic, or live speech services.
- The companion run marks live scoring agreement, semantic quality, token use, and provider latency unavailable. Model quality and latency were not compared against the archived baseline.

## Reproduce

```powershell
python -m pytest -q -rxX --tb=short --junitxml=.venv/phase3-pytest.xml
python -m pytest -q --runxfail --tb=short tests/test_workflow_baseline.py
python -m evaluation.run --split development --pytest-xml .venv/phase3-pytest.xml --output evaluation/reports/phase3
git diff --exit-code 25e0325 -- evaluation/fixtures evaluation/reports/development evaluation/reports/heldout
```

The companion [JSON](baseline.json), [CSV](baseline.csv), and [Markdown run output](baseline.md) record the test results and evaluation availability.
