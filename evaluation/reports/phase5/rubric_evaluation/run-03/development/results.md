# Phase 5C development benchmark

Status **completed_with_unscored**.

Reused Run-03 first runs **6**. Additional requests **63**. Additional reported tokens **59968**.

Accepted question rubrics **18/18**. Unscored rows **5**. Not-run rows **0**.

Agreement uses provisional synthetic labels on identical scored case subsets. Pending rows are excluded from agreement and remain visible below.

| Subset | Cases | Evaluator | MAE | RMSE | Quadratic κ | Exact | Within one | Signed error |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| all | 31 | original | 1.8065 | 2.2718 | 0.70063 | 0.22581 | 0.41935 | -1.8065 |
| all | 31 | rubric | 1.6452 | 1.9593 | 0.82827 | 0 | 0.67742 | -0.35484 |
| python | 11 | original | 1.4545 | 1.7581 | 0.81111 | 0.18182 | 0.54545 | -1.4545 |
| python | 11 | rubric | 1.8182 | 2.2156 | 0.76278 | 0 | 0.63636 | 0.18182 |
| ml | 10 | original | 1.6 | 2.1909 | 0.71897 | 0.3 | 0.5 | -1.6 |
| ml | 10 | rubric | 1.6 | 1.7889 | 0.8482 | 0 | 0.6 | -0.6 |
| se | 10 | original | 2.4 | 2.7928 | 0.56376 | 0.2 | 0.2 | -2.4 |
| se | 10 | rubric | 1.5 | 1.8166 | 0.86531 | 0 | 0.8 | -0.7 |

| Fixture | Repeat | Original | Rubric | Status | Source |
| --- | ---: | ---: | ---: | --- | --- |
| ml-1-1 | 1 | 9 | 6 | scored | Phase 5C |
| ml-1-2 | 1 | 8 | Unavailable | unscored | Phase 5C |
| ml-3-1 | 1 | 4 | 10 | scored | Phase 5C |
| ml-3-2 | 1 | 6 | 10 | scored | Phase 5C |
| ml-4-1 | 1 | 2 | 6 | scored | Phase 5C |
| ml-4-2 | 1 | 2 | 1 | scored | Phase 5C |
| ml-5-1 | 1 | 1 | 1 | scored | Phase 5C |
| ml-5-2 | 1 | 2 | 1 | scored | Phase 5C |
| ml-7-1 | 1 | 8 | 10 | scored | Phase 5C |
| ml-7-2 | 1 | 8 | Unavailable | unscored | Phase 5C |
| python-2-1 | 1 | 8 | 10 | scored | Phase 5C |
| python-2-2 | 1 | 6 | 10 | scored | Phase 5C |
| python-3-1 | 1 | 8 | 10 | scored | Phase 5C |
| python-3-2 | 1 | 7 | 10 | scored | Phase 5C |
| python-5-1 | 1 | 4 | Unavailable | unscored | Phase 5C |
| python-5-2 | 1 | 4 | 10 | scored | Phase 5C |
| python-7-1 | 1 | 1 | 1 | scored | Phase 5C |
| python-7-2 | 1 | 2 | 1 | scored | Phase 5C |
| python-10-1 | 1 | 4 | 6 | scored | Phase 5C |
| python-10-2 | 1 | 2 | 3 | scored | Phase 5C |
| se-1-1 | 1 | 6 | 10 | scored | Phase 5C |
| se-1-2 | 1 | 6 | 10 | scored | Phase 5C |
| se-3-1 | 1 | 7 | Unavailable | unscored | Phase 5C |
| se-3-2 | 1 | 6 | 6 | scored | Phase 5C |
| se-4-1 | 1 | 2 | 3 | scored | Phase 5C |
| se-4-2 | 1 | 2 | 3 | scored | Phase 5C |
| se-6-1 | 1 | 2 | 1 | scored | Phase 5C |
| se-6-2 | 1 | 2 | Unavailable | unscored | Phase 5C |
| se-7-1 | 1 | 4 | 10 | scored | Phase 5C |
| se-7-2 | 1 | 6 | 10 | scored | Phase 5C |
| python-1-1 | 1 | 6 | 6 | scored | Run-03 pilot |
| python-1-2 | 1 | 7 | 6 | scored | Run-03 pilot |
| ml-6-1 | 1 | 5 | 3 | scored | Run-03 pilot |
| ml-6-2 | 1 | 3 | 4 | scored | Run-03 pilot |
| se-5-1 | 1 | 2 | 1 | scored | Run-03 pilot |
| se-5-2 | 1 | 2 | 1 | scored | Run-03 pilot |
| python-1-1 | 2 | Unavailable | 6 | scored | Phase 5C |
| python-1-2 | 2 | Unavailable | 7 | scored | Phase 5C |
| ml-6-1 | 2 | Unavailable | 3 | scored | Phase 5C |
| ml-6-2 | 2 | Unavailable | 6 | scored | Phase 5C |
| se-5-1 | 2 | Unavailable | 3 | scored | Phase 5C |
| se-5-2 | 2 | Unavailable | 1 | scored | Phase 5C |

See the JSON for retry and evidence telemetry, failure categories, tokens, and timing. See the runbook for the Free-tier resume command.

## Per-case criterion audit

These are the model's criterion judgments. Technical interpretation and reference quality require review.

- **ml-1-1 / 1** Fit using only the training examples of each fold (partial, 2/4)
- **ml-3-1 / 1** L2 discourages large coefficient magnitudes (met, 4/4)
- **ml-3-2 / 1** L2 discourages large coefficient magnitudes (met, 4/4)
- **ml-4-1 / 1** Approximately 80 percent of comparable 0.8 predictions are positive (partial, 2/4)
- **ml-4-2 / 1** Approximately 80 percent of comparable 0.8 predictions are positive (absent, 0/4)
- **ml-5-1 / 1** Recall increases or stays the same at a lower positive threshold (incorrect, 0/4)
- **ml-5-2 / 1** Recall increases or stays the same at a lower positive threshold (incorrect, 0/4)
- **ml-7-1 / 1** Precision is the fraction of predicted positives that are true positives (met, 4/4)
- **python-2-1 / 1** A one-argument next call raises StopIteration (met, 4/4)
- **python-2-2 / 1** A one-argument next call raises StopIteration (met, 4/4)
- **python-3-1 / 1** The finally block runs when leaving the try construct on normal or exceptional control flow (met, 4/4)
- **python-3-2 / 1** The finally block runs when leaving the try construct on normal or exceptional control flow (met, 4/4)
- **python-5-2 / 1** A dictionary uses a key's hash to locate its entry (met, 4/4)
- **python-7-1 / 1** Allows rebinding an existing name in an enclosing non-global function scope (incorrect, 0/4)
- **python-7-2 / 1** Allows rebinding an existing name in an enclosing non-global function scope (incorrect, 0/4)
- **python-10-1 / 1** Relative order of items with equal sort keys (partial, 2/4)
- **python-10-2 / 1** Relative order of items with equal sort keys (partial, 1/4)
- **se-1-1 / 1** Recognize a repeat request and avoid creating a second resource (met, 4/4)
- **se-1-2 / 1** Recognize a repeat request and avoid creating a second resource (met, 4/4)
- **se-3-2 / 1** Readers can receive stale values after the backing record changes (partial, 2/4)
- **se-4-1 / 1** Propagate and record a common request or trace identifier across service boundaries (partial, 1/4)
- **se-4-2 / 1** Propagate and record a common request or trace identifier across service boundaries (partial, 1/4)
- **se-6-1 / 1** Allow repeat deliveries without repeating harmful side effects (absent, 0/4)
- **se-7-1 / 1** Inserts also maintain index entries, adding write work (met, 4/4)
- **se-7-2 / 1** Inserts also maintain index entries, adding write work (met, 4/4)
- **python-1-1 / 1** Definition-time evaluation and reuse (met, 4/4) · Mutations can persist across calls (absent, 0/4)
- **python-1-2 / 1** Definition-time evaluation and reuse (met, 4/4) · Mutations can persist across calls (absent, 0/4)
- **ml-6-1 / 1** Preserve chronological order (partial, 3/4) · Prevent future-to-past leakage (absent, 0/4) · Simulate forecasting on unseen future data (absent, 0/4)
- **ml-6-2 / 1** Preserve chronological order (met, 4/4) · Prevent future-to-past leakage (absent, 0/4) · Simulate forecasting on unseen future data (absent, 0/4)
- **se-5-1 / 1** The timeout does not establish write failure (incorrect, 0/4) · A committed write can lack client acknowledgment (incorrect, 0/4)
- **se-5-2 / 1** The timeout does not establish write failure (incorrect, 0/4) · A committed write can lack client acknowledgment (absent, 0/4)
- **python-1-1 / 2** Definition-time evaluation and reuse (met, 4/4) · Mutations can persist across calls (absent, 0/4)
- **python-1-2 / 2** Definition-time evaluation and reuse (partial, 3/4) · Mutations can persist across calls (partial, 2/4)
- **ml-6-1 / 2** Preserve chronological order (partial, 2/4) · Prevent future-to-past leakage (absent, 0/4) · Simulate forecasting on unseen future data (absent, 0/4)
- **ml-6-2 / 2** Preserve chronological order (met, 4/4) · Prevent future-to-past leakage (partial, 1/4) · Simulate forecasting on unseen future data (partial, 1/4)
- **se-5-1 / 2** The timeout does not establish write failure (partial, 1/4) · A committed write can lack client acknowledgment (partial, 1/4)
- **se-5-2 / 2** The timeout does not establish write failure (incorrect, 0/4) · A committed write can lack client acknowledgment (absent, 0/4)
