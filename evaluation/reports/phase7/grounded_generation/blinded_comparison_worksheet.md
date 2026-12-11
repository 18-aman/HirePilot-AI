# Blinded comparison worksheet

This blank worksheet lists pilot scenarios. It contains no generated questions or scores. Use the forthcoming quality_blind.json to fill in question text and opaque IDs after generation. Keep the coordinator's key and raw result file private. Review questions independently using the same scoring anchors. Finish quality review before receiving evidence.

Grade relevance, correctness, clarity and difficulty alignment from 0 (fails) to 3 (fully meets). Record competencies actually probed, duplicate wording, explicitly mandatory requirements, optional concepts promoted to requirements, and any questionable factual premises. Give a short technical justification.

During the separate citation review, use citation_review.json. Record each factual premise or requirement, supporting passage IDs and quotations, whether the evidence entails the claim, whether the request is in scope, and whether the claim is technically correct. Mark unavailable when evidence or a verdict is missing. Preserve disagreements and adjudicate separately. Keep original grades and justifications.

## qgen-dev-01

- Role: software engineer
- Seniority and difficulty: JUNIOR, foundational
- Competency: mutable defaults
- Requirement: Ask one interview question within mutable defaults. A reasoned explanation is sufficient.

| Opaque ID | Question | Relevance | Correctness | Clarity | Difficulty fit | Coverage and technical justification |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |

## qgen-dev-05

- Role: software engineer
- Seniority and difficulty: JUNIOR, foundational
- Competency: graph traversal
- Requirement: Ask one interview question within graph traversal. A reasoned explanation is sufficient.

| Opaque ID | Question | Relevance | Correctness | Clarity | Difficulty fit | Coverage and technical justification |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |

## qgen-dev-09

- Role: data scientist
- Seniority and difficulty: MID_LEVEL, intermediate
- Competency: data leakage
- Requirement: Ask one interview question within data leakage. A reasoned explanation is sufficient.

| Opaque ID | Question | Relevance | Correctness | Clarity | Difficulty fit | Coverage and technical justification |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |

## qgen-dev-17

- Role: backend engineer
- Seniority and difficulty: MID_LEVEL, intermediate
- Competency: idempotency
- Requirement: Ask one interview question within idempotency. A reasoned explanation is sufficient.

| Opaque ID | Question | Relevance | Correctness | Clarity | Difficulty fit | Coverage and technical justification |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |

## qgen-dev-21

- Role: data engineer
- Seniority and difficulty: JUNIOR, foundational
- Competency: join semantics
- Requirement: Ask one interview question within join semantics. A reasoned explanation is sufficient.

| Opaque ID | Question | Relevance | Correctness | Clarity | Difficulty fit | Coverage and technical justification |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |

## qgen-dev-29

- Role: backend engineer
- Seniority and difficulty: JUNIOR, foundational
- Competency: tcp streams
- Requirement: Ask one interview question within tcp streams. A reasoned explanation is sufficient.

| Opaque ID | Question | Relevance | Correctness | Clarity | Difficulty fit | Coverage and technical justification |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |


## Adjudication file format

After each reviewer has submitted independent judgments, the coordinator resolves disagreements with an adjudicator and enters one JSON object per opaque ID into an array. Each object needs blind_id, status set to adjudicated, and a real review_record. Set relevance, technical_correctness, clarity, and difficulty_alignment to integer grades. Supply required_competencies and covered_competencies as lists of labels. Supply citation_judgments as a list of reviewed items with supported set to true or false. For each claims item, include its text and kind (premise, mandatory, or optional), support (supported, unsupported, or unavailable), correct (true, false, or null), within_scope (boolean), and optional_in_scope (boolean). Keep citations and justifications in the reviewer notes. Leave unreviewed questions out of the adjudicated file. Only the coordinator should use the blinding key.

```powershell
.venv/Scripts/python.exe -m evaluation.question_generation.review_results --reviews path/to/adjudicated.json --key path/to/private_blinding_key.json --out .venv/phase7a-reviewed-summary.json
```
