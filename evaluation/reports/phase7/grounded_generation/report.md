# Phase 7A grounded question generation evaluation

**Pilot status.** Prepared and blocked before provider use. Corpus 6a.1 contains 18 notes, with zero independently approved chunks. The preflight found that none of the six pilot scenarios can proceed with reviewed evidence. Live questions, comparative quality, citations, production latency, usage and model-specific failure rates are unavailable. No provider requests or judge calls were made.

## Architecture and protocol

The development fixture contains 36 synthetic scenarios across nine domains. It covers primary questions, follow-ups, previously asked questions, multiple competencies, and under-specified or unsupported requests. Six primary scenarios span Python, data structures and algorithms, machine learning, software engineering, DBMS and SQL, and networking. The future generalization split is reserved separately and contains no cases.

The paired runner constructs one synthetic interview state per scenario and sends it through the existing production question-generation nodes. A uses the original prompt and B uses the grounded prompt, reviewed MiniLM/FAISS evidence and the improved scope gate, with correction disabled. Both arms use the same GPT-OSS 20B model ID, completion cap, and provider defaults. Prompt and response contracts differ as required by the two existing implementations. In particular, the original primary prompt receives the full synthetic job description; the grounded primary prompt uses the target scope and eligible passages, and does not directly include all job-description requirements. This comparison is end-to-end, including that context difference. Multi-competency and unknown competency fixtures may intentionally produce fallbacks because the production competency resolver is conservative.

The runner records prompt hashes, provider-returned model and fingerprint when available, corpus and vocabulary fingerprints, retrieved source IDs and digests, fallback reasons, attempt status, usage, generation and retrieval latency, and intentional pacing. The original scorer, production generation defaults, corpus, existing fixtures, and prior reports are preserved.

## Independent review

Reviewers first use the corpus worksheet to independently score every note and check claims, technical alternatives, attribution, license, currentness, role alignment, and draft aliases. The adjudicator records the review ticket for the exact digest. Approved content goes in a new deployment-owned corpus manifest. The benchmark corpus remains unreviewed. The approved vocabulary JSON must contain aliases, acronyms, and a real review_record. If reviewing reveals that a note needs a content change, version it and freeze a new experiment before generation.

The coordinator randomizes scenario order and within-scenario order using opaque IDs. Reviewers receive only synthetic requirements, prior questions and answers, and the generated question. No method, scores, citations, or source evidence appears in the initial packet. After the initial judgments are submitted, distribute the separate evidence packet so reviewers can map each extracted claim to a source. Keep the key and raw result file with the coordinator. If the two methods reveal their style or wording, blindness may be imperfect. Preserve both initial judgments and adjudication notes.

- [Corpus review worksheet](corpus_review_worksheet.md)
- [Blinded pilot worksheet](blinded_comparison_worksheet.md)
- [Six-scenario preflight result](pilot_preflight/preflight.json)
- [Offline budget estimate](pilot_budget.json)

## Metrics and safeguards

| Metric | Evidence and denominator |
|---|---|
| Relevance, technical correctness, clarity, difficulty | Independent adjudicated 0?3 grade per question. Compare paired deltas only for scenarios with both reviewed answers. Report missing pairs. |
| Competency coverage | Required competencies actually probed divided by assigned competencies; use adjudicated competency labels. |
| Unsupported requirements, false premises | Count explicit mandatory requirements judged unsupported or out of scope. Count incorrect premises among premises with a verdict. Track optional concepts promoted to mandatory separately. |
| Citation validity | Deterministic agreement on a reviewed source ID, content digest and exact quote. Unavailable for questions with no citations. This does not establish entailment. |
| Citation support and faithfulness | Adjudicated supported citations divided by reviewed citations. Supported factual or technical claims divided by claims with evidence verdicts; omit unavailable verdicts and show the denominator. |
| Context precision and recall | Unique retrieved-ID overlap with provisional or reviewed IDs, divided by retrieved or reference ID count respectively. Empty retrieval gives recall zero when references exist. Precision without a retrieved context and metrics without positive references are unavailable. |
| Duplication and diversity | Exact normalized repeat against scenario history. Unique normalized questions divided by generated questions. These checks do not measure semantic duplicates. |
| Grounded success and ungrounded fallback | Cited reviewed output with valid provenance, or explicitly labeled original generation after failed grounding, divided by evaluated B rows. Report reviewed-question fallback and failed outputs separately. |
| Errors and timing | Attempts include failed provider calls. Sum available tokens and count attempts with missing usage. P50/P95 use measured generation and retrieval samples separately. Pacing is recorded per attempt. |

Tests verify unsupported-citation rejection, duplicate detection, unreviewed-source and malicious-passage fallback, and durable retrieval identity under the original evaluator. The production gate filters eligible sources and validates quotations but cannot prove that a question's technical premises or mandatory requirements are supported. The claim worksheet and adjudicated metrics expose these defects before any rollout. They do not alter scores or hiring decisions.

## RAGAS compatibility

The optional adapter targets the documented IDBasedContextPrecision and IDBasedContextRecall APIs with a SingleTurnSample carrying retrieved_context_ids and reference_context_ids. It uses no judge and no paid API. Local custom ID metrics remain available even without RAGAS installed. RAGAS was not installed in this environment, so its optional runtime path was not exercised. The unavailable-reference behavior was tested.

Conventional answer relevance and answer correctness metrics expect a response to a question. Here the output is the interview question. For a possible future judge-assisted faithfulness experiment, map user_input to the scenario's technical request, response to extracted factual premises and substantive requirements, and retrieved_contexts to the eligible passages supplied to generation. Never treat the generated interrogative as a reference answer. Use independent reviewers to establish authoritative claim verdicts. Phase 7A uses no LLM-assisted judgments. [RAGAS context precision](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/context_precision/) [RAGAS context recall](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/context_recall/) [RAGAS faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/)

## Pilot commands and budget

Run the offline preflight with a fresh directory. After actual corpus and vocabulary approvals, confirm the organization is on the Free tier and verify remaining quota in its console. A future run requires separate authorization. Use the existing securely loaded GROQ_API_KEY in the process environment; the runner does not load dotenv or print credentials.

```powershell
.venv/Scripts/python.exe -m evaluation.question_generation.pilot --out .venv/phase7a-preflight

# Future use only after review approval, live authorization and quota verification.
$env:HF_HOME="$PWD/.venv/phase6-hf"
$env:HF_HUB_OFFLINE='1'
.venv/Scripts/python.exe -m evaluation.question_generation.pilot --out .venv/phase7a-approved-run --corpus path/to/approved-corpus --reviewed-vocabulary path/to/approved-vocabulary.json --execute-approved-free-tier --confirmed-remaining-free-tokens <verified-number> --confirmed-remaining-free-requests <verified-number>
```

Expect 12 requests. Allow up to six extra fallback generations and no automatic provider retries, for a strict maximum of 18 requests. The prepared prompts serialize to about 15.5 KB across 12 expected requests. A rough 3?5 bytes/token yields 3.1k?5.2k input tokens, with up to 9,216 completion tokens at the configured cap. The maximum output allowance at 18 requests is 13,824 tokens. These are estimates and limits; no billable or actual usage was observed. The conservative reservation requires at least 72,000 confirmed daily tokens and 18 requests remaining. The current published GPT-OSS 20B limits are 30 requests/minute, 1,000/day, 8,000 tokens/minute, and 200,000/day. The pilot wrapper uses 35 seconds between starts and reserves up to 4,000 tokens per call. It stops on provider denial or rate limiting. Account activity from other clients is outside the runner's control. RAGAS judge calls required: zero. [Groq rate limits](https://console.groq.com/docs/rate-limits)

## Tests

177 tests passed, including 12 real isolated PostgreSQL integration checks and 165 other checks. Two checks were skipped. Redis had no isolated service configured, and the held-out scoring inventory check was disabled by development-only mode. Question generation and malformed-response recovery were exercised with mocked providers. No live generation or independent technical labels exist for this report.
