"""Bless K candidate runs and select the best as golden.

Note on ``_safe_mkdir`` below: WSL drvfs over NTFS sometimes raises
``FileExistsError`` from ``pathlib.Path.mkdir(exist_ok=True)`` because
``is_dir()`` reads a stale NTFS inode and returns False, so the
``exist_ok`` branch never fires. Every ``mkdir`` in this module goes
through ``_safe_mkdir`` to verify with ``os.path.isdir`` before
propagating the error.

The bless workflow is the deployment-time step that pins a single
"golden" pipeline result per dataset, used by ``replay`` to detect
regressions and by ``eval`` as the calibration baseline. K
independent candidate runs are scored via
``reproducibility.scoring.score_run`` and the highest scorer is
copied into ``outputs/golden/<dataset>/`` together with a
``golden_meta.json`` snapshot of:

- environment fingerprint (git SHA, package versions, CUDA)
- data fingerprint (SHA256 of the source h5ad)
- the full per-candidate scoring breakdown (so reviewers can
  reproduce the selection)
- the CLI arguments the candidate was generated with
- ISO 8601 timestamp + ``golden_version``

See plan §4.6 for the pre-registration anchor.
"""
from __future__ import annotations

import datetime
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from spatial_explorer.reproducibility import (
    GOLDEN_VERSION,
    OUTPUTS_BLESS_DIR,
    OUTPUTS_GOLDEN_DIR,
)


def _safe_mkdir(p: Path) -> None:
    """``mkdir(parents=True, exist_ok=True)`` resilient to WSL drvfs glitches.

    See module docstring — drvfs can raise ``FileExistsError`` on a real
    directory because pathlib's ``is_dir()`` reads stale NTFS metadata.
    """
    try:
        p.mkdir(parents=True, exist_ok=True)
    except FileExistsError:
        if not os.path.isdir(p):
            raise


# ---------------------------------------------------------------------------
# Resource detection — adaptive parallelism
# ---------------------------------------------------------------------------

def _detect_free_gpu_mem_gb() -> float | None:
    """Free GPU memory (GB) on device 0 via ``nvidia-smi``. ``None`` if unavailable."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi",
             "--query-gpu=memory.free",
             "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except (FileNotFoundError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired):
        return None
    lines = [l.strip() for l in out.decode().splitlines() if l.strip()]
    if not lines:
        return None
    try:
        # MiB → GiB
        return float(lines[0]) / 1024.0
    except ValueError:
        return None


def _detect_free_ram_gb() -> float | None:
    """Available RAM (GB) via ``psutil``. ``None`` if psutil missing."""
    try:
        import psutil
        return psutil.virtual_memory().available / (1024 ** 3)
    except Exception:
        return None


def compute_adaptive_parallelism(
    k_target: int,
    gpu_mem_per_run_gb: float,
    ram_per_run_gb: float,
    max_parallel: int,
    *,
    free_gpu_gb: float | None = None,
    free_ram_gb: float | None = None,
) -> dict[str, Any]:
    """K_actual = max(1, min(K_target, K_by_gpu, K_by_ram, max_parallel)).

    Returns a dict with the chosen value plus debug info so the
    bless log can explain the decision to the user.
    """
    if free_gpu_gb is None:
        free_gpu_gb = _detect_free_gpu_mem_gb()
    if free_ram_gb is None:
        free_ram_gb = _detect_free_ram_gb()

    debug: dict[str, Any] = {
        "k_target": k_target,
        "max_parallel": max_parallel,
        "gpu_mem_per_run_gb": gpu_mem_per_run_gb,
        "ram_per_run_gb": ram_per_run_gb,
        "free_gpu_gb": free_gpu_gb,
        "free_ram_gb": free_ram_gb,
    }

    candidates = [int(k_target), int(max_parallel)]
    if free_gpu_gb is not None and gpu_mem_per_run_gb > 0:
        k_by_gpu = max(1, int(free_gpu_gb // gpu_mem_per_run_gb))
        debug["k_by_gpu"] = k_by_gpu
        candidates.append(k_by_gpu)
    else:
        debug["k_by_gpu"] = None
    if free_ram_gb is not None and ram_per_run_gb > 0:
        k_by_ram = max(1, int(free_ram_gb // ram_per_run_gb))
        debug["k_by_ram"] = k_by_ram
        candidates.append(k_by_ram)
    else:
        debug["k_by_ram"] = None

    k_actual = max(1, min(candidates))
    debug["k_actual"] = k_actual
    return debug


# ---------------------------------------------------------------------------
# Candidate launch
# ---------------------------------------------------------------------------

def _serialize_run_args(args, candidate_dir: Path) -> list[str]:
    """Render an args namespace as a ``run_agent.py run ...`` argv list."""
    cmd: list[str] = [
        sys.executable, "run_agent.py", "run",
        "--dataset", str(args.dataset),
        "--user-goal", str(args.user_goal),
        "--output-dir", str(candidate_dir),
        "--max-debate-rounds", str(args.max_debate_rounds),
        "--max-iterations", str(args.max_iterations),
        "--max-steps", str(args.max_steps),
        "--tool-selection-mode", str(args.tool_selection_mode),
        "--platform", str(getattr(args, "platform", "auto") or "auto"),
    ]
    if getattr(args, "fast_mode", False):
        cmd.append("--fast-mode")
    if getattr(args, "direct_mode", False):
        cmd.append("--direct-mode")
    if getattr(args, "no_scout", False):
        cmd.append("--no-scout")
    # BooleanOptionalAction — emit explicit no-flag when disabled.
    if getattr(args, "clean_obs", True) is False:
        cmd.append("--no-clean-obs")
    return cmd


def _has_complete_result(candidate_dir: Path) -> bool:
    rj = candidate_dir / "result.json"
    if not rj.exists():
        return False
    try:
        with open(rj, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return False
    rep = data.get("report") if isinstance(data, dict) else None
    if not isinstance(rep, dict):
        return False
    return int(rep.get("total_steps") or 0) > 0


def _project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _launch_subprocess(args, candidate_dir: Path) -> subprocess.Popen:
    _safe_mkdir(candidate_dir)
    cmd = _serialize_run_args(args, candidate_dir)
    log_path = candidate_dir / "run.log"
    log_fh = open(log_path, "w", encoding="utf-8", buffering=1)
    env = os.environ.copy()
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env.setdefault("MPLBACKEND", "Agg")
    print(f"  [bless] launching candidate → {candidate_dir.name}")
    return subprocess.Popen(
        cmd,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
        cwd=str(_project_root()),
        env=env,
    )


def _wait_for_slot(
    running: list[tuple[int, subprocess.Popen, Path]],
    limit: int,
    poll_sec: float = 5.0,
) -> None:
    """Block until ``len(running)`` < ``limit``. Reaps finished children."""
    while len(running) >= limit:
        for i in range(len(running) - 1, -1, -1):
            idx, proc, cdir = running[i]
            rc = proc.poll()
            if rc is not None:
                running.pop(i)
                tag = "ok" if rc == 0 else f"exit={rc}"
                print(f"  [bless] candidate_{idx:02d} finished ({tag})")
        if len(running) >= limit:
            time.sleep(poll_sec)


def _run_candidates(
    args,
    bless_root: Path,
    k_actual: int,
    parallel: int,
    *,
    resume: bool = True,
) -> list[Path]:
    """Run K candidates, returning their directories (in candidate order)."""
    candidate_dirs: list[Path] = [
        bless_root / f"candidate_{i+1:02d}" for i in range(k_actual)
    ]
    running: list[tuple[int, subprocess.Popen, Path]] = []
    for i, cdir in enumerate(candidate_dirs, start=1):
        if resume and _has_complete_result(cdir):
            print(f"  [bless] candidate_{i:02d} already complete — resume")
            continue
        if cdir.exists():
            for entry in cdir.iterdir():
                try:
                    if entry.is_dir():
                        shutil.rmtree(entry, ignore_errors=True)
                    else:
                        entry.unlink()
                except OSError:
                    pass
        _wait_for_slot(running, parallel)
        proc = _launch_subprocess(args, cdir)
        running.append((i, proc, cdir))
    _wait_for_slot(running, 1)
    return candidate_dirs


# ---------------------------------------------------------------------------
# Golden selection + write
# ---------------------------------------------------------------------------

def _score_candidates(candidate_dirs: list[Path]) -> list[dict[str, Any]]:
    from spatial_explorer.reproducibility.scoring import score_run
    scored: list[dict[str, Any]] = []
    for i, cdir in enumerate(candidate_dirs, start=1):
        rj = cdir / "result.json"
        if not rj.exists():
            scored.append({
                "candidate_id": i,
                "candidate_dir": str(cdir),
                "score": 0.0,
                "breakdown": {"error": "result.json missing"},
            })
            continue
        s = score_run(str(rj))
        s["candidate_id"] = i
        s["candidate_dir"] = str(cdir)
        scored.append(s)
    return scored


def _copy_candidate_to_golden(src: Path, dst: Path) -> list[str]:
    """Copy critical artifacts from a winning candidate into the golden dir."""
    _safe_mkdir(dst)
    copied: list[str] = []
    keep_files = (
        "result.json",
        "main_notebook.ipynb",
        "adata_cache.h5ad",
        "scout_report.json",
        "audit_post_run.json",
        "run.log",
    )
    for name in keep_files:
        sp = src / name
        # The agent caches the pipeline adata at <candidate>/data/adata_cache.h5ad
        # (see run_agent._main_body), not at the candidate root. Look there too.
        if not (sp.exists() and sp.is_file()) and name == "adata_cache.h5ad":
            sp = src / "data" / name
        if sp.exists() and sp.is_file():
            dp = dst / name
            try:
                shutil.copy2(sp, dp)
                copied.append(name)
            except OSError as e:
                print(f"  [bless] skip copy {name}: {e}")
    for subdir in ("figures", "sub_notebooks"):
        sp = src / subdir
        if sp.exists() and sp.is_dir():
            dp = dst / subdir
            if dp.exists():
                shutil.rmtree(dp, ignore_errors=True)
            try:
                shutil.copytree(sp, dp)
                copied.append(subdir + "/")
            except OSError as e:
                print(f"  [bless] skip copy {subdir}/: {e}")
    return copied


def _safe_asdict(obj: Any) -> Any:
    if is_dataclass(obj):
        return asdict(obj)
    return obj


def _build_golden_meta(
    *,
    args,
    dataset_key: str,
    scored: list[dict[str, Any]],
    winner_idx: int,
    candidate_dirs: list[Path],
    parallelism_debug: dict[str, Any],
    data_h5ad_path: str | Path | None,
) -> dict[str, Any]:
    from spatial_explorer.reproducibility.environment import (
        capture_environment_snapshot,
        compute_data_fingerprint,
    )
    env_snap = capture_environment_snapshot()
    if data_h5ad_path and os.path.exists(str(data_h5ad_path)):
        data_fp = compute_data_fingerprint(data_h5ad_path)
    else:
        data_fp = {"path": str(data_h5ad_path or ""), "sha256": None,
                   "note": "source h5ad not located"}
    meta = {
        "golden_version": GOLDEN_VERSION,
        "dataset": dataset_key,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "selected_candidate": {
            "candidate_id": scored[winner_idx]["candidate_id"],
            "candidate_dir": scored[winner_idx]["candidate_dir"],
            "score": scored[winner_idx]["score"],
        },
        "scoring_breakdown": scored,
        "environment_snapshot": _safe_asdict(env_snap),
        "data_fingerprint": _safe_asdict(data_fp),
        "cli_args": {
            k: getattr(args, k, None)
            for k in (
                "dataset", "user_goal", "max_debate_rounds",
                "max_iterations", "max_steps", "fast_mode",
                "direct_mode", "tool_selection_mode", "clean_obs",
                "platform", "no_scout", "k", "parallel",
            )
        },
        "parallelism": parallelism_debug,
        "replay_history": [],  # Filled by replay/repair workflow.
    }
    return meta


def _resolve_dataset_h5ad(dataset_key: str) -> Path | None:
    """Best-effort lookup of the source h5ad for ``dataset_key``."""
    try:
        sys.path.insert(0, str(_project_root()))
        import run_agent  # type: ignore
        ds = run_agent.DATASETS.get(dataset_key) or {}
        for key in ("data_path", "h5ad", "path", "h5ad_path"):
            p = ds.get(key)
            if p and os.path.exists(p):
                return Path(p)
    except Exception:
        return None
    return None


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def bless_dataset(args) -> bool:
    """Run K candidate pipelines for ``args.dataset`` and bless the best.

    Returns ``True`` on success (golden written), ``False`` otherwise.
    """
    from spatial_explorer.config import CONFIG

    rc = CONFIG.reproducibility
    k_target = int(getattr(args, "k", None) or rc.k_bless)
    if k_target < 1:
        print(f"[bless] invalid --k {k_target}; must be >= 1")
        return False

    explicit_parallel = getattr(args, "parallel", None)
    parallelism_debug = compute_adaptive_parallelism(
        k_target=k_target,
        gpu_mem_per_run_gb=rc.gpu_mem_per_run_gb,
        ram_per_run_gb=rc.ram_per_run_gb,
        max_parallel=rc.max_parallel,
    )
    if explicit_parallel and explicit_parallel >= 1:
        parallel = int(explicit_parallel)
        parallelism_debug["explicit_override"] = parallel
    else:
        parallel = parallelism_debug["k_actual"]
    k_actual = k_target

    dataset_key = str(args.dataset)
    project_root = _project_root()
    bless_root = project_root / OUTPUTS_BLESS_DIR / dataset_key
    _safe_mkdir(bless_root)

    print("=" * 70)
    print("  BLESS workflow")
    print(f"  Dataset:    {dataset_key}")
    print(f"  K target:   {k_target}")
    print(f"  K actual:   {k_actual}")
    print(f"  Parallel:   {parallel}")
    print(f"  Bless dir:  {bless_root}")
    print(f"  GPU free:   {parallelism_debug.get('free_gpu_gb')}")
    print(f"  RAM free:   {parallelism_debug.get('free_ram_gb')}")
    print("=" * 70)

    t0 = time.time()
    candidate_dirs = _run_candidates(
        args, bless_root, k_actual=k_actual, parallel=parallel,
    )
    elapsed = time.time() - t0
    print(f"\n[bless] all candidates done in {elapsed:.0f}s")

    scored = _score_candidates(candidate_dirs)
    print("\n[bless] candidate scores:")
    for s in scored:
        bd = s.get("breakdown") or {}
        ari = bd.get("ari_raw", 0.0)
        nmi = bd.get("nmi_raw", 0.0)
        rt = bd.get("real_tool_ratio", 0.0)
        fixes = bd.get("fix_count", 0)
        print(
            f"  candidate_{s['candidate_id']:02d}: score={s['score']:.4f} "
            f"ari={ari:.4f} nmi={nmi:.4f} real_tool={rt:.2f} fixes={fixes}"
        )

    if not scored:
        print("[bless] no candidates produced — bless failed")
        return False
    order = sorted(
        range(len(scored)),
        key=lambda i: (-scored[i]["score"], scored[i]["candidate_id"]),
    )
    winner_idx = order[0]
    winner = scored[winner_idx]
    print(
        f"\n[bless] winner = candidate_{winner['candidate_id']:02d} "
        f"(score {winner['score']:.4f})"
    )

    if winner["score"] <= 0.0:
        print("[bless] winner has score 0 — refusing to bless. "
              "Check candidate run.log files for errors.")
        return False

    golden_dir = project_root / OUTPUTS_GOLDEN_DIR / dataset_key
    existing = golden_dir.exists() and any(golden_dir.iterdir())
    if existing and not getattr(args, "allow_regenerate", False):
        print(f"[bless] golden already exists at {golden_dir}. "
              f"Re-run with --allow-regenerate to overwrite.")
        return False
    if existing:
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = golden_dir / ".backup" / ts
        _safe_mkdir(backup_dir)
        for entry in list(golden_dir.iterdir()):
            if entry.name == ".backup":
                continue
            try:
                shutil.move(str(entry), str(backup_dir / entry.name))
            except OSError as e:
                print(f"  [bless] backup skip {entry.name}: {e}")
        print(f"  [bless] backed up previous golden → {backup_dir}")

    src = Path(winner["candidate_dir"])
    copied = _copy_candidate_to_golden(src, golden_dir)
    print(f"  [bless] copied {len(copied)} artifacts: {copied}")

    data_path = _resolve_dataset_h5ad(dataset_key)
    if data_path is None:
        data_path = src / "adata_cache.h5ad"
    meta = _build_golden_meta(
        args=args,
        dataset_key=dataset_key,
        scored=scored,
        winner_idx=winner_idx,
        candidate_dirs=candidate_dirs,
        parallelism_debug=parallelism_debug,
        data_h5ad_path=data_path,
    )
    meta_path = golden_dir / "golden_meta.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, default=str)
    print(f"  [bless] wrote {meta_path}")

    print("=" * 70)
    print(f"[bless] DONE — golden at {golden_dir}")
    print("=" * 70)
    return True
