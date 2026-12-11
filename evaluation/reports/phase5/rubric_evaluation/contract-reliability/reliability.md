# Phase 5B.1 rubric generation contract reliability

**Offline results:** 115 tests passed, including 107 deterministic and eight isolated PostgreSQL integration tests. One Redis integration test was skipped because isolated Redis was unavailable. The stored rubric v2 survived a worker switch, duplicate answer replay, and finalization with its evidence intact. No Groq requests were made. No score is reported for any archived rubric response.

The [pre-change taxonomy](failure-taxonomy.md) records the six original failures. The [offline replay results](offline-replay.json) record the validator outcomes after case normalization. The replay inputs copy the six original synthetic payloads into a separate fixture.

| Archived response | IDs safely normalized | Remaining failure after normalization | Disposition |
| --- | ---: | --- | --- |
| Python attempt 1 | 3 | Three missing criterion concepts | Regenerate technical content |
| Python attempt 2 | 3 | Missing prior-context flag under v1. Concept coverage and example or best-practice scope still drift | Assign context policy in the app and reject old draft |
| Forecasting attempt 1 | 3 | Required-concept coverage fails. Multiple weighted criteria reuse the same broad concept | Reject inconsistent content |
| Forecasting attempt 2 | 3 | Coverage fails. A weighted criterion explicitly includes optional concept drift | Reject semantic scope violation |
| Timeout attempt 1 | 4 | An object replaces the alternatives array. One legacy context flag is missing and required scope expands | Regenerate technical content |
| Timeout attempt 2 | 0 | Blank criterion concept. The remaining 40-point weight does not supply missing criteria | Regenerate technical content |

## Revised contract

- Python assigns the question ID, rubric version, criterion IDs, role, seniority, and integer weights. Each configured criterion carries its own anchors. Weights total 100 using equal division with a deterministic remainder. Frozen v1 rubrics remain readable. ASCII ID case and surrounding whitespace can normalize safely, while collisions, invalid values, missing content, and invalid old weights still fail validation.
- The model receives only the question and the configured technical scope. It selects relevant optional notes, accepted alternatives, and misconceptions using three required arrays. It cannot submit scored criteria, weights, context permissions, or application metadata. The application preserves the full configured list of valid alternatives, even if the model selects fewer. Candidate answers and reference scores do not reach generation.
- GPT-OSS 20B is documented to support strict JSON-schema structured outputs. The SDK request now uses that mode for rubric generation. Pydantic still checks types, lengths, duplicate IDs where relevant, and scope membership. The second attempt gets field-specific error codes or a fixed scope message, without echoing response values. There are at most two attempts, with no silent repair of missing technical content. Provider compatibility and live reliability remain untested for this revision. [Groq Structured Outputs](https://console.groq.com/docs/structured-outputs)
- The offline pilot scopes are exact question-and-competency mappings authored from the question text. They are proposed scope definitions, not independently reviewed reference labels or a production-approved catalog. The production graph marks questions without a configured scope as **review required** and keeps the original assessment method available and labeled for those turns. It does not ask the model to invent a scored rubric for an unknown question. A configured scope can enable rubric v2 without changing persistence. The scoring path accepts existing rubric turns and retains Phase 4 concurrency and idempotency controls.

These checks constrain scope and quotation provenance. They do not establish the semantic sufficiency of an assessment. The three pilot scopes cannot establish coverage for other questions or role levels. The full benchmark would require additional reviewed scopes and separate authorization.

## Proposed run-02 pilot — awaiting approval

The pilot uses the same six original/paraphrase development cases on GPT-OSS 20B. Expect **nine requests without retries**, comprising three rubric requests and six answer assessments. The hard cap is **18 requests**, including all retries. Based on the observed run-01 average of about 1,657 tokens per rubric request and the previous planning assumption of 1,800 per assessment, the nominal estimate is **about 15,800 tokens**. Two attempts at those averages would use about 31,500 tokens. Strict-schema generation and rubric-assisted assessment consumption are both unmeasured. The existing Free-tier pacing and token guards remain active.

The proposed command, to run only after approval and confirmation of remaining Free-tier quota:

```powershell
.\.venv\Scripts\python.exe -m evaluation.scoring_baseline --evaluator rubric-v2 --stage pilot --live --confirm-free-tier --output evaluation/reports/phase5/rubric_evaluation/run-02/pilot
```

Require three valid rubrics, all six assessments, no optional-content promotion, and a review of the generated diagnostics and evidence before considering expansion. The revised CLI blocks a rubric-v2 full development run. The Phase 5A baseline, rubric run-01 archives, earlier reports, and original development and held-out fixtures were preserved.
