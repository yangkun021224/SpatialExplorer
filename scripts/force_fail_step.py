#!/usr/bin/env python3
"""Force an orchestrator step to fail so the replan branch gets exercised.

This is a testing/observation tool, not a production path. It monkey-
patches `AnalystAgent.execute_step_direct` so that the N-th step raises
a `RuntimeError("forced failure for replan test")`. The orchestrator's
`_should_inject_fix_step` then fires and `inject_fix_step` synthesises a
[FIX] step — producing a `result.json` with a populated `replan_events`
list that can be used as e2e evidence for Phase 5 P0-2.

Usage (from the project root, in PowerShell):

    $env:PYTHONUTF8 = "1"
    $env:PYTHONUNBUFFERED = "1"
    $env:PYTHONPATH = "src;vendored"
    python -u scripts/force_fail_step.py --dataset mouse_brain --fail-at-step 2

The script delegates the actual run to `run_agent.main`, so any flag
accepted by run_agent.py can be passed after `--`. The only required
arg is `--fail-at-step`. Everything else defaults to a short fast-mode
direct-mode run.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
for p in [str(PROJECT_ROOT / "src"), str(PROJECT_ROOT / "vendored")]:
    if p not in sys.path:
        sys.path.insert(0, p)


def _patch_analyst(fail_at_step: int, on_pass_outcome: str) -> None:
    """Replace AnalystAgent.execute_step_direct with a failure-injecting wrapper."""
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    original = AnalystAgent.execute_step_direct
    state = {"step_index": 0}

    def wrapped(self, step, past_analyses, analysis_idx=0, domain_context=None):
        state["step_index"] += 1
        current = state["step_index"]
        is_fix = bool(getattr(step, "is_fix_step", False))
        # Only fail the Nth *original* step, never the injected fix step.
        if current == fail_at_step and not is_fix:
            print(
                f"\n[force_fail_step] Injecting failure at step {current} "
                f"'{step.scale_name}' (skill='{step.skill_name}')"
            )
            raise RuntimeError(
                f"forced failure for replan test (step {current})"
            )
        print(f"\n[force_fail_step] Passing through step {current} "
              f"(is_fix_step={is_fix})")
        return original(self, step, past_analyses, analysis_idx=analysis_idx,
                        domain_context=domain_context)

    AnalystAgent.execute_step_direct = wrapped
    print(
        f"[force_fail_step] AnalystAgent.execute_step_direct patched "
        f"— step {fail_at_step} will raise RuntimeError"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default="mouse_brain",
                        help="Dataset key; forwarded to run_agent.py")
    parser.add_argument("--fail-at-step", type=int, default=2,
                        help="1-indexed step position to inject failure at")
    parser.add_argument("--max-steps", type=int, default=3,
                        help="Cap plan length so the run finishes quickly")
    args, passthrough = parser.parse_known_args()

    if args.fail_at_step < 1:
        print("--fail-at-step must be >= 1", file=sys.stderr)
        return 2

    _patch_analyst(fail_at_step=args.fail_at_step, on_pass_outcome="ok")

    # Rebuild argv for run_agent.main()
    rebuilt = [
        "run_agent.py",
        "--dataset", args.dataset,
        "--max-steps", str(args.max_steps),
        "--fast-mode",
        "--direct-mode",
    ] + list(passthrough)
    old_argv = sys.argv
    sys.argv = rebuilt
    try:
        import run_agent
        run_agent.main()
    finally:
        sys.argv = old_argv

    print(
        f"\n[force_fail_step] Run complete. Check "
        f"outputs/{args.dataset}_<timestamp>/result.json::replan_events "
        f"for the injected fix step."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
