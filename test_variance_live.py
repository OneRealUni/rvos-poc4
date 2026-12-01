"""
The one gated, live, paid run for RT-58 (sub-task B of RT-51) -- seam 4 of the
RT-51 spec. In a SINGLE session it:

  1. runs the pipeline once on the public CC-BY sample paper;
  2. captures the scorer's fixed inputs to a local fixture (abstracts intact),
     so a score can be replayed without re-running the pipeline;
  3. regenerates the committed sample/recorded_report.json so its provenance
     carries the REAL prompt hash + evidence ids (related works stay
     abstract-stripped); and
  4. replays the fixed inputs through the scorer N=10 times and records the
     run-to-run distribution.

Descriptive only: it measures what the variance IS and sets no threshold (that
is RT-45). It is `live`-marked (hits the real Anthropic + OpenAlex) so it is
excluded by `pytest -m "not live"` and skipped in CI (no API key). Running it
spends a small amount of API credit; the itemised estimate is approved first.

Unusually for a test it REWRITES a committed file (the recorded sample) and
writes local artifacts under Docs/variance/. That is deliberate: this is the
repo's single, gated regeneration tool, kept in one place and run on purpose.
"""

import json
import os
from pathlib import Path

import pytest

import variance
from report import build_report
from rvos_poc import build_graph, load_paper_text

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not os.environ.get("ANTHROPIC_API_KEY"),
        reason="ANTHROPIC_API_KEY not set -- this is the live, paid RT-58 measurement run",
    ),
]

ROOT = Path(__file__).parent
SAMPLE_PAPER = ROOT / "sample" / "paper.txt"
RECORDED_SAMPLE = ROOT / "sample" / "recorded_report.json"
VARIANCE_DIR = ROOT / "Docs" / "variance"
INPUT_FIXTURE = VARIANCE_DIR / "scorer_inputs.json"
VARIANCE_RUN = VARIANCE_DIR / "run.json"

N_RUNS = 10
_RECORDED_RELATED_KEYS = {"n", "title", "year", "url", "has_abstract"}


def _write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def test_capture_regenerate_and_measure_variance():
    assert SAMPLE_PAPER.is_file(), "the public sample paper must be present to regenerate from it"

    # (1) one pipeline pass on the sample paper -> extracted, related (abstracts), verdict
    paper_text = load_paper_text(str(SAMPLE_PAPER))
    result = build_graph().invoke({"paper_text": paper_text})

    # (2) capture the scorer's fixed inputs (abstracts intact) to the local fixture
    inputs = variance.scorer_inputs(result, paper_text)
    _write_json(INPUT_FIXTURE, inputs)
    assert any(w.get("abstract") for w in inputs["related"]), (
        "the input fixture must keep the abstracts the scorer actually sees"
    )

    # (3) regenerate the committed sample with REAL provenance, abstracts stripped
    recorded = build_report(result, paper_text)
    _write_json(RECORDED_SAMPLE, recorded)
    card = recorded["scorecard"]
    assert card["available"] is True, "the gated run should produce an available card"
    prov = card["provenance"]
    assert isinstance(prov["prompt_sha256"], str) and len(prov["prompt_sha256"]) == 64, (
        "the regenerated sample must carry the real prompt hash, not null"
    )
    assert isinstance(prov["evidence_ids"], list)
    for work in recorded["related"]:
        assert set(work) == _RECORDED_RELATED_KEYS, (
            "the committed sample must stay abstract-stripped (no abstract text leaks)"
        )

    # (4) replay the FIXED inputs N times and record the run-to-run distribution
    runs = [variance.replay_once(inputs) for _ in range(N_RUNS)]
    summary = variance.summarize_variance(runs)
    _write_json(
        VARIANCE_RUN,
        {
            "paper": "Foody (2023) PLOS ONE -- public CC-BY sample",
            "model": prov["model"],
            "scorer_version": prov["scorer_version"],
            "evidence_ids": prov["evidence_ids"],
            "runs": runs,
            "summary": summary,
        },
    )

    assert summary["n"] == N_RUNS
    assert set(summary["criteria"]) == set(variance.SCORED_KEYS)
    assert "band" in summary
