"""The column the run hands downstream must be judged, not just the selected one.

The veto called evaluate_chosen_partition on `best` alone. Once the consensus
became the thing put forward, it could leave the pipeline unexamined -- and when
dlpfc151673's consensus was finally checked offline it came back FAILED, 1 of 4
domains supported, while the run had reported only graphst's pass.

Judging is not gating. rank_veto.VETO_GATING_DOMAIN stays empty: on twelve DLPFC
sections the supported-domain axis runs backwards against ARI (rho = -0.427), so
a failing verdict must not move a selection or a confidence level. These tests
assert that it is REPORTED, and that it still moves nothing.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from spatial_explorer.agents.orchestrator import AnalysisReport  # noqa: E402
from spatial_explorer.agent_runtime.rank_veto import (  # noqa: E402
    VETO_GATING_DOMAIN, veto_may_gate,
)

SRC = (ROOT / "src/spatial_explorer/agents/orchestrator.py").read_text(encoding="utf-8")


def test_the_consensus_column_is_in_the_judged_set():
    """Judging only `best` left the emitted column unexamined."""
    assert '_to_judge = [best]' in SRC
    assert '"consensus_domains"' in SRC.split("_to_judge = [best]", 1)[1][:600]


def test_an_absent_verdict_is_recorded_as_unjudged_not_as_a_pass():
    tail = SRC.split("_to_judge = [best]", 1)[1][:2500]
    assert '"state": "unjudged"' in tail
    assert "this is not a pass" in tail


def test_the_verdicts_reach_the_artifact():
    r = AnalysisReport(plan_type="x", total_steps=0, completed_steps=0, failed_steps=0)
    assert "partition_verdicts" not in r.to_dict()
    r.partition_verdicts = {
        "consensus_domains": {"state": "fail", "n_supported_domains": 1,
                              "n_domains": 4, "is_primary": True},
    }
    d = r.to_dict()["partition_verdicts"]
    assert d["consensus_domains"]["state"] == "fail"
    assert d["consensus_domains"]["is_primary"] is True


def test_judging_still_gates_nothing():
    """The gating set is empty and must stay so until the axis is shown to track
    quality on data of this kind. Reporting is free; gating has to be earned."""
    assert VETO_GATING_DOMAIN == frozenset()
    for ctx in ("dlpfc", "visium", "spatial_domain_detection", "", "anything"):
        assert veto_may_gate(ctx) is False, ctx


def test_the_primary_column_is_marked_as_such():
    """A reader has to be able to tell which verdict is about the column they got."""
    tail = SRC.split("_to_judge = [best]", 1)[1][:2500]
    assert '"is_primary": _col == best' in tail


def test_the_wiring_still_parses_and_keeps_the_findings_token_on_best_only():
    """The findings token feeds a downstream contract keyed to the chosen column;
    widening the judged set must not start emitting extra tokens into it."""
    ast.parse(SRC)
    tail = SRC.split("_to_judge = [best]", 1)[1][:2500]
    assert "if _col == best:" in tail
    assert tail.count("findings_token(_veto)") == 1
