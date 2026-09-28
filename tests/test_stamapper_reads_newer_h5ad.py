"""STAMapper runs in its own venv (anndata 0.11.4). The analysis env's anndata 0.12 writes a None in .uns as
encoding 'null', which 0.11 has no reader for, and on seqfish_plus_deconv (2026-09-28) that failed all five
STAMapper members. The runner's reader must still return X, obs and var, and read every other file as before.

The reader runs in the real STAMapper venv; these tests skip where that venv is not installed."""
from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest


def _venv_python() -> Path:
    from spatial_explorer.core5.cell_type_adapters import _stamapper_python   # the interpreter the adapter runs

    return _stamapper_python()


needs_venv = pytest.mark.skipif(not _venv_python().is_file(), reason="STAMapper venv not installed")

_PROBE = '''
import json, sys
import numpy as np
import scanpy as sc
try:
    sc.read_h5ad(sys.argv[1])
    plain = "ok"
except Exception as e:
    plain = type(e).__name__
a = read_spatial_h5ad(sys.argv[1])
X = a.X.toarray() if hasattr(a.X, "toarray") else np.asarray(a.X)
print(json.dumps({"plain_read": plain, "shape": list(a.shape), "x_sum": float(X.sum()),
                  "obs_names": list(a.obs_names), "var_names": list(a.var_names),
                  "obs_cols": sorted(a.obs.columns), "uns": sorted(a.uns.keys())}))
'''


def _read_in_venv(tmp_path, adata):
    from spatial_explorer.core5.cell_type_adapters import _STAMAPPER_READ_SPATIAL

    h5ad = tmp_path / "spatial.h5ad"
    adata.write_h5ad(h5ad)
    script = tmp_path / "probe.py"
    script.write_text("import sys\nimport scanpy as sc\n" + _STAMAPPER_READ_SPATIAL + _PROBE)
    done = subprocess.run([str(_venv_python()), str(script), str(h5ad)], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.strip().splitlines()[-1]), done.stderr


def _adata(uns):
    import anndata as ad

    a = ad.AnnData(np.arange(12, dtype=np.float32).reshape(4, 3))
    a.obs_names = [f"c{i}" for i in range(4)]
    a.var_names = ["g0", "g1", "g2"]
    a.obs["domain"] = ["a", "b", "a", "b"]
    a.uns.update(uns)
    return a


@needs_venv
def test_a_none_in_uns_no_longer_fails_the_read(tmp_path):
    # what scanpy's pca leaves in .uns, and what anndata 0.12 writes as 'null'
    got, err = _read_in_venv(tmp_path, _adata({"pca": {"params": {"mask_var": None}}}))
    if got["plain_read"] == "ok":
        pytest.skip("this venv's anndata reads 'null' now; the fallback is not exercised")
    assert got["shape"] == [4, 3] and got["x_sum"] == 66.0
    assert got["obs_names"] == ["c0", "c1", "c2", "c3"] and got["var_names"] == ["g0", "g1", "g2"]
    assert got["obs_cols"] == ["domain"] and got["uns"] == []
    assert "without .uns" in err


@needs_venv
def test_a_readable_file_is_read_as_before(tmp_path):
    got, err = _read_in_venv(tmp_path, _adata({"note": "kept"}))
    assert got["plain_read"] == "ok"
    assert got["shape"] == [4, 3] and got["x_sum"] == 66.0 and got["uns"] == ["note"]
    assert "without .uns" not in err


def test_the_runner_reads_the_spatial_file_through_it():
    from spatial_explorer.core5.cell_type_adapters import _build_stamapper_runner

    tree = ast.parse(_build_stamapper_runner())
    assert any(isinstance(n, ast.FunctionDef) and n.name == "read_spatial_h5ad" for n in tree.body)
    reads = [n.value for n in tree.body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "spatial" for t in n.targets)]
    assert reads and isinstance(reads[0], ast.Call) and getattr(reads[0].func, "id", None) == "read_spatial_h5ad"
