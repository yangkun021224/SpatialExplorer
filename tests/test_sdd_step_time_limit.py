"""The SDD step runs as one kernel cell, and its time limit follows the pool it runs.

On mosta_e105_cci (8,494 spots, five tools, three rungs) the step needed 8,314 s against the executor's 7,200 s
cell limit; the cell was stopped, an LLM "fix" replaced the verified code with a quick fallback, and the planner
then re-ran the whole step under the same limit (2026-09-29). The step now carries twice its pool's projected
cost as its cell limit, and a verified template that still runs out of time fails as a timeout instead of being
rewritten."""
from __future__ import annotations

import os
import re
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402

MOSTA_POOL = ["graphst", "cellcharter", "stagate", "banksy", "bass"]


def _pc(n_obs, platform="stereo_seq"):
    from spatial_explorer.data_io.platform_context import PlatformContext

    return PlatformContext(platform=platform, n_obs=n_obs, n_vars=2000, resolution_um=25.0)


def test_the_limit_is_twice_the_pools_projected_cost(monkeypatch):
    monkeypatch.delenv("SE_KERNEL_CELL_TIMEOUT_SEC", raising=False)
    per_run = sum(AnalystAgent._TOOL_COST_SECONDS[t] for t in MOSTA_POOL)            # 256 s a restart, all tools
    expected = int(2.0 * per_run * (8494 / AnalystAgent._SDD_COST_REFERENCE_SPOTS) * 5 * 3)
    assert AnalystAgent._sdd_step_cell_timeout(MOSTA_POOL, _pc(8494), n_rungs=3) == expected
    assert expected > 8314                                                              # what MOSTA's step took
    # a small pool never drops below the executor's own limit
    assert AnalystAgent._sdd_step_cell_timeout(["graphst"], _pc(3611, "visium"), n_rungs=3) == 7200


def test_a_larger_limit_set_by_the_user_is_kept(monkeypatch):
    monkeypatch.setenv("SE_KERNEL_CELL_TIMEOUT_SEC", "40000")
    assert AnalystAgent._sdd_step_cell_timeout(MOSTA_POOL, _pc(8494), n_rungs=3) == 40000


def test_the_verified_sdd_code_carries_its_pools_limit(monkeypatch):
    from spatial_explorer.agents.planner_agent import AnalysisStep

    monkeypatch.delenv("SE_KERNEL_CELL_TIMEOUT_SEC", raising=False)
    step = AnalysisStep(scale_name="scale_1_spatial_domains",
                        scale_goal="Detect spatial domains from expression and spatial coordinates.",
                        skill_name="Spatial Domain Detection", skill_category="spatial_domain_detection",
                        selected_tools=["graphst", "banksy", "stagate", "spagcn"])
    pc = _pc(8494)
    code = AnalystAgent._verified_direct_code_override(step, {"n_classes": 17, "n_classes_ladder": [16, 17, 18]},
                                                       platform_context=pc)
    assert code, "no verified SDD code for this context"
    tools = list(dict.fromkeys(re.findall(r"DIRECT_TOOL_START: (\w+)", code)))
    limit = re.search(rf"^{re.escape(AnalystAgent._CELL_TIMEOUT_MARKER)}(\d+)$", code, flags=re.MULTILINE)
    assert limit and tools
    assert int(limit.group(1)) == AnalystAgent._sdd_step_cell_timeout(tools, pc, n_rungs=3)


@pytest.mark.parametrize("prev", [None, "3600", "90000"])
def test_the_limit_holds_for_that_cell_only(monkeypatch, prev):
    if prev is None:
        monkeypatch.delenv("SE_KERNEL_CELL_TIMEOUT_SEC", raising=False)
    else:
        monkeypatch.setenv("SE_KERNEL_CELL_TIMEOUT_SEC", prev)
    seen = []
    executor = types.SimpleNamespace(run_last_cell=lambda nb: seen.append(os.environ.get("SE_KERNEL_CELL_TIMEOUT_SEC"))
                                     or (True, "", nb))
    AnalystAgent._run_cell_with_timeout(executor, "nb", 15454)
    assert seen == [str(max(15454, int(prev or 7200)))]                                 # raised, never lowered
    assert os.environ.get("SE_KERNEL_CELL_TIMEOUT_SEC") == prev                        # and put back


def test_a_verified_step_that_times_out_fails_without_an_llm_rewrite(monkeypatch):
    """The real execute_step_direct, with a stand-in kernel whose code cell reports the executor's timeout."""
    agent = AnalystAgent.__new__(AnalystAgent)
    calls = {"fix": 0, "stopped": 0, "limits": []}
    code = f"{AnalystAgent._CELL_TIMEOUT_MARKER}15454\nx = 1\n"

    class Kernel:
        max_fix_attempts = 3

        def start_persistent_kernel(self):
            return True

        def create_initial_notebook(self, goal):
            import nbformat as nbf
            nb = nbf.v4.new_notebook()
            nb.cells.append(nbf.v4.new_code_cell("setup = 1"))
            return nb

        def run_last_cell(self, nb):
            if nb.cells[-1].source.startswith(AnalystAgent._CELL_TIMEOUT_MARKER):
                calls["limits"].append(os.environ.get("SE_KERNEL_CELL_TIMEOUT_SEC"))
                return False, "Cell execution timed out after 15454s without reaching idle state", nb
            return True, "", nb

        def fix_code(self, code, err):
            calls["fix"] += 1
            return code

        def stop_persistent_kernel(self):
            calls["stopped"] += 1

    agent.executor = Kernel()
    monkeypatch.setattr(agent, "_build_direct_prompt", lambda *a, **k: "", raising=False)
    monkeypatch.setattr(AnalystAgent, "_verified_direct_code_override", staticmethod(lambda *a, **k: code))
    monkeypatch.setattr(agent, "_repair_syntax_before_kernel", lambda executor, c: c, raising=False)
    step = types.SimpleNamespace(scale_goal="Detect spatial domains", scale_name="sdd",
                                 skill_category="spatial_domain_detection")
    with pytest.raises(RuntimeError, match="not handed to the LLM"):
        agent.execute_step_direct(step, "", 0, domain_context=None, platform_context=None)
    assert calls == {"fix": 0, "stopped": 1, "limits": ["15454"]}
