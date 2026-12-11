# Phase 5B rubric evaluation

## Results and comparison

| Metric | Original Phase 5A live development | Rubric v1 live development |
| --- | ---: | --- |
| First evaluations / repeats | 36 / 6 | Pending approval |
| MAE / RMSE | 1.778 / 2.211 | Unavailable |
| Quadratic-weighted κ | 0.712 | Unavailable |
| Exact / within-one agreement | 7/36 / 16/36 | Unavailable |
| Cases below reference | 29/36 | Unavailable |
| Mean repeat / paraphrase difference | 1.000 / 0.889 | Unavailable |
| Output validity | 42/42 returned scorecards | Unavailable |
| Provider errors | 1/43 requests | Unavailable |
| Reported tokens | 37,046 | Unavailable |
| Elapsed P50 / P95 including pacing | 3.03 s / 49.97 s | Unavailable |
| Provider-only latency | Not instrumented in archived run | Unavailable |

No live calls were made for Phase 5B. The [pilot plan](pilot/results.md) and [development plan](development/results.md) list the fixture rows and unmeasured results. JSON and CSV companions sit beside them. The archived Phase 5A values are measured against provisional synthetic references. There are no human-reviewed labels yet.

The test run passed **98 checks**. That includes 90 deterministic tests and eight real isolated PostgreSQL integration tests that used synthetic providers. One Redis integration test was skipped because isolated Redis was unavailable. The new PostgreSQL test stored the rubric before receiving an answer, scored it through a second worker, replayed the duplicate without rescoring, and preserved the original evidence in the finalized report. The recruiter JavaScript syntax check and `git diff --check` passed.

## Architecture

- `backend/agents/rubric_scoring.py` defines versioned rubrics bound to the exact question, turn ID, competency, role, and seniority. Required criteria carry normalized integer weights and question-specific 0–4 anchors. Optional concepts, accepted alternatives, and common misconceptions have separate fields. Rubric generation receives question metadata before any answer to that question. An invalid rubric after two attempts blocks publication of the question. Startup remains retryable, and a staged assessment survives failure to prepare the next question.
- GPT-OSS 20B returns criterion decisions, exact quotes, explanations, and missing concepts. Validation rejects invented quotes, mismatched or duplicate criteria, invalid ratings, and unauthorized context references. Only an explicitly enabled criterion can cite the immediate parent answer in the same competency, and it also needs current-answer evidence. Raw resumes and job descriptions are excluded from this scoring request. Existing upstream generation and LLM judgments can still be influenced by untrusted input. A matching span establishes provenance, while technical correctness still needs independent review.
- Python computes `round_half_up(1 + 9 × sum(weight × criterion_score) / 400)`. Explicit incorrect and incomplete outcomes remain distinct from an unresolved, unscored result. Full credit maps to 10, which may differ from a provisional fixture's reference anchor of 9. No calibration offset was applied. The Phase 4 primary-turn competency weighting stays in place. Follow-ups remain diagnostic.
- The existing PostgreSQL JSON snapshot stores the frozen rubric and evidence. There is no schema migration. Previously issued questions without rubrics retain the original scorer. Finalized historical reports still render. Recruiters can expand criterion evidence in the existing view. The workflow adds no hiring or rejection decisions.
- The scoring runner supports `--evaluator original` and `--evaluator rubric-v1`. The original scorer, prompt, and scorecard source are preserved. The new mode caches one rubric per question pair and reuses it for both phrasings and repeat runs. It separately records provider latency and intentional pacing for new calls. Evidence-validation success measures structural and provenance checks, separately from semantic validity.

## Proposed Free-tier budget

| Stage | Nominal requests | Maximum including bounded retries |
| --- | ---: | ---: |
| Pilot — 3 rubric generations and 6 evaluations | 9 | 18 |
| After successful pilot — 15 remaining rubrics and 36 additional evaluations | 51 | 102 |
| Combined | 60 | 120 |

A planning estimate is approximately **97,200 tokens** on the no-retry path, assuming 1,200 tokens per rubric and 1,800 per assessment. The pilot estimate is 14,400 tokens. Actual usage depends on rubric length, reasoning output, and retries. The transport uses the same Free-tier controls and 2,048-token completion ceiling as Phase 5A. A heavy retry run could reach the daily ceiling before using the full request cap, in which case it stops. Provider HTTP 429 ends the run.

After approval and a fresh Free-tier quota check, run from the project root. Use a new output directory to keep all archived reports intact.

```powershell
$python = ".\.venv\Scripts\python.exe"
$output = "evaluation/reports/phase5/rubric_evaluation/run-01"
& $python -m evaluation.scoring_baseline --evaluator rubric-v1 --stage pilot --live --confirm-free-tier --output "$output/pilot"
if ($LASTEXITCODE -eq 0) {
    & $python -m evaluation.scoring_baseline --evaluator rubric-v1 --stage development --live --confirm-free-tier --pilot-report "$output/pilot/results.json" --output "$output/development"
}
```

To reproduce the original evaluator independently, use `--evaluator original` and new output paths. A fresh original run would require its own approval. For this comparison, use the archived original results. Both modes use the same development cases, repeat selection, model, and completion ceiling. The treatment difference is rubric generation and criterion assessment, including the additional context and calls those require.

## Reviewer calibration

Create a blind reviewer packet that omits provisional scores and model outputs:

```powershell
python -m evaluation.review_labels --output .venv/phase5b-review-packet.json
```

Have two technical reviewers independently return JSON with `reviewer_id`, `fixture_sha256`, and `reviews`. Key `reviews` by fixture ID, with an integer `score` from 1 through 10 and a written `rationale` for every development case. Use pseudonymous reviewer IDs. The reconciliation command checks the fixture hashes and distinct IDs. Reviewer independence is a procedural requirement.

```powershell
python -m evaluation.review_labels --reviews reviewer-a.json reviewer-b.json --output .venv/phase5b-review-reconciled.json
```

Disagreements stay unresolved until a third reviewer provides a separate file with the same structure for disputed cases. Pass it with `--adjudication` and use a new output path. The comparison harness accepts resolved labels via `--reviewed-labels`, keeping their scores and agreement metrics separate from provisional results.

Compare signed differences and group results by the fixture's technical domain. These fixtures contain no controlled seniority assignments and cannot support an empirical seniority or demographic fairness claim. Add blinded, matched seniority variants before drawing such conclusions. Freeze rubric decisions, weights, reviewer labels, comparison criteria, and any justified calibration before using the held-out split.
