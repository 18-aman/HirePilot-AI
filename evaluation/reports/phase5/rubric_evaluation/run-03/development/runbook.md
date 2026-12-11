# Phase 5C development runbook

## Freeze and comparison

The 15 additional scopes were authored from question text and competency only. Direct questions receive one weighted criterion when further dimensions would reward unrequested detail. For example, precision is the proportion of predicted positives that are true positives. It does not require recall, threshold tuning, or a worked example. Forecasting, Python defaults, and client-timeout scopes are reused exactly from Run-03.

The journal checks the production evaluator, prompt and fixture hashes against Run-03, records a separate hash for the additional scopes, and retains the same model, rubric version, completion cap and sampling configuration. It freezes a common rubric for each paraphrase pair before loading the case answers for scoring. The six Run-03 first runs are reused. The six repeats are new evaluations. The original scores come from the archived Phase 5A development run. Metrics on identical valid case subsets are separate from coverage. All reference labels remain provisional.

## Free-tier quota and resume

The user-reported total was 80,500 of 200,000 tokens. The initial invocation therefore used a 119,500-token balance, counting cached input conservatively. The runner withholds another 1,000 tokens and at least one daily request. Unless supplied a verified daily request balance, its first rubric request must return a remaining-request header before a second request is allowed. It stops on HTTP 429, authentication failure, local allocation limits, or 102 additional requests. Failures with no usage data count their conservative reservation against the batch allowance.

The checkpoint is atomic. A provider request is reserved before transmission. Returned attempts, frozen rubrics, and completed cases are saved separately. On resume the runner can revalidate an already returned payload without issuing a duplicate call. A request interrupted before a response remains conservatively charged and counts toward the two attempts for its rubric or answer. Only one process may use the checkpoint. A normal exit removes the lock. After a crash, verify that no process still owns the lock before moving the stale file.

Inspect the current checkpoint and re-render the reports without contacting Groq:

```powershell
.\.venv\Scripts\python.exe -m evaluation.full_development
```

Resume only after confirming the current remaining balances in the Free organization:

```powershell
$remainingTokens = [int](Read-Host "Current remaining daily tokens from Groq Console")
$remainingRequests = [int](Read-Host "Current remaining daily requests from Groq Console")
.\.venv\Scripts\python.exe -m evaluation.full_development --live --confirm-free-tier --remaining-tokens $remainingTokens --remaining-requests $remainingRequests
```

Use `--batch-requests N` to cap an individual session. The journal enforces the 102-request cap across all sessions. Never pass the original 119,500 balance again without rechecking it. Other organization traffic may reduce the available balance. The conservative minute reservation and deliberate pacing can substantially exceed inference time.

The resumed batch can use the cached GPT-OSS tokenizer for minute pacing with `--tokenizer-pacing`. Install `tiktoken` in the evaluation environment and set `TIKTOKEN_CACHE_DIR` to the workspace cache before using it. This changes the local minute reservation only. Daily accounting still uses the reported token count or the conservative byte-based reservation when usage is missing. The initial checkpoint and actual batch history record which pacing mode was used. [GPT-OSS tokenizer model card](https://deploymentsafety.openai.com/gpt-oss/agentic-tool-use)

## Independent review

Give at least two reviewers only the reference worksheet for the initial scoring round. It contains question, answer, and blank reference score and rationale fields. Reconcile disagreements independently before creating a human-reviewed label sidecar. For semantic review, distribute the semantic worksheet separately. It masks the method and numeric scores, though evidence formatting may suggest the method. Keep the coordinator key private to the reviewer coordinator. Reviewers should explicitly distinguish exact quotations, technical interpretation, question scope, and valid alternative explanations.

Prepare a fresh packet from the latest result snapshot:

```powershell
.\.venv\Scripts\python.exe -m evaluation.development_review_worksheet --output evaluation/reports/phase5/rubric_evaluation/run-03/development/review-final
```

No human-reviewed labels or completed reviews are supplied by this experiment.
