import pytest

from evaluation.run import load_fixtures
from evaluation.scoring_baseline import ScoringMeter, measure, score_case
from evaluation.source import graph_namespace
from test_workflow_baseline import score
from evaluation import scoring_baseline


def test_dotenv_check_does_not_export_or_display_credentials(tmp_path, monkeypatch, capsys):
    (tmp_path / ".env").write_text(
        "GROQ_API_KEY=synthetic-groq-value\nOTHER_SECRET=synthetic-other-value\n", encoding="utf-8"
    )
    monkeypatch.setattr(scoring_baseline, "ROOT", tmp_path)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OTHER_SECRET", raising=False)
    monkeypatch.setattr("sys.argv", ["scoring_baseline", "--check-credential"])
    assert scoring_baseline.main() == 0
    assert capsys.readouterr().out.strip() == "Groq credential is configured."
    import os
    assert "GROQ_API_KEY" not in os.environ and "OTHER_SECRET" not in os.environ


def test_live_run_requires_free_tier_confirmation(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.argv", ["scoring_baseline", "--live", "--stage", "pilot",
                                     "--output", str(tmp_path)])
    with pytest.raises(SystemExit) as error:
        scoring_baseline.main()
    assert error.value.code == 2
    assert not list(tmp_path.iterdir())


def test_production_evaluator_retries_and_reports_both_outputs(app, monkeypatch):
    monkeypatch.setattr("evaluation.scoring_baseline.INTERVAL_SECONDS", 0)
    case = load_fixtures("development", "cases")[0]
    app.provider.replies[:] = ["invalid-json", score(8)]
    meter = ScoringMeter(app.provider, budget=2)
    row = score_case(meter, graph_namespace(meter)["evaluate_response"], case,
                     {"fixture_id": case["id"], "repeat": 1})
    assert row["score"] == 8
    assert row["attempt_count"] == 2 and row["invalid_response_count"] == 1
    assert row["raw_scorecards"] == ["invalid-json", score(8)]
    assert meter.calls[0]["structured_valid"] is False
    assert meter.calls[1]["structured_valid"] is True
    assert app.provider.calls[0]["model"] == "openai/gpt-oss-20b"
    assert app.provider.calls[1]["messages"][-1]["role"] == "system"


def test_metrics_expose_missing_cases_and_keep_repeats_out_of_agreement():
    base = dict(pair_id="pair", label_status="provisional", reference_score=8, latency_ms=20)
    rows = [
        dict(base, fixture_id="a", variant="original", repeat=1, score=8, status="scored"),
        dict(base, fixture_id="b", variant="paraphrase", repeat=1, score=6, status="scored"),
        dict(base, fixture_id="a", variant="original", repeat=2, score=3, status="scored"),
        dict(base, pair_id="other", fixture_id="c", variant="original", repeat=1, status="unscored"),
        dict(base, pair_id="other", fixture_id="d", variant="paraphrase", repeat=1, status="not_run"),
    ]
    result = measure(rows, [])
    assert result["mae"] == 1
    assert result["rmse"] == pytest.approx(2 ** 0.5)
    assert result["exact_agreement"] == result["within_one_agreement"] == 0.5
    assert result["unscored_rate"] == 0.25
    assert result["repeat_mean_absolute_delta"] == 5
    assert result["paraphrase_mean_absolute_delta"] == 2
    assert result["not_run_evaluations"] == 1
    assert result["provider_error_rate"] is None
