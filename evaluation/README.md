# HirePilot evaluation

`evaluation/fixtures/development/` contains 36 answer cases and 12 scenarios for iteration. `evaluation/fixtures/heldout/` contains 24 answer cases and eight scenarios for comparison after decisions are frozen. Each domain and split contains correct, partial, incorrect, and ambiguous cases. Each answer case includes a provisional reference score and answer-specific rubric. A paraphrase shares its original's rubric and split. These partitions are checked into the same repository, so held-out use depends on review discipline. Topics may recur across datasets.

`tests/` contains Pytest workflow regressions and checks for the fixtures, metric formulas, and replay. The test harness executes the production graph and registers selected interview handlers in a synthetic FastAPI app without the production startup side effects. It substitutes the provider, database session, and speech services. It exercises the workflow, report construction, and selected HTTP request contracts without reading environment files, loading private inputs, or exercising PostgreSQL transactions. Strict expected failures accept only assertion failures. A fixed behavior surfaces as a failing XPASS until the expected-failure marker is removed.

`evaluation/run.py` reads test results and optionally runs the production GPT-OSS 20B prompts and graph. `evaluation/reports/` contains generated reports. The JSON records fixture IDs, source and fixture hashes, package versions, evaluation settings, and provider observations when available.

## Run the mocked comparison

From the repository root, in a Python environment with the evaluation dependencies installed:

```powershell
python -m pip install -r evaluation/requirements.txt
python -m pytest -q -rxX --junitxml=.venv/phase3-pytest.xml
python -m evaluation.run --split development --pytest-xml .venv/phase3-pytest.xml --output .venv/eval-phase3
```

The Phase 2 reports are archived in `evaluation/reports/development/` and `evaluation/reports/heldout/`. The Phase 3 comparison is in `evaluation/reports/phase3/`. To run the original regressions and surface the remaining restart defect as an ordinary failure, use `python -m pytest tests/test_workflow_baseline.py --runxfail --tb=short`.

## Live evaluation

Use an environment with Groq authorization already configured outside the repository. The runner never loads dotenv files. An explicit `--live` sends only the checked-in synthetic inputs and production prompts to Groq. Prefer an output directory separate from the checked-in baseline.

```powershell
python -m evaluation.run --split development --live --repeats 3 --output .venv/eval-live-development
```

The scorer repeats fixed answers and validates the raw model output before computing agreement metrics. The provider adapter captures timings, usage, and exception types. Score agreement uses valid score pairs only and reports their count by label status. Quadratic-weighted κ is undefined when expected disagreement is zero. Latency is measured separately for score calls, graph turns, and provider calls. This replay excludes HTTP transport, STT, TTS, and database latency.

Multi-turn replay uses fixed question and answer pairs, records the model-generated next question, and uses the next scripted question for the next answer. It measures deterministic routing based on the evaluator's follow-up flag and treats scripted timeouts as control events. It stops on early termination or error. Persisted reports are covered by mocked assertions and remain unavailable as a live metric.

For semantic metrics, review generated questions and scorecards against their fixtures. Apply annotations to the original outputs with `python -m evaluation.run --split development --review-report .venv/eval-live-development/baseline.json --annotations reviews.json --output .venv/eval-reviewed-development`. The reviews file is an object keyed by the `review_id` recorded for each turn. Review IDs bind annotations to that turn's generated question and scorecard. A record may contain:

```json
{
  "relevant": true,
  "appropriate_follow_up": true,
  "retains_context": true,
  "unsupported_premise": false,
  "hallucination": false,
  "covered_competencies": ["mutability"]
}
```

Use relevance for alignment to the expected competency, follow-up appropriateness for whether the generated probe addresses a prior answer gap, and context retention for accurate use of the scenario's context cue. An unsupported premise is a question that assumes a fact without evidence in the scripted context. A hallucination is a materially false or unsupported claim in the generated question or evaluator feedback. Omit fields that do not apply. Review every generated question in a scenario to calculate coverage of the scripted next-question competency targets. The report leaves semantic metrics unavailable when their required reviews are missing. For independently reviewed reference scores, update the adjudicated fixture scores and set their `label_status` to `human_reviewed`. The initial fixtures contain no human-reviewed labels.
