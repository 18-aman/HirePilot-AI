# Independent development review and adjudication

Give each of two technical reviewers only the [blinded worksheet](blind-review/worksheet.md) or its [structured copy](blind-review/worksheet.json). Reviewers should work independently. The packet contains all 36 development questions and answers, required and optional concepts, accepted alternatives, weighted anchors, and blank score and rationale fields. It excludes both model scores and the provisional references.

Ask each reviewer to record a criterion anchor and justification, then enter an integer overall score from 1 through 10 and explain the score. If an anchor is misleading or a technically valid answer is missing from the list of alternatives, flag that in the justification. Preserve the per-criterion worksheet separately from the overall-score import. Neither review is an instruction to change the evaluator or the provisional labels.

For each reviewer, create a separate JSON file matching this shape. Use an opaque reviewer ID, the fixture digest from the packet, one entry per development case, and the real reviewer's score and rationale. The example uses placeholders and is not importable until completed.

```text
{
  "reviewer_id": "<opaque reviewer ID>",
  "fixture_sha256": "<digest from worksheet.json>",
  "reviews": {
    "<fixture_id>": {
      "score": "<reviewer's integer score>",
      "rationale": "<reviewer's technical justification>"
    }
  }
}
```

After both reviews are complete, run:

```powershell
python -m evaluation.scoring_calibration --reviews reviewer-a.json reviewer-b.json --output calibration-with-independent-reviews.json
```

The output records reviewer agreement across all 36 cases and separates disagreements from consensus labels. Give only the disputed cases, the independent rationales, and the question scope to a third reviewer for adjudication. Have that reviewer use a distinct opaque ID and the same fixture digest and record a reason for each adjudicated score. Then run:

```powershell
python -m evaluation.scoring_calibration --reviews reviewer-a.json reviewer-b.json --adjudication adjudicator.json --output calibration-adjudicated.json
```

Adjudicated and consensus labels occupy a distinct human-reviewed section. The provisional analysis is preserved alongside it. Unresolved cases remain unresolved and are excluded from comparisons against human-reviewed labels. Blind semantic review can use Phase 5C's [semantic worksheet](../rubric_evaluation/run-03/development/review-final/semantic-worksheet.csv) as a separate pass after collecting independent scores. This identifies technically wrong feedback, overly demanding anchors, and unrecognized alternatives without anchoring the initial review.
