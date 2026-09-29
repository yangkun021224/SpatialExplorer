"""The ladder runs the self-copying SDD templates on the base instead of a per-rung copy (mosta_e105_cci: 3 GB a
rung, the margin BASS needed under the 30 GB guard, 2026-09-28). The step must end exactly as the copying version
did: the same partitions, the same columns with the same values in the same order, the same consensus, the same
errors -- also when the centre rung fails and when the base already carried the tool's column (a retry step).

Two stub tools follow the template contract (restart partitions, their own output column, nothing else written to
adata) and are composed by the real composer in both modes."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

STUB = '''
import pandas as pd
n_clusters = 7
if int(n_clusters) == FAIL_AT:
    raise RuntimeError("stub failure")
_restart_partitions = []
for _s in (0, 1):
    _labs = [str((i * (_s + 1) + SHIFT) % int(n_clusters)) for i in range(adata.n_obs)]
    _restart_partitions.append(pd.Series(_labs, index=list(adata.obs_names)))
adata.obs[COL] = pd.Series(_restart_partitions[0].values, index=adata.obs_names).astype("category")
adata.write_h5ad(output_h5ad_path)
'''


def _base(prior: bool):
    import anndata as ad

    rng = np.random.default_rng(0)
    a = ad.AnnData(rng.random((60, 8)).astype(np.float32))
    a.obs_names = [f"s{i}" for i in range(60)]
    a.obs["region"] = ["a"] * 30 + ["b"] * 30
    if prior:   # left by an earlier SDD step, as in a retry
        a.obs.insert(0, "banksy_domains", pd.Categorical(["old"] * 60))
    a.obsm["spatial"] = np.array([(i % 10, i // 10) for i in range(60)], dtype=float)
    return a


def _run(monkeypatch, tmp_path, *, in_place: bool, fail_at: int | None, prior: bool):
    import anndata as ad
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    if not in_place:
        monkeypatch.setattr(AnalystAgent, "_SELF_COPYING_DIRECT_TOOLS", frozenset())
    parts = [(tool, STUB.replace("FAIL_AT", repr(fail_at if tool == "banksy" else None))
              .replace("SHIFT", str(shift)).replace("COL", repr(col)))
             for tool, col, shift in (("banksy", "banksy_domains", 1), ("bass", "bass_domains", 2))]
    code = AnalystAgent._compose_verified_direct_tool_sequence(parts, ladder=[3, 4, 5], refine=False)
    code = re.sub(r"^(\s*(?:n_clusters|n_domains)\s*=\s*)\d+", r"\g<1>4", code, flags=re.MULTILINE)
    copies = {"n": 0}
    real_copy = ad.AnnData.copy

    def counting_copy(self, *a, **k):
        copies["n"] += 1
        return real_copy(self, *a, **k)

    monkeypatch.setattr(ad.AnnData, "copy", counting_copy)
    ns = {"adata": _base(prior), "output_h5ad_path": str(tmp_path / f"out_{in_place}.h5ad")}
    exec(compile(code, "<composed>", "exec"), ns)
    monkeypatch.setattr(ad.AnnData, "copy", real_copy)
    return ns, copies["n"]


@pytest.mark.parametrize("fail_at, prior", [(None, False), (4, False), (None, True), (4, True)])
def test_in_place_rungs_end_the_step_as_the_copying_rungs_did(monkeypatch, tmp_path, fail_at, prior):
    a, a_copies = _run(monkeypatch, tmp_path, in_place=True, fail_at=fail_at, prior=prior)
    b, b_copies = _run(monkeypatch, tmp_path, in_place=False, fail_at=fail_at, prior=prior)
    pd.testing.assert_frame_equal(a["_direct_base_adata"].obs, b["_direct_base_adata"].obs)
    assert len(a["_ladder_partitions"]) == len(b["_ladder_partitions"]) > 0
    for pa, pb in zip(a["_ladder_partitions"], b["_ladder_partitions"]):
        pd.testing.assert_series_equal(pa, pb)
    assert a["_direct_success_cols"] == b["_direct_success_cols"]
    assert a["_direct_errors"] == b["_direct_errors"]
    assert (a_copies, b_copies) == (0, 6)          # 3 rungs x 2 tools no longer copied
    obs = a["_direct_base_adata"].obs
    if fail_at is None:
        assert obs["banksy_domains"].astype(str).tolist() == [str((i + 1) % 4) for i in range(60)]   # the centre rung
        assert "consensus_domains" in obs.columns          # so the comparison above covered the consensus too
    elif prior:
        assert list(obs.columns).index("banksy_domains") == 0 and set(obs["banksy_domains"]) == {"old"}
    else:
        assert "banksy_domains" not in obs.columns
