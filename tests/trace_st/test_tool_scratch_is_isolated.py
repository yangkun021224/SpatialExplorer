"""Does a tool's mutation of `adata` actually stay off the base object?

`test_multi_direct_tool_sequence_isolates_tool_adata_mutations` asserted this by
looking for the literal line `adata = _direct_base_adata.copy()`. The ladder
wrapper renamed the scratch, the substring stopped matching, and the test failed
while the behaviour was fine -- a test that reports on spelling cannot tell that
apart from a test that reports on isolation.

So run the emitted code and look at what it did. A tool here scribbles over X
and adds a column of its own; if the wrapper is doing its job, the base keeps
its X and gains only the declared domain column.
"""
from __future__ import annotations

import anndata as ad
import numpy as np
import pytest

from spatial_explorer.agents.analyst_agent import AnalystAgent


def _tiny() -> ad.AnnData:
    rng = np.random.default_rng(0)
    a = ad.AnnData(X=rng.random((12, 4), dtype=np.float32))
    a.obs_names = [f"s{i}" for i in range(12)]
    a.obs["keep_me"] = ["untouched"] * 12
    return a


def _run(bodies) -> ad.AnnData:
    code = AnalystAgent._compose_verified_direct_tool_sequence(bodies)
    ns = {"adata": _tiny()}
    exec(compile(code.replace("adata.write_h5ad(output_h5ad_path)\n", ""),
                 "<composed>", "exec"), ns)
    return ns["adata"]


def test_a_tool_scribbling_on_X_does_not_reach_the_base():
    out = _run([
        ("novae", "adata.X[:] = 0.0\n"
                  "adata.obs['novae_domains'] = ['0'] * adata.n_obs\n"),
        ("banksy", "adata.obs['banksy_domains'] = ['1'] * adata.n_obs\n"),
    ])
    assert not np.allclose(np.asarray(out.X), 0.0), (
        "the first tool zeroed X on what turned out to be the base object; "
        "the second tool would have run on corrupted data"
    )
    assert list(out.obs["keep_me"]) == ["untouched"] * 12
    assert "novae_domains" in out.obs.columns
    assert "banksy_domains" in out.obs.columns


def test_a_tool_dropping_observations_does_not_shrink_the_base():
    out = _run([
        ("novae", "adata._inplace_subset_obs(list(range(6)))\n"
                  "adata.obs['novae_domains'] = ['0'] * adata.n_obs\n"),
        ("banksy", "adata.obs['banksy_domains'] = ['1'] * adata.n_obs\n"),
    ])
    assert out.n_obs == 12, "a tool's subsetting leaked onto the base"
    # The short tool can only speak for the spots it kept; the rest must read as
    # missing rather than silently borrowing a neighbour's label.
    assert out.obs["novae_domains"].isna().sum() == 6
    assert out.obs["banksy_domains"].notna().all()


def test_a_tool_that_raises_leaves_the_base_usable_for_the_next_one():
    out = _run([
        ("novae", "adata.X[:] = 0.0\nraise RuntimeError('tool blew up')\n"),
        ("banksy", "adata.obs['banksy_domains'] = ['1'] * adata.n_obs\n"),
    ])
    assert not np.allclose(np.asarray(out.X), 0.0)
    assert "novae_domains" not in out.obs.columns
    assert "banksy_domains" in out.obs.columns


def test_a_tools_module_level_copies_do_not_outlive_its_rung():
    """Template temporaries (GraphST's _ag / adata_gst, the runners' _ad, Novae's model) live at
    module level; left alone they pile up across rungs and tools (57 GB of 62 on mosta_e105_cci)."""
    leftovers = "[n for n in ('_ag', '_gst_base', 'adata_gst', '_ad', 'model') if n in globals()]"
    code = AnalystAgent._compose_verified_direct_tool_sequence([
        ("graphst", f"assert not {leftovers}, {leftovers}\n"
                    "_ag = object(); _gst_base = object(); adata_gst = object()\n"
                    "adata.obs['graphst_domains'] = ['0'] * adata.n_obs\n"),
        ("banksy", f"assert not {leftovers}, {leftovers}\n"
                   "_ad = object(); model = object()\n"
                   "adata.obs['banksy_domains'] = ['1'] * adata.n_obs\n"),
    ])
    ns = {"adata": _tiny()}
    exec(compile(code.replace("adata.write_h5ad(output_h5ad_path)\n", ""), "<composed>", "exec"), ns)
    assert ns["_direct_errors"] == []
    assert {"graphst_domains", "banksy_domains"} <= set(ns["adata"].obs.columns)
