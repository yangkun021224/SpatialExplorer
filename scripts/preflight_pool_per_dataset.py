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

import h5py  # noqa: E402

from run_agent import DATASETS, _DATASET_PLATFORM, _resolve_data_path  # noqa: E402
from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402
from spatial_explorer.data_io.platform_context import PlatformContext  # noqa: E402

os.environ.setdefault("RUN19_OUT", "/tmp/preflight")
_spec = importlib.util.spec_from_file_location("driver", "scripts/run19_driver.py")
_driver = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_driver)

MIN_PARTITIONS = 3   # the consensus's own refusal threshold
RUNGS = 3            # ladder width 1 either side of the centre

# The first version of this script invented a stand-in context with made-up
# n_obs/n_vars. That hid the very bug it was meant to catch: on Visium the run
# built NO context at all, the derivation read platform='' and declined without
# a word, and 14 of the 19 datasets silently used the hardcoded pair. The shapes
# below are read from each dataset's own file, and the separate invariant --
# that run_agent builds a context on every platform -- is enforced by
# tests/trace_st/test_platform_context_reaches_the_pool.py.


def _shape_and_image(h5ad_path: str) -> tuple[int, int, bool]:
    """n_obs, n_vars and whether an H&E image rides along, without loading X."""
    with h5py.File(h5ad_path, "r") as f:
        def _len(group: str) -> int:
            g = f[group]
            key = g.attrs.get("_index", "_index")
            key = key.decode() if isinstance(key, bytes) else key
            node = g[key] if key in g else g[sorted(g.keys())[0]]
            return len(node["codes"]) if isinstance(node, h5py.Group) else node.shape[0]
        has_he = "spatial" in f.get("uns", {})
        return _len("obs"), _len("var"), bool(has_he)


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

        platform = ds.get("platform") or _DATASET_PLATFORM.get(key, "visium")
        path = _resolve_data_path(key, ds.get("h5ad_path") or ds.get("data_path") or "")
        try:
            n_obs, n_vars, has_he = _shape_and_image(path)
        except (OSError, KeyError, IndexError) as exc:
            print(f"{key:<32}{platform:<12}CANNOT READ {type(exc).__name__}: {exc}")
            failures.append((key, -2))
            continue
        ctx = PlatformContext(platform=platform, n_obs=n_obs, n_vars=n_vars,
                              resolution_um=0.0, has_he_image=has_he)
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
