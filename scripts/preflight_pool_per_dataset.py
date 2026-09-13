#!/usr/bin/env python3
"""Before a 13-hour frozen run: does every queued dataset get a pool that can
actually produce a consensus?

The co-association consensus refuses fewer than three partitions, and partitions
= runnable tools x ladder rungs. A dataset whose derived pool leaves one tool
with no in-process template contributes one partition, the consensus is skipped,
and the run still exits 0 -- the failure is silent and only visible afterwards as
a missing column. Checking it costs seconds; finding it afterwards costs the run.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import sys

sys.path.insert(0, "src")
sys.path.insert(0, ".")

from run_agent import DATASETS, _DATASET_PLATFORM  # noqa: E402
from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402

os.environ.setdefault("RUN19_OUT", "/tmp/preflight")
_spec = importlib.util.spec_from_file_location("driver", "scripts/run19_driver.py")
_driver = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_driver)

MIN_PARTITIONS = 3   # the consensus's own refusal threshold
RUNGS = 3            # ladder width 1 either side of the centre


class _Step:
    """Mirrors what the planner emits: tool names in scale_goal, plus a selection."""
    scale_name = "spatial domain identification"
    scale_goal = "Identify spatial domains using graphst, banksy, stagate and spagcn."
    selected_tools = ["graphst", "banksy", "stagate", "spagcn"]
    description = action = scale_goal
    name = scale_name
    function = "spatial_domain_identification"


def main() -> int:
    print(f"{'dataset':<32}{'platform':<12}{'runnable pool':<44}{'parts':>6}")
    failures: list[tuple[str, int]] = []
    for key, _ in _driver.QUEUE:
        ds = DATASETS.get(key)
        if ds is None:
            print(f"{key:<32}NOT IN REGISTRY")
            failures.append((key, -1))
            continue

        class Ctx:
            pass

        ctx = Ctx()
        ctx.platform = ds.get("platform") or _DATASET_PLATFORM.get(key, "visium")
        ctx.n_obs, ctx.n_vars = 4000, 20000
        ctx.has_he_image = bool(ds.get("has_he_image", False))
        with contextlib.redirect_stdout(io.StringIO()):
            pool = AnalystAgent._direct_tools_for_step(_Step(), platform_context=ctx)
        runnable = [t for t in pool if AnalystAgent._verified_direct_tool_code(t)]
        parts = len(runnable) * RUNGS
        flag = "" if parts >= MIN_PARTITIONS else "  <-- CONSENSUS WOULD BE SKIPPED"
        print(f"{key:<32}{ctx.platform:<12}{str(runnable):<44}{parts:>6}{flag}")
        if parts < MIN_PARTITIONS:
            failures.append((key, parts))
    print()
    if failures:
        print(f"REFUSING TO FREEZE: {failures}")
        return 1
    print(f"all {len(_driver.QUEUE)} datasets reach at least {MIN_PARTITIONS} partitions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
