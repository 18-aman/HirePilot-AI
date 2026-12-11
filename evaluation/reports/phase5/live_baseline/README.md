# Phase 5A protocol and interpretation

No provider requests were made for the checked-in reports. Paid calls were declined, the process had no configured Groq credential, and a no-charge quota could not be verified. The pilot lists six planned cases. The development report lists 36 first runs and six planned repeat evaluations. Blank scores mean the cases did not run. Rates without observations are unavailable.

The local regression run passed 77 tests, including seven isolated PostgreSQL integration tests. One Redis integration test was skipped. The evaluator, benchmark fixtures, and previous reports match commit `1f1da69`.

## Production parity

The harness executes the body of Phase 4's `backend/agents/graph.py:evaluate_response` through the existing dependency-injection loader. It substitutes only the metered client and uses the same scorecard class. It sets the production SDK timeout of 30 seconds, disables SDK retries, and leaves sampling at provider defaults. The evaluation node can make two attempts per evaluation. The recorded hashes identify the evaluator source, prompts, schema, and immutable development fixtures. Commit `1f1da69` preserves the Phase 4 evaluator and configuration for a later held-out comparison.

This measures isolated answer scoring. Each fixture supplies a synthetic job context and a single answer. The production evaluator receives no preceding turn in these cases. Context retention and seniority effects cannot be isolated with this batch. The synthetic reference scores are provisional and do not establish technical truth or candidate readiness.

## Run locally with a confirmed no-charge quota

The harness reads only the selected `GROQ_API_KEY` value from the project dotenv configuration, with the process variable as a fallback. It prints only availability in check mode. Verify that the key's organization and project in Groq Console are on the Free plan and have sufficient quota before using `--confirm-free-tier`. The flag records your confirmation. The harness cannot independently verify billing from a key.

```powershell
python -m pip install -r evaluation/requirements.txt
git diff --exit-code 1f1da69 -- backend/agents/graph.py backend/agents/prompts.py backend/agents/scorecards.py evaluation/fixtures
python -m evaluation.scoring_baseline --check-credential
python -m evaluation.scoring_baseline --stage pilot --live --confirm-free-tier --output evaluation/reports/phase5/live_baseline/pilot
if ($LASTEXITCODE -eq 0) {
  python -m evaluation.scoring_baseline --stage development --live --confirm-free-tier --pilot-report evaluation/reports/phase5/live_baseline/pilot/results.json --output evaluation/reports/phase5/live_baseline
}
```

The pilot includes original and paraphrased answers for one correct, one partial, and one incorrect case. It uses at most 12 requests. It must complete with all six scores before the development run can reuse those results, add 30 first evaluations, and repeat the six pilot cases. The second stage can make at most 72 additional requests, for a combined cap of 84. Requests run sequentially, with a minimum of three seconds between starts. Quota is shared with other account traffic and token limits may bind first. Authentication or rate-limit responses stop further requests. At 500 input and 1,000 output tokens per call, the full cap would cost approximately US\$0.03 at the listed rates on a paid plan. The request cap does not fix token spend. [Groq model pricing](https://console.groq.com/docs/models)

## Review actual outputs before changing the evaluator

MAE, RMSE, quadratic-weighted κ, exact agreement, and within-one agreement use valid first-run score pairs. The reports count missing first runs and incomplete repeat and paraphrase pairs separately. Repeat and paraphrase deltas use only complete pairs. Structured validity is measured per returned response, unresolved evaluations per initiated evaluation, and provider errors per request. Signed score differences can triage overestimates and underestimates against the provisional labels.

Human review is required to determine whether feedback is unsupported, technically false, or unfair to a valid alternative. Review the answer, question, and feedback together and record the evidence for each judgment. To assess context use or seniority, create paired cases that differ only in the supplied history or role level. This run has no such annotations or controlled pairs, so it makes no empirical claims about those behaviors.

## Proposed Phase 5B

1. With technical reviewers, define question-specific criteria, observable evidence, partial-credit anchors, and valid alternative solutions. Lock competency weights and seniority expectations before evaluation.
2. Ask the evaluator to produce criterion decisions and quote supporting answer spans or mark evidence missing. Validate spans against the answer and preserve explicit unscored outcomes. Use parent-turn evidence only when the criterion and question permit it.
3. Compute criterion, competency, and overall scores deterministically from versioned weights and anchors. Keep follow-ups diagnostic by default, and expose missing competency coverage beside any partial score.
4. Calibrate against independently scored and adjudicated development answers. Compare error, ordinal agreement, repeat and paraphrase drift, missing outcomes, and reviewed evidence errors against the frozen scorer. Freeze the rubric, prompts, thresholds, and selection criteria before using the held-out split for a final comparison.
