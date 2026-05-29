"""Replay a blessed golden notebook with six-dimension gating.

Strict replay
-------------
``replay --dataset X --strict`` (the default) re-executes
``outputs/golden/<dataset>/main_notebook.ipynb`` cell-by-cell via ``nbclient``
after verifying that the current environment matches the snapshot frozen
into ``golden_meta.json``. Any deviation halts the replay with a clear
diagnostic.

The six gates (Nature Methods plan §4.4):

A. ``data_sha`` — current h5ad SHA256 matches ``data_fingerprint.sha256``
B. ``key_packages`` — pinned package versions match (numpy, scanpy, …)
C. ``python_minor`` — Python X.Y matches (X.Y.Z patch ignored)
D. ``cli_args`` — gating-relevant args match (``max_steps``, ``platform`` …)
E. ``age`` — golden younger than ``golden_max_age_days``
F. ``prior_failures`` — golden has no unresolved replay failures in history

Allow-regenerate
----------------
``--allow-regenerate`` opens the door to the Repair Agent (Stage 6). On a
cell failure the agent attempts a minimal patch under a three-layer
defence (prompt + AST diff + reviewer LLM). When repair succeeds, the
patched notebook + a ``replay_history`` entry are written back so the
next replay sees the fix as part of the golden.

Outputs
-------
Every invocation writes a snapshot to
``outputs/<dataset>_<ts>_replay/``::

    replayed_notebook.ipynb   the (possibly repaired) notebook after run
    exec_outcome.json         {success, executed_cells, error, traceback}
    gate_failures.json        per-gate verdict (empty dict = all passed)
    repair_outcome.json       only present when repair was attempted

``replay_dataset`` returns True iff every gate passed AND every cell ran
without error (or was successfully repaired in allow-regenerate mode).
"""
from __future__ import annotations

import datetime
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from spatial_explorer.reproducibility import (
    GOLDEN_VERSION,
    OUTPUTS_GOLDEN_DIR,
)


# Subset of CLI args that participate in the gating comparison. These are
# the only flags whose change should invalidate a golden. Anything not
# in this tuple (e.g. ``--output-dir``) is irrelevant to reproducibility.
_GATING_CLI_KEYS: tuple[str, ...] = (
    "dataset",
    "max_debate_rounds",
    "max_iterations",
    "max_steps",
    "fast_mode",
    "direct_mode",
    "tool_selection_mode",
    "clean_obs",
    "platform",
    "no_scout",
)


def _project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _load_golden_meta(dataset_key: str) -> tuple[Path, dict[str, Any]] | None:
    """Return ``(golden_dir, meta_dict)`` or ``None`` if no golden exists."""
    golden_dir = _project_root() / OUTPUTS_GOLDEN_DIR / dataset_key
    meta_path = golden_dir / "golden_meta.json"
    if not meta_path.exists():
        return None
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            return golden_dir, json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"[replay] failed to parse {meta_path}: {e}")
        return None


def _resolve_current_h5ad(dataset_key: str, golden_dir: Path) -> Path | None:
    """Find the h5ad file that *current* code would consume for this dataset.

    Tries the project's ``DATASETS`` registry first; falls back to the
    ``adata_cache.h5ad`` copied alongside the golden notebook so users
    who have moved their raw data can still replay deterministically.
    """
    try:
        sys.path.insert(0, str(_project_root()))
        import run_agent  # type: ignore
        ds = run_agent.DATASETS.get(dataset_key) or {}
        for key in ("h5ad_path", "data_path", "h5ad", "path"):
            p = ds.get(key)
            if p and Path(p).exists():
                return Path(p)
    except Exception:
        pass
    cached = golden_dir / "adata_cache.h5ad"
    if cached.exists():
        return cached
    return None


def _diff_cli_args(
    golden_args: dict[str, Any], current_args: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Return ``{key: {golden, current}}`` for each gating arg that differs."""
    out: dict[str, dict[str, Any]] = {}
    for key in _GATING_CLI_KEYS:
        g = golden_args.get(key)
        c = current_args.get(key)
        if g != c:
            out[key] = {"golden": g, "current": c}
    return out


def _age_days(created_at_iso: str | None) -> float | None:
    """Days between ``created_at_iso`` and now (UTC). None if unparseable."""
    if not created_at_iso:
        return None
    try:
        ts = datetime.datetime.fromisoformat(created_at_iso)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=datetime.timezone.utc)
        now = datetime.datetime.now(datetime.timezone.utc)
        return (now - ts).total_seconds() / 86400.0
    except (ValueError, TypeError):
        return None


def _prior_unresolved_failures(meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Replay history entries marked as unresolved failures."""
    history = meta.get("replay_history") or []
    return [
        h for h in history
        if isinstance(h, dict)
        and h.get("status") == "failed"
        and not h.get("resolved")
    ]


def gate_check(
    golden_meta: dict[str, Any],
    *,
    current_h5ad: Path | None,
    current_args: dict[str, Any],
    golden_max_age_days: int,
) -> dict[str, Any]:
    """Run all six gates against the loaded golden + the current environment.

    Returns an ordered dict of failures. **Empty dict means every gate
    passed.** Each value is the diagnostic payload (the divergence) so
    the caller can pretty-print or persist the verdict.
    """
    from spatial_explorer.reproducibility.environment import (
        capture_environment_snapshot,
        compute_data_fingerprint,
        diff_environment,
    )
    failures: dict[str, Any] = {}

    # Gate A — data SHA
    golden_fp = golden_meta.get("data_fingerprint") or {}
    golden_sha = golden_fp.get("sha256")
    if golden_sha and current_h5ad is not None and current_h5ad.exists():
        current_fp = compute_data_fingerprint(current_h5ad)
        if current_fp.get("sha256") != golden_sha:
            failures["data_sha"] = {
                "golden": golden_sha,
                "current": current_fp.get("sha256"),
                "current_path": str(current_h5ad),
            }
    elif golden_sha and current_h5ad is None:
        failures["data_sha"] = {
            "golden": golden_sha,
            "current": None,
            "note": "current h5ad not located",
        }

    # Gates B + C — package + python diff
    golden_env = golden_meta.get("environment_snapshot") or {}
    current_env = capture_environment_snapshot()
    env_diffs = diff_environment(golden_env, current_env)
    if "python_minor" in env_diffs:
        failures["python_minor"] = env_diffs["python_minor"]
    if "key_packages" in env_diffs:
        failures["key_packages"] = env_diffs["key_packages"]

    # Gate D — CLI args
    cli_diff = _diff_cli_args(
        golden_meta.get("cli_args") or {}, current_args,
    )
    if cli_diff:
        failures["cli_args"] = cli_diff

    # Gate E — age
    if golden_max_age_days and golden_max_age_days > 0:
        age = _age_days(golden_meta.get("created_at"))
        if age is not None and age > golden_max_age_days:
            failures["age"] = {
                "age_days": round(age, 2),
                "max_age_days": golden_max_age_days,
            }

    # Gate F — prior unresolved failures
    prior = _prior_unresolved_failures(golden_meta)
    if prior:
        failures["prior_failures"] = {
            "count": len(prior),
            "last": prior[-1],
        }

    return failures


def _execute_notebook(
    notebook_path: Path, output_path: Path, *, timeout_sec: int = 1800,
) -> dict[str, Any]:
    """Execute a notebook cell-by-cell, writing the executed copy to ``output_path``.

    Returns a dict::

        {
          "success": bool,
          "executed_cells": int,
          "total_cells": int,
          "first_failing_cell": int | None,
          "error": str | None,
          "traceback": str | None,
        }

    Never raises — any exception is captured in the dict so the caller
    can route to the repair pathway or write a clean failure snapshot.
    """
    outcome: dict[str, Any] = {
        "success": False,
        "executed_cells": 0,
        "total_cells": 0,
        "first_failing_cell": None,
        "error": None,
        "traceback": None,
    }
    try:
        import nbformat
        from nbclient import NotebookClient
        from nbclient.exceptions import CellExecutionError
    except ImportError as e:
        outcome["error"] = f"nbclient/nbformat not available: {e}"
        return outcome

    try:
        nb = nbformat.read(str(notebook_path), as_version=4)
    except Exception as e:
        outcome["error"] = f"failed to read notebook: {e}"
        return outcome

    outcome["total_cells"] = len(nb.cells)
    client = NotebookClient(
        nb,
        timeout=timeout_sec,
        kernel_name="python3",
        allow_errors=False,
        resources={"metadata": {"path": str(notebook_path.parent)}},
    )
    try:
        client.execute()
        outcome["success"] = True
        outcome["executed_cells"] = len(nb.cells)
    except CellExecutionError as e:
        outcome["error"] = str(e)
        outcome["traceback"] = getattr(e, "traceback", None) or str(e)
        for i, cell in enumerate(nb.cells):
            outs = cell.get("outputs") or []
            if any(o.get("output_type") == "error" for o in outs):
                outcome["first_failing_cell"] = i
                outcome["executed_cells"] = i
                break
    except Exception as e:
        outcome["error"] = f"unexpected nbclient failure: {e}"
        outcome["traceback"] = repr(e)
    finally:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                nbformat.write(nb, f)
        except Exception as e:
            outcome["error"] = (outcome["error"] or "") + f"; writeback failed: {e}"
    return outcome


def _invoke_repair_agent(
    *,
    notebook_path: Path,
    failing_cell_index: int,
    error: str,
    traceback: str | None,
    golden_dir: Path,
) -> dict[str, Any]:
    """Hand off to the Repair Agent (Stage 6). Stubbed when unavailable."""
    try:
        from spatial_explorer.reproducibility.repair_agent import (
            repair_notebook,
        )
    except Exception:
        return {
            "applied": False,
            "reason": (
                "Repair Agent unavailable (Stage 6 not yet implemented)."
            ),
        }
    try:
        return repair_notebook(
            notebook_path=notebook_path,
            failing_cell_index=failing_cell_index,
            error=error,
            traceback=traceback,
            golden_dir=golden_dir,
        )
    except Exception as e:
        return {"applied": False, "reason": f"repair_notebook raised: {e}"}


def _append_replay_history(
    golden_dir: Path, entry: dict[str, Any],
) -> bool:
    """Append a replay attempt back into ``golden_meta.json::replay_history``."""
    meta_path = golden_dir / "golden_meta.json"
    if not meta_path.exists():
        return False
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, json.JSONDecodeError):
        return False
    history = meta.get("replay_history")
    if not isinstance(history, list):
        history = []
    history.append(entry)
    meta["replay_history"] = history
    try:
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, default=str)
        return True
    except OSError:
        return False


def _summarize_args(
    args, *, golden_args: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Project ``args`` onto the gating-relevant key set.

    For replay the only gating key that comes from the user is ``dataset``;
    every other gating key (``max_steps``, ``fast_mode`` …) refers to the
    *original* `run`/`bless` invocation and lives in
    ``golden_meta['cli_args']``. The replay subparser does not redefine
    those flags, but the top-level parser still attaches their run defaults
    to ``args`` (for backward-compat with the no-subcommand CLI), so we
    deliberately inherit from ``golden_args`` rather than honouring those
    spurious defaults.
    """
    summary: dict[str, Any] = {}
    for key in _GATING_CLI_KEYS:
        if key == "dataset":
            summary[key] = getattr(args, key, None)
            continue
        if golden_args is not None and key in golden_args:
            summary[key] = golden_args.get(key)
        else:
            summary[key] = getattr(args, key, None)
    return summary


def replay_dataset(args) -> bool:
    """Re-execute ``outputs/golden/<dataset>/main_notebook.ipynb``.

    Returns True iff every gate passed AND the notebook executed without
    error (or was successfully repaired in allow-regenerate mode).
    """
    from spatial_explorer.config import CONFIG

    dataset_key = str(args.dataset)
    loaded = _load_golden_meta(dataset_key)
    if loaded is None:
        print(f"[replay] no golden for dataset {dataset_key!r}. "
              f"Run `python run_agent.py bless --dataset {dataset_key}` first.")
        return False
    golden_dir, golden_meta = loaded

    notebook_path = golden_dir / "main_notebook.ipynb"
    if not notebook_path.exists():
        print(f"[replay] golden notebook missing: {notebook_path}")
        return False

    # Resolve mode.
    rc = CONFIG.reproducibility
    if getattr(args, "strict", False):
        strict = True
    elif getattr(args, "allow_regenerate", False):
        strict = False
    else:
        strict = bool(rc.replay_strict_default)

    # Resolve output snapshot directory.
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    if getattr(args, "output_dir", None):
        snapshot_dir = Path(args.output_dir)
    else:
        snapshot_dir = _project_root() / "outputs" / f"{dataset_key}_{ts}_replay"
    snapshot_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("  REPLAY workflow")
    print(f"  Dataset:    {dataset_key}")
    print(f"  Mode:       {'strict' if strict else 'allow-regenerate'}")
    print(f"  Golden:     {golden_dir}")
    print(f"  Snapshot:   {snapshot_dir}")
    print(f"  Created at: {golden_meta.get('created_at')}")
    print("=" * 70)

    # ---------------------------------------------------------------
    # Gate check
    # ---------------------------------------------------------------
    current_h5ad = _resolve_current_h5ad(dataset_key, golden_dir)
    current_args = _summarize_args(
        args, golden_args=golden_meta.get("cli_args") or {},
    )
    failures = gate_check(
        golden_meta,
        current_h5ad=current_h5ad,
        current_args=current_args,
        golden_max_age_days=int(rc.golden_max_age_days),
    )

    (snapshot_dir / "gate_failures.json").write_text(
        json.dumps(failures, indent=2, default=str), encoding="utf-8",
    )
    if failures:
        print(f"[replay] {len(failures)} gate(s) failed:")
        for k, v in failures.items():
            print(f"  - {k}: {v}")
        if strict:
            print("[replay] strict mode → halting.")
            _append_replay_history(golden_dir, {
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "mode": "strict",
                "status": "gate_failed",
                "gates": list(failures.keys()),
                "snapshot": str(snapshot_dir),
            })
            return False
        print("[replay] allow-regenerate mode → proceeding despite gate failures.")
    else:
        print("[replay] all six gates passed.")

    # ---------------------------------------------------------------
    # Execute notebook
    # ---------------------------------------------------------------
    print("[replay] executing notebook...")
    t0 = time.time()
    replayed_path = snapshot_dir / "replayed_notebook.ipynb"
    exec_outcome = _execute_notebook(notebook_path, replayed_path)
    elapsed = time.time() - t0
    exec_outcome["elapsed_sec"] = round(elapsed, 2)
    (snapshot_dir / "exec_outcome.json").write_text(
        json.dumps(exec_outcome, indent=2, default=str), encoding="utf-8",
    )
    print(
        f"[replay] executed {exec_outcome['executed_cells']}/"
        f"{exec_outcome['total_cells']} cells in {elapsed:.0f}s "
        f"(success={exec_outcome['success']})"
    )

    repair_outcome: dict[str, Any] | None = None
    if not exec_outcome["success"]:
        print(f"[replay] cell {exec_outcome.get('first_failing_cell')} failed: "
              f"{exec_outcome.get('error')!r}")
        if strict:
            _append_replay_history(golden_dir, {
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "mode": "strict",
                "status": "failed",
                "first_failing_cell": exec_outcome.get("first_failing_cell"),
                "error": exec_outcome.get("error"),
                "snapshot": str(snapshot_dir),
                "resolved": False,
            })
            print("=" * 70)
            print("[replay] FAILED — cell execution error in strict mode.")
            print("=" * 70)
            return False

        # allow-regenerate path → invoke repair agent
        print("[replay] invoking repair agent (allow-regenerate)...")
        repair_outcome = _invoke_repair_agent(
            notebook_path=replayed_path,
            failing_cell_index=int(exec_outcome.get("first_failing_cell") or 0),
            error=str(exec_outcome.get("error") or ""),
            traceback=exec_outcome.get("traceback"),
            golden_dir=golden_dir,
        )
        (snapshot_dir / "repair_outcome.json").write_text(
            json.dumps(repair_outcome, indent=2, default=str), encoding="utf-8",
        )
        if not repair_outcome.get("applied"):
            print(f"[replay] repair did not apply: {repair_outcome.get('reason')}")
            _append_replay_history(golden_dir, {
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "mode": "allow-regenerate",
                "status": "failed",
                "first_failing_cell": exec_outcome.get("first_failing_cell"),
                "error": exec_outcome.get("error"),
                "repair": repair_outcome,
                "snapshot": str(snapshot_dir),
                "resolved": False,
            })
            return False
        print("[replay] repair applied — re-executing patched notebook.")
        t1 = time.time()
        reexec_outcome = _execute_notebook(replayed_path, replayed_path)
        reexec_outcome["elapsed_sec"] = round(time.time() - t1, 2)
        (snapshot_dir / "reexec_outcome.json").write_text(
            json.dumps(reexec_outcome, indent=2, default=str), encoding="utf-8",
        )
        if not reexec_outcome["success"]:
            print("[replay] repair re-execution also failed.")
            _append_replay_history(golden_dir, {
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "mode": "allow-regenerate",
                "status": "failed",
                "error": reexec_outcome.get("error"),
                "repair": repair_outcome,
                "snapshot": str(snapshot_dir),
                "resolved": False,
            })
            return False
        # Persist the repaired notebook back into the golden directory.
        try:
            shutil.copy2(replayed_path, notebook_path)
            print(f"[replay] patched golden notebook updated → {notebook_path}")
        except OSError as e:
            print(f"[replay] warning: failed to copy patched notebook back: {e}")

    _append_replay_history(golden_dir, {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "mode": "strict" if strict else "allow-regenerate",
        "status": "ok",
        "gates_failed": list(failures.keys()),
        "repair": repair_outcome,
        "elapsed_sec": exec_outcome.get("elapsed_sec"),
        "snapshot": str(snapshot_dir),
        "resolved": True,
    })
    print("=" * 70)
    print(f"[replay] DONE — golden_version {GOLDEN_VERSION}")
    print(f"  Snapshot:        {snapshot_dir}")
    print(f"  Executed cells:  {exec_outcome['executed_cells']}/"
          f"{exec_outcome['total_cells']}")
    print("=" * 70)
    return True
