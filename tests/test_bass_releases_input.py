"""BASS's runner can drop its input's matrices before R starts (release_input), and the SDD template asks for it on
its per-restart copy: on mosta_e105_cci R holds ~10 GB for the whole MCMC and the copy (3 GB) stayed alive beside it
(2026-09-28). The files R reads must not change, and by default the input stays whole (runner_main uses it after)."""
from __future__ import annotations

import gc
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "baselines" / "runners"))


def _adata():
    import anndata as ad

    rng = np.random.default_rng(0)
    counts = rng.poisson(2.0, size=(40, 30)).astype(np.float32)
    a = ad.AnnData(counts.copy())
    a.obs_names = [f"c{i}" for i in range(40)]
    a.var_names = [f"g{j}" for j in range(30)]
    a.raw = a                                   # raw counts, as the QC step leaves them
    a.X = np.log1p(counts)
    a.layers["counts"] = counts
    a.obsm["spatial"] = rng.random((40, 2))
    return a


def _fake_r(on_start):
    """Stands in for `conda run ... Rscript bass.R`: reports what exists when R would start, then writes labels."""
    def run(cmd, *args, **kwargs):
        on_start(Path(cmd[-6]), Path(cmd[-5]))
        cells = pd.read_csv(Path(cmd[-5]), sep="\t", index_col=0).index.astype(str)
        pd.DataFrame({"cell": cells, "domain": [i % 3 for i in range(len(cells))]}).to_csv(
            Path(cmd[-1]), sep="\t", index=False)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    return run


def test_by_default_the_input_stays_whole(monkeypatch):
    import bass_runner

    a = _adata()
    x_before = a.X.copy()
    monkeypatch.setattr(bass_runner.subprocess, "run", _fake_r(lambda *p: None))
    col, _ = bass_runner.run(a, n_clusters=3, seed=0)
    assert np.array_equal(a.X, x_before) and "counts" in a.layers and a.raw is not None
    assert a.obs[col].notna().all() and set(a.obs[col]) == {"0", "1", "2"}


def test_release_input_leaves_no_matrix_alive_when_r_starts(monkeypatch):
    import anndata as ad
    import bass_runner

    a = _adata()
    gc.collect()
    before = {id(o) for o in gc.get_objects() if isinstance(o, ad.AnnData)}
    seen = {}

    def at_start(counts, coords):
        gc.collect()
        seen.update(x=a.X, layers=list(a.layers.keys()), raw=a.raw,
                    others=sum(1 for o in gc.get_objects()
                               if isinstance(o, ad.AnnData) and id(o) not in before and o is not a and o.X is not None))

    monkeypatch.setattr(bass_runner.subprocess, "run", _fake_r(at_start))
    col, _ = bass_runner.run(a, n_clusters=3, seed=0, release_input=True)
    assert seen == {"x": None, "layers": [], "raw": None, "others": 0}
    assert list(a.obs_names) == [f"c{i}" for i in range(40)] and a.obs[col].notna().all()


def test_the_files_r_reads_are_the_same_either_way(monkeypatch):
    import bass_runner

    files = {}
    for release in (False, True):
        def keep(counts, coords, release=release):
            files[release] = (counts.read_bytes(), coords.read_bytes())
        monkeypatch.setattr(bass_runner.subprocess, "run", _fake_r(keep))
        bass_runner.run(_adata(), n_clusters=3, seed=0, release_input=release)
    assert files[True] == files[False] and len(files[True][0]) > 1000


def test_the_sdd_template_asks_only_bass_to_release(monkeypatch, tmp_path):
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    monkeypatch.setenv("SPATIAL_EXPLORER_GRAPHST_SEEDS", "0")
    calls = {}
    for tool, module, col in (("bass", "bass_runner", "bass_domains"), ("banksy", "banksy_runner", "banksy_domains")):
        def stub_run(adata, n_clusters, seed, _tool=tool, _col=col, **kwargs):
            calls[_tool] = kwargs
            adata.obs[_col] = [str(i % 3) for i in range(adata.n_obs)]
            return _col, "stub"
        stub = types.ModuleType(f"baselines.runners.{module}")
        stub.run = stub_run
        monkeypatch.setitem(sys.modules, f"baselines.runners.{module}", stub)
        a = _adata()
        ns = {"adata": a, "output_h5ad_path": str(tmp_path / f"{tool}.h5ad")}
        exec(compile(AnalystAgent._baseline_runner_direct_template(tool), f"<{tool} template>", "exec"), ns)
        assert col in ns["adata"].obs.columns
    assert calls == {"bass": {"release_input": True}, "banksy": {}}
