"""
Offline unit tests for variance.py (RT-58, sub-task B of RT-51).

Seam 1 -- summarize_variance(): the pure, descriptive distribution of a set of
replay runs (per scored criterion + band). No model, no network.
Seam 2 -- scorer_inputs() + replay_once(): capturing the scorer's fixed inputs
and replaying them through the scorer, which is mocked exactly as in
test_scorecard.py. So everything here PASSES in CI and costs nothing.

The live measurement (ten real replays + sample regeneration) lives in
test_variance_live.py, which is `live`-marked and excluded by
`pytest -m "not live"`. These tests never make a real call.
"""

import types

import scorecard
import variance

# ---------------------------------------------------------------------------
# Seam 1: summarize_variance -- pure descriptive distribution
# ---------------------------------------------------------------------------


def _run(
    originality: int | None,
    methodology: int | None,
    ethics: int | None,
    band: float | None,
    available: bool = True,
) -> dict:
    return {
        "available": available,
        "originality": originality,
        "methodology": methodology,
        "ethics": ethics,
        "band": band,
    }


def test_summary_reports_n_and_the_scored_criteria_and_the_band():
    summary = variance.summarize_variance([_run(3, 4, 2, 3.5), _run(3, 4, 2, 3.5)])
    assert summary["n"] == 2
    assert set(summary["criteria"]) == {"originality", "methodology", "ethics"}
    assert "band" in summary


def test_identical_runs_have_zero_spread():
    summary = variance.summarize_variance([_run(3, 4, 2, 3.5)] * 3)
    dist = summary["criteria"]["originality"]
    assert dist["min"] == dist["max"] == dist["mode"] == 3
    assert dist["spread"] == 0
    assert dist["distinct"] == [3]
    assert dist["none_count"] == 0
    assert summary["band"]["spread"] == 0


def test_varying_runs_report_distinct_values_min_max_mode_and_spread():
    runs = [_run(2, 4, 2, 3.0), _run(3, 4, 2, 3.5), _run(3, 4, 2, 3.5)]
    dist = variance.summarize_variance(runs)["criteria"]["originality"]
    assert dist["distinct"] == [2, 3]
    assert dist["min"] == 2
    assert dist["max"] == 3
    assert dist["mode"] == 3  # 3 occurs twice, 2 once
    assert dist["spread"] == 1


def test_band_distribution_handles_floats():
    band = variance.summarize_variance([_run(2, 4, 2, 3.0), _run(4, 4, 2, 4.0)])["band"]
    assert band["min"] == 3.0
    assert band["max"] == 4.0
    assert band["spread"] == 1.0


def test_a_sometimes_unscored_criterion_is_counted_not_dropped():
    # None = a run where the criterion had insufficient evidence (no score).
    runs = [_run(None, 3, 2, 3.0), _run(3, 3, 2, 3.0)]
    dist = variance.summarize_variance(runs)["criteria"]["originality"]
    assert dist["none_count"] == 1
    assert dist["distinct"] == [3]
    assert dist["spread"] == 0
    assert dist["values"] == [None, 3]


def test_an_all_none_series_reports_nulls_not_a_crash():
    dist = variance.summarize_variance([_run(None, 3, 2, None)] * 2)["band"]
    assert dist["min"] is dist["max"] is dist["mode"] is dist["spread"] is None
    assert dist["none_count"] == 2


# ---------------------------------------------------------------------------
# Seam 2: scorer_inputs + replay_once (scorer stubbed, as in test_scorecard.py)
# ---------------------------------------------------------------------------

RICH_INPUTS = {
    "extracted": {"claim": "A claim.", "method": "A described method.", "result": "A result."},
    "related": [{"title": "A", "year": 2020, "id": "https://openalex.org/W1", "abstract": "has one"}],
    "paper_text": "some paper text",
    "truncated": False,
}


def _stub_model(monkeypatch, text):
    def fake_create(**kwargs):
        return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=text)])

    monkeypatch.setattr(scorecard.client.messages, "create", fake_create)


def test_scorer_inputs_captures_the_fixed_inputs_with_abstracts_intact():
    result = {
        "extracted": {"claim": "c", "method": "m", "result": "r", "keywords": ["k"]},
        "related": [{"title": "A", "year": 2020, "id": "https://openalex.org/W1", "abstract": "keep me"}],
        "verdict": "a verdict",
    }
    inp = variance.scorer_inputs(result, "short paper")
    assert inp["extracted"] == result["extracted"]
    assert inp["related"][0]["abstract"] == "keep me"  # the scorer sees abstracts -> keep them
    assert inp["paper_text"] == "short paper"
    assert inp["truncated"] is False
    assert "verdict" not in inp  # the scorer never sees the verdict


def test_scorer_inputs_marks_truncation_using_the_pipeline_limit(monkeypatch):
    monkeypatch.setattr(variance, "MAX_PAPER_CHARS", 5)
    result = {"extracted": {"claim": "c", "method": "m", "result": "r"}, "related": [], "verdict": "v"}
    assert variance.scorer_inputs(result, "12345")["truncated"] is False
    assert variance.scorer_inputs(result, "123456")["truncated"] is True


def test_replay_once_returns_only_the_varying_signal(monkeypatch):
    _stub_model(monkeypatch, '{"originality": 3, "methodology": 4, "ethics": 2}')
    run = variance.replay_once(RICH_INPUTS)
    assert run["available"] is True
    assert run["band"] == 3.5  # mean(originality 3, methodology 4)
    assert (run["originality"], run["methodology"], run["ethics"]) == (3, 4, 2)


def test_replay_marks_an_unscored_criterion_as_none(monkeypatch):
    # No retrievable abstract -> originality is insufficient-evidence, not a score.
    _stub_model(monkeypatch, '{"originality": 4, "methodology": 3, "ethics": 2}')
    inputs = {**RICH_INPUTS, "related": [{"title": "A", "year": 2020, "id": "x", "abstract": ""}]}
    run = variance.replay_once(inputs)
    assert run["originality"] is None
    assert run["methodology"] == 3  # paper-derived, still scored


def test_replaying_the_same_fixed_inputs_reproduces_the_prompt_fingerprint(monkeypatch):
    # The premise of record/replay: identical inputs -> identical scorer prompt ->
    # identical provenance hash, so a replayed score is reproducible (RT-57/RT-58).
    _stub_model(monkeypatch, '{"originality": 3, "methodology": 3, "ethics": 3}')
    first = scorecard.build_scorecard(**RICH_INPUTS)["provenance"]["prompt_sha256"]
    second = scorecard.build_scorecard(**RICH_INPUTS)["provenance"]["prompt_sha256"]
    assert first == second and isinstance(first, str)
