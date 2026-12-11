# Phase 5B.3 assessment contract reliability

**Offline verification:** 118 tests passed, including 110 deterministic tests and eight isolated PostgreSQL integration tests. Redis integration was skipped because isolated Redis was unavailable. The held-out inventory check and eight held-out scenario instances were excluded to keep that split sealed. All development and other available tests ran. No provider requests were made.

## Findings and implementation

The [pre-change failure taxonomy](failure-taxonomy.md) distinguishes the contract errors from the accepted semantic error. The revised rubric-v2 assessment uses GPT-OSS 20B with a strict JSON schema. Per criterion it returns the existing criterion ID, one anchor choice, evidence and a required explanation. Python derives numeric points and status from that choice. It retains the existing weighted calculation, persisted score shape, follow-up coverage and original evaluator. Previously issued rubric-v1 turns retain their legacy contract.

Absence and contradiction both map to zero but have different meanings. Absence carries no scored quotation and requires an explanation. Contradiction requires a direct quotation from the current answer and a technical rationale for why it conflicts with that specific criterion. Positive anchors require current-answer evidence too. Prior-answer evidence is supplemental and requires explicit permission in the same competency. The prompt requires checking accepted alternatives and acknowledging valid optional or unrelated material without awarding or withholding criterion credit for it. There is no extra LLM verification call.

## Recorded offline replay

| Archived response | Offline result |
| --- | --- |
| Python attempt 1 | Recoverable deterministic inconsistency. The explicit absence and substantive explanation survive projection without the duplicate list. |
| Forecasting attempt 1 | Conflicting judgments require reevaluation. The old score and status select different anchors. |
| Forecasting attempt 2 | Recoverable deterministic inconsistency. The explicit partial anchor and explanation survive projection. Its semantic accuracy was not inferred. |
| Python attempt 2, accepted in run-02 | Technically incorrect assessment requiring reevaluation. The quotation is real, but it gives a valid mitigation and does not contradict the separately scored mechanism. |

The [replay JSON](offline-replay.json) contains classification and provenance results. No archived entry was rescored. None of the four original outputs lacks the main explanation. A separate regression demonstrates that genuinely absent or blank explanations require regeneration.

The actual Python turn now has an offline regression using a mocked, criterion-specific correction. It requires the mitigation to remain valid while the separate missing mechanism is recorded as absent, without specifying an overall expected score. This tests representation and acceptance of the corrected assessment. It does not establish that the live model will choose that interpretation. Verbatim matching authenticates the source of evidence. Neither the strict schema nor matching quotes proves the cited statement contradicts a concept. The prior accepted error can still be structurally represented, so semantic review remains necessary during the pilot.

PostgreSQL tests covered frozen rubric recovery on a second worker, idempotent retry and preservation of criterion evidence in the finalized report. The original evaluator, benchmark fixtures, and archived reports were not changed. No held-out fixtures were opened.

## Proposed run-03 — awaiting approval

Use the same six development cases. Expect **nine requests** without retries: three rubric requests and six answer assessments. The cap remains **18 requests**, including retries. Run-02 used 14,747 tokens across 11 requests. Its first attempts used 11,886 tokens. Allow **roughly 12,000–16,000 tokens** for a no-retry run and approximately twice that if every attempt needs a retry. Schema and prompt overhead can affect actual usage. The existing completion cap, sequential pacing, token guards, and stop-on-rate-limit behavior remain in place.

No verifier was added. An extra model pass would consume another six requests at minimum, with its own inference time, tokens, and rate-limit waits, while offering no independent technical ground truth. First measure the single-call contract and manually inspect the semantic examples.

After explicit approval and confirmation of Free-tier quota:

```powershell
.\.venv\Scripts\python.exe -m evaluation.scoring_baseline --evaluator rubric-v2 --stage pilot --live --confirm-free-tier --output evaluation/reports/phase5/rubric_evaluation/run-03/pilot
```

Require six genuine scores, valid evidence, and an explicit review of alternative-versus-misconception handling before considering a separate development decision. The full development evaluation remains disabled for the revised pilot configuration.
