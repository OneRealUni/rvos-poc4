"""
Score-variance measurement for provisional scores (RT-58, sub-task B of RT-51).

How much does a provisional score move run-to-run on a FIXED input? We answer by
record/replay -- never a sampling parameter (ADR-004; the models expose no
temperature, so determinism cannot come from a setting). The scorer's inputs for
the public sample paper are captured once, in a gated live run, and replayed
through the scorer N times. This module holds the pure, model-stubbable pieces so
the offline suite covers them and CI spends nothing; the one live run itself
lives in test_variance_live.py.

Descriptive only: this records what the variance IS and sets no threshold -- the
trust gate belongs to RT-45, not here. Not imported by app.py; never deployed.
"""

from statistics import mode

import scorecard
from rvos_poc import MAX_PAPER_CHARS

# The criteria the model scores numerically. Literature and Statistics await RAG
# (ADR-003) and never carry a score, so they are not part of the variance signal.
SCORED_KEYS = ("originality", "methodology", "ethics")


def scorer_inputs(result: dict, paper_text: str) -> dict:
    """Capture the scorer's fixed inputs from a finished pipeline run so they can
    be replayed without re-running the pipeline. `related` keeps its abstracts --
    the scorer sees them -- so this fixture is local/gitignored, never committed."""
    return {
        "extracted": result["extracted"],
        "related": result["related"],
        "paper_text": paper_text,
        "truncated": len(paper_text) > MAX_PAPER_CHARS,
    }


def replay_once(inputs: dict) -> dict:
    """Score one set of fixed inputs and return only the varying signal: whether
    the card was available, the band, and each scored criterion's value (None
    when that criterion had insufficient evidence). Exactly one scorer call."""
    card = scorecard.build_scorecard(
        inputs["extracted"], inputs["related"], inputs["paper_text"], inputs["truncated"]
    )
    by_key = {c["key"]: c for c in card["criteria"]}
    run = {"available": card["available"], "band": card["band"]}
    for key in SCORED_KEYS:
        run[key] = by_key[key]["score"]
    return run


def _distribution(values: list) -> dict:
    """Descriptive spread of one series across runs. A None value is a run where
    the criterion was unscored (insufficient evidence); it is counted and kept
    visible, never silently dropped."""
    present = [v for v in values if v is not None]
    return {
        "values": values,
        "distinct": sorted(set(present)),
        "min": min(present) if present else None,
        "max": max(present) if present else None,
        "mode": mode(present) if present else None,
        "spread": (max(present) - min(present)) if present else None,
        "none_count": sum(1 for v in values if v is None),
    }


def summarize_variance(runs: list[dict]) -> dict:
    """Descriptive distribution of N replay runs, per scored criterion and for
    the band. Records what moved and by how much; sets no threshold (RT-45)."""
    return {
        "n": len(runs),
        "criteria": {key: _distribution([r[key] for r in runs]) for key in SCORED_KEYS},
        "band": _distribution([r["band"] for r in runs]),
    }
