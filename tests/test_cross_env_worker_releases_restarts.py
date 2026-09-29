"""The isolated-env worker (CellCharter's) runs one restart per seed. A runner can keep its copy reachable after
it returns -- scvi-tools registers every AnnData it is set up on in a class-level store -- so the worker has to
empty each copy itself, or every restart's matrices stay alive until the process exits (MOSTA, 2026-09-28).
Each restart also reads its own copy rather than copying one held for the whole run, so while a restart runs,
its copy is the only data in the process.

The worker is built by the same function the SDD template uses and run in a real subprocess, with a stub runner
that keeps every AnnData it is given, the way scvi-tools does."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

_KEEPING_RUNNER = '''
import gc, json, os
import anndata as ad
_KEPT = []          # like SCVI._setup_adata_manager_store: every AnnData the runner was set up on


def _held(a):
    n = 0 if a.X is None else int(a.X.nbytes)
    n += sum(int(v.nbytes) for v in a.layers.values()) + sum(int(v.nbytes) for v in a.obsm.values())
    return n + (0 if a.raw is None else int(a.raw.X.nbytes))


def run(adata, n_clusters, seed):
    gc.collect()
    others = [o for o in gc.get_objects() if isinstance(o, ad.AnnData) and o is not adata]
    with open(os.environ["KEEPING_RUNNER_LOG"], "a") as fh:
        fh.write(json.dumps({"seed": seed, "bytes_in_other_anndata": sum(_held(o) for o in others)}) + "\\n")
    _KEPT.append(adata)
    if seed == 2:
        raise ValueError("this restart fails")
    adata.obs["stub_domains"] = [str((i + seed) % n_clusters) for i in range(adata.n_obs)]
    return "stub_domains", "stub"
'''


def _run_worker(tmp_path, seeds):
    import anndata as ad
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    (tmp_path / "keeping_runner.py").write_text(_KEEPING_RUNNER)
    a = ad.AnnData(np.ones((30, 20), dtype=np.float32))
    a.obs_names = [f"s{i}" for i in range(30)]
    a.layers["counts"] = a.X.copy()
    a.obsm["spatial"] = np.random.default_rng(0).random((30, 2))
    a.raw = a.copy()
    a.write_h5ad(tmp_path / "input.h5ad")
    src = (AnalystAgent._cross_env_worker_source("keeping_runner")
           .replace("__REPO__", repr(str(ROOT)))
           .replace("__INPUT__", repr(str(tmp_path / "input.h5ad")))
           .replace("__OUTPUT__", repr(str(tmp_path / "labels.csv")))
           .replace("__SEEDS__", repr(list(seeds)))
           .replace("__K__", "3"))
    (tmp_path / "run_worker.py").write_text(src)
    log = tmp_path / "held.jsonl"
    pythonpath = os.pathsep.join(p for p in (str(tmp_path), os.environ.get("PYTHONPATH", "")) if p)
    env = {**os.environ, "PYTHONPATH": pythonpath, "KEEPING_RUNNER_LOG": str(log)}
    done = subprocess.run([sys.executable, str(tmp_path / "run_worker.py")], cwd=str(tmp_path), env=env,
                          capture_output=True, text=True, timeout=300)
    held = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    return done, held


def test_each_restart_runs_with_no_other_copy_alive(tmp_path):
    done, held = _run_worker(tmp_path, [0, 1, 2, 3])
    assert done.returncode == 0, done.stderr[-2000:]
    assert [h["seed"] for h in held] == [0, 1, 2, 3]
    # no held input, and nothing left of the copies the runner kept -- including restart 2's, which failed
    assert all(h["bytes_in_other_anndata"] == 0 for h in held), held


def test_every_restart_that_ran_still_reaches_the_csv(tmp_path):
    done, _ = _run_worker(tmp_path, [0, 1, 2, 3])
    assert done.returncode == 0, done.stderr[-2000:]
    assert "XENV_RESTART_FAIL: seed=2 ValueError" in done.stdout
    labels = pd.read_csv(tmp_path / "labels.csv", index_col=0, dtype=str)
    assert list(labels.columns) == ["restart_0", "restart_1", "restart_3"]
    assert list(labels.index) == [f"s{i}" for i in range(30)]
    for seed in (0, 1, 3):
        assert labels[f"restart_{seed}"].tolist() == [str((i + seed) % 3) for i in range(30)]


_RECORDING_RUNNER = '''
import json, os
def run(adata, n_clusters, seed):
    import torch
    with open(os.environ["RECORDING_RUNNER_LOG"], "a") as fh:
        fh.write(json.dumps({"seed": seed, "deterministic": torch.are_deterministic_algorithms_enabled(),
                             "cublas": os.environ.get("CUBLAS_WORKSPACE_CONFIG")}) + "\\n")
    adata.obs["stub_domains"] = [str(i % n_clusters) for i in range(adata.n_obs)]
    return "stub_domains", "stub"
'''


def test_restarts_run_under_the_kernels_determinism_settings(tmp_path):
    """The isolated env gets what the kernel's reproducibility preamble gives every other tool: CellCharter's
    restarts differed between runs with the same seed until it did (HER2ST k=4, 2026-09-28)."""
    import anndata as ad
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    (tmp_path / "recording_runner.py").write_text(_RECORDING_RUNNER)
    a = ad.AnnData(np.ones((10, 4), dtype=np.float32))
    a.write_h5ad(tmp_path / "input.h5ad")
    src = (AnalystAgent._cross_env_worker_source("recording_runner")
           .replace("__REPO__", repr(str(ROOT))).replace("__INPUT__", repr(str(tmp_path / "input.h5ad")))
           .replace("__OUTPUT__", repr(str(tmp_path / "labels.csv"))).replace("__SEEDS__", "[0, 1]")
           .replace("__K__", "3"))
    (tmp_path / "run_worker.py").write_text(src)
    log = tmp_path / "seen.jsonl"
    env = {k: v for k, v in os.environ.items() if k != "CUBLAS_WORKSPACE_CONFIG"}
    env.update(PYTHONPATH=os.pathsep.join(p for p in (str(tmp_path), os.environ.get("PYTHONPATH", "")) if p),
               RECORDING_RUNNER_LOG=str(log))
    done = subprocess.run([sys.executable, str(tmp_path / "run_worker.py")], cwd=str(tmp_path), env=env,
                          capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    seen = [json.loads(line) for line in log.read_text().splitlines()]
    assert seen == [{"seed": s, "deterministic": True, "cublas": ":4096:8"} for s in (0, 1)]


def test_the_sdd_template_embeds_this_worker():
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    template = AnalystAgent._cross_env_runner_direct_template("cellcharter")
    assert repr(AnalystAgent._cross_env_worker_source("cellcharter_runner")) in template
