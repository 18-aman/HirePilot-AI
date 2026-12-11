# Phase 5D evaluator configuration and calibration

**Result:** Original scoring is the application default. Tests passed **130 checks**, including 121 deterministic checks and nine isolated PostgreSQL integration checks. One Redis test and the held-out inventory test were skipped, and held-out scenario instances were excluded. No live Groq calls or held-out data were used. The Phase 5A and Phase 5C reports, rubric pilot artifacts, reference labels, and original scoring implementation were preserved.

## Operational evaluation and isolation

The previous application always instantiated the rubric wrapper. With no registered rubric scopes, that wrapper normally fell back to the original scorer and marked the question for rubric review. The default now directly invokes the original graph. To opt into rubric scoring, set `HIREPILOT_EVALUATOR_MODE=rubric-experimental` and set `HIREPILOT_RUBRIC_CATALOG` to an explicitly reviewed JSON file. A catalog is an array of entries with exact `question` and `competency`, weighted `criteria`, `optional_concepts`, `accepted_alternatives`, and `common_misconceptions`. A criterion uses the existing ID, dimension, concept, weight, five anchors, and prior-context permission schema. Empty or invalid catalogs fail validation. The synthetic development catalog is not loaded into production.

The session stores its selected mode and evaluator version in PostgreSQL's existing JSON snapshot. Experimental sessions also pin the validated catalog and its digest. A worker with a different deployment default can continue the pinned session. Unmatched experimental questions use the labeled original path. Final transcripts expose both the selected interview version and the actual scoring method and version per assessed turn. Historical records without those fields remain readable. No database migration or automatic hiring decision was added.

Shadow evaluation is enabled separately with `HIREPILOT_SHADOW_ENABLED=true` and runs as a standalone replay. It accepts built-in synthetic cases or an exported test bundle whose session ID appears in the operator-configured `HIREPILOT_SHADOW_TEST_SESSION_IDS` allowlist. The offline CLI requires one or two recorded attempt payloads and a separate output file. It does not read the interview database, join the request path, or update scores, reports, routing, or decisions. The verified synthetic replay used an archived response and made no network request. Arguments are documented by `python -m evaluation.shadow_evaluation --help`. The standalone library entry point accepts a controlled assessor client for separately authorized testing.

## Five unscored first runs

| Case | Each recorded attempt | Finding |
| --- | --- | --- |
| ml-1-2 · Scaling | HTTP 400, HTTP 400 | Provider failure before a scorecard was available |
| ml-7-2 · Precision | HTTP 400, HTTP 400 | Provider failure before a scorecard was available |
| python-5-1 · Hashability | HTTP 400, HTTP 400 | Provider failure before a scorecard was available |
| se-3-1 · Cache staleness | HTTP 400, HTTP 400 | Provider failure before a scorecard was available |
| se-6-2 · At-least-once delivery | Local validation rejection twice | Each returned decision marked the criterion absent while attaching evidence, violating the assessment contract |

The archived HTTP 400s have neither error bodies nor usage counts. They cannot be attributed to a specific provider rejection or interpreted as evidence of model reasoning quality. The queue responses failed structural validation. Their correctness was not accepted on replay.

## Calibration and semantic findings

| Comparison with provisional references, same 31 cases | MAE | RMSE | Signed error | Exact | Within one | Quadratic κ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original as recorded | 1.806 | 2.272 | −1.806 | 7/31 | 13/31 | 0.701 |
| Rubric before rounding | 1.642 | 2.016 | −0.416 | 0/31 | 21/31 | — |
| Rubric, half-up integer rounding | 1.645 | 1.959 | −0.355 | 0/31 | 21/31 | 0.828 |

The offline tool reconstructs and verifies every published rubric score from criterion points and weights using exact fractions. The original scorer emitted integers, so no pre-rounding original values exist. Ordinal κ uses a consistent integer scale. Eleven rubric values changed with rounding, yet zero exact matches remained zero. The score distribution matters: 20/31 rubric scores land on 1 or 10, while none of those matched references uses either endpoint. That scale difference and incorrect anchor choices are more plausible explanations than rounding alone. No scale adjustment was applied.

- **Calibration paraphrases:** Both answers say the model is confident and omit the 80% frequency interpretation. One received anchor 2 and the other absence, producing **5.5 versus 1.0** before rounding and **6 versus 1** after. The frozen rubric actually assigns a confidence-only answer to anchor 1. The words are equivalent on the required concept. This is inconsistent anchor selection, with rounding adding only half a point to the gap.
- **Python:** On 11 paired cases, ordinal MAE rose from 1.455 to 1.818. Both generator-exhaustion answers and both finally answers earned 10 for correct concise explanations against provisional 9s. An independently reviewed scale is needed to decide whether full credit should correspond to that reference band. The stable-sort paraphrases both omit equal-key ties. Both explanations identify the omission, but the outputs select anchors 2 and 1. The hash lookup paraphrase fully satisfies the narrow lookup criterion and receives 10 against provisional 5. Reviewers should determine whether the stable-hash or equality contract belongs in scope before calling this a model over-score.
- **Across domains:** The scaling response `ml-1-1` received a partial anchor even though the feedback says it meets the per-fold training-only requirement. This is an explanation-to-anchor mismatch. A higher-capacity judge would not address rubric scope or reference-scale disagreements by itself.

The [offline analysis](analysis.json) includes signed errors, per-domain metrics and distributions, weighted criterion traces, paraphrase gaps on complete pairs, and individual dispositions for the five unscored cases. No reviewer agreement is available yet. Once real reviews exist, the tool reports independent ordinal agreement and compares against resolved human-reviewed labels separately from the provisional references.

## Recommended next step for grounded question generation

Keep the current scorer fixed. Build a small, versioned corpus of curated technical references and role-specific competency requirements. Start with local lexical retrieval for the planned competency and question intent. Store the source revision and passage IDs. Require proposed questions and rubric concepts to cite retrieved passages, distinguish required concepts from optional extensions, and flag unsupported proposals for review. Keep candidate resumes and answers outside the shared corpus. If retrieval is empty or conflicting, use a reviewed question instead. Compare retrieval coverage, relevance, unsupported requirements, and added latency on synthetic development cases before offering an opt-in production path. This work was planned only.

[Blinded worksheet](blind-review/worksheet.md) · [Structured worksheet](blind-review/worksheet.json) · [Review and adjudication workflow](review-workflow.md) · [Isolated shadow replay](shadow-replay.json)
