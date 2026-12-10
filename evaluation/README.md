# HirePilot evaluation

`evaluation/fixtures/development/` contains 36 answer cases and 12 scenarios for iteration. `evaluation/fixtures/heldout/` contains 24 answer cases and eight scenarios for comparison after decisions are frozen. Each domain and split contains correct, partial, incorrect, and ambiguous cases. Each answer case includes a provisional reference score and answer-specific rubric. A paraphrase shares its original's rubric and split. These partitions are checked into the same repository, so held-out use depends on review discipline. Topics may recur across datasets.

`tests/` contains Pytest workflow regressions and checks for the fixtures, metric formulas, and replay. The test harness executes the production graph and extracts interview-handler bodies without FastAPI's startup side effects. It substitutes the provider, database session, speech services, and HTTP dependency wiring. This exercises the control flow and report construction without reading environment files, loading private inputs, starting HTTP services, or exercising PostgreSQL transactions. Strict expected failures accept only assertion failures. A fixed behavior surfaces as a failing XPASS until the expected-failure marker is removed.

`evaluation/run.py` reads test results and optionally runs the production GPT-OSS 20B prompts and graph. `evaluation/reports/` contains generated reports. The JSON records fixture IDs, source and fixture hashes, package versions, evaluation settings, and provider observations when available.

## Reproduce the mocked baseline

From the repository root, in a Python environment with the evaluation dependencies installed:

```powershell
python -m pip install -r evaluation/requirements.txt
python -m pytest -q -rxX --junitxml=.venv/baseline-pytest.xml
python -m evaluation.run --split development --pytest-xml .venv/baseline-pytest.xml --output evaluation/reports/development
python -m evaluation.run --split heldout --pytest-xml .venv/baseline-pytest.xml --output evaluation/reports/heldout
```

To see defects as ordinary test failures, run `python -m pytest tests/test_workflow_baseline.py --runxfail --tb=short`. The mocked suite uses synthetic cases independent of the live fixture split, so both reports can use the same test result file.

## Live evaluation

Use an environment with Groq authorization already configured outside the repository. The runner never loads dotenv files. An explicit `--live` sends only the checked-in synthetic inputs and production prompts to Groq. Prefer an output directory separate from the checked-in baseline.

```powershell
python -m evaluation.run --split development --live --repeats 3 --output .venv/eval-live-development
```

The scorer repeats fixed answers and validates the raw model output before computing agreement metrics. The provider adapter captures timings, usage, and exception types. Score agreement uses valid score pairs only and reports their count by label status. Quadratic-weighted κ is undefined when expected disagreement is zero. Latency is measured separately for score calls, graph turns, and provider calls. This replay excludes HTTP transport, STT, TTS, and database latency.

Multi-turn replay uses fixed question and answer pairs, records the model-generated next question, and uses the next scripted question for the next answer. This keeps answers meaningful when model questions vary. It measures graph routing through the expected terminal event and stops on early termination or error. It does not measure a live candidate's response to generated questions. Persisted reports are covered by mocked assertions and remain unavailable as a live metric.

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
