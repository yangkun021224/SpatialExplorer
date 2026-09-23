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
    # _verified_direct_code_override refuses anything whose skill_category is not
    # this, and without it the emitter returned None for every dataset -- so the
    # ladder/consensus check below reported NO CONSENSUS for all nineteen,
    # including twelve slices measured producing 48 partitions each. A check that
    # fails for everything is exactly as useless as one that passes everything.
    skill_category = "spatial_domain_detection"
    scale_name = "spatial domain identification"
    scale_goal = "Identify spatial domains using graphst, banksy, stagate and spagcn."
    selected_tools = ["graphst", "banksy", "stagate", "spagcn"]
    description = action = scale_goal
    name = scale_name
    function = "spatial_domain_identification"


def _self_check() -> str | None:
    """Does the ladder/consensus check work at all?

    Verified against a configuration already measured in a live run: Visium at
    DLPFC's shape derives four tools and every run20 DLPFC slice printed
    `CONSENSUS_DOMAINS: from 48 partitions`. If the emitter comes back without a
    ladder HERE, the checker is broken, not the pipeline, and this script must
    say so instead of condemning nineteen datasets.
    """
    ctx = PlatformContext(platform="visium", n_obs=4221, n_vars=33538,
                          resolution_um=0.0, has_he_image=False)
    with contextlib.redirect_stdout(io.StringIO()):
        code = AnalystAgent._verified_direct_code_override(
            _Step(), domain_context={"n_classes": 7}, platform_context=ctx) or ""
    if not code:
        return "emitter returned nothing for a known-good Visium step"
    missing = [n for n in ("_ladder_ks", "consensus_domains") if n not in code]
    if missing:
        return f"known-good Visium step emitted no {missing}"
    return None


def main() -> int:
    broken = _self_check()
    if broken:
        print(f"PREFLIGHT IS BROKEN, NOT THE PIPELINE: {broken}")
        print("Refusing to report per-dataset verdicts from a check that cannot pass.")
        return 3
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
        # `len(runnable) * RUNGS` is what the architecture INTENDS, not what the
        # code does: run20 cleared starmap_benchmarkst this way (1 tool x 3 rungs
        # = 3 partitions) and the run then emitted the bare single-tool template
        # -- no ladder, no consensus, the pre-merge architecture. The first
        # version of this script made the same class of mistake with a fabricated
        # context. So ask the emitter, and believe only what comes back.
        with contextlib.redirect_stdout(io.StringIO()):
            emitted = AnalystAgent._verified_direct_code_override(
                _Step(), domain_context={"n_classes": 7},
                platform_context=ctx) or ""
        has_ladder = "_ladder_ks" in emitted
        has_consensus = "consensus_domains" in emitted
        parts = len(runnable) * (RUNGS if has_ladder else 1)
        problems = []
        if not has_ladder:
            problems.append("NO LADDER")
        if not has_consensus:
            problems.append("NO CONSENSUS")
        if parts < MIN_PARTITIONS:
            problems.append("BELOW THRESHOLD")
        flag = ("  <-- " + ", ".join(problems)) if problems else ""
        print(f"{key:<32}{ctx.platform:<12}{str(runnable):<44}{parts:>6}{flag}")
        if problems:
            failures.append((key, ", ".join(problems)))
    print()
    if failures:
        print(f"REFUSING TO FREEZE: {failures}")
        return 1
    print(f"all {len(_driver.QUEUE)} datasets emit the ladder and the consensus, "
          f"and reach at least {MIN_PARTITIONS} partitions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
