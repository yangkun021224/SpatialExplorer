"""The pool derivation needs a PlatformContext, and Visium runs had none.

run_agent built one only for non-Visium platforms, because the DataAnalystAgent
that produces it is a VALIDATOR that Visium does not need. The data description
is needed regardless: without it _derived_tool_pool read platform='' and declined,
so 14 of the 19 benchmark datasets ran on the hardcoded ["graphst", "stagate"]
and the derivation never executed on Visium at all.

These tests use the real PlatformContext, built the way the run builds it. The
earlier pool tests -- and the pre-flight script -- fabricated a stand-in object
with the right attributes, which is precisely why they showed green.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402
from spatial_explorer.data_io.platform_context import PlatformContext  # noqa: E402


def _adata(n_obs: int = 3611, n_vars: int = 33538):
    import anndata as ad
    import pandas as pd

    rng = np.random.default_rng(0)
    a = ad.AnnData(rng.poisson(0.2, size=(n_obs, n_vars)).astype("float32"))
    a.obs_names = [f"s{i}" for i in range(n_obs)]
    a.var_names = [f"g{i}" for i in range(n_vars)]
    a.obsm["spatial"] = rng.uniform(0, 500, size=(n_obs, 2))
    a.obs["original_domain"] = pd.Categorical(
        rng.choice([f"L{i}" for i in range(1, 7)] + ["WM"], size=n_obs))
    return a


class _Step:
    scale_name = "spatial domain identification"
    scale_goal = "Identify spatial domains using graphst, banksy, stagate and spagcn."
    selected_tools = ["graphst", "banksy", "stagate", "spagcn"]
    description = action = scale_goal
    name = scale_name
    function = "spatial_domain_identification"


@pytest.fixture(scope="module")
def visium_context():
    # 3611 is dlpfc151673's real spot count. At 600 the derivation runs and
    # correctly returns ['cellcharter', 'banksy', 'bass'] (before the 09-25 pool
    # decision: ['banksy', 'novae']) -- graphst and stagate declare spot
    # ranges that 600 falls below -- so a small fixture would have tested the
    # wrong thing while looking like the right one.
    return PlatformContext.from_adata(_adata(n_obs=3611, n_vars=2000),
                                      platform="visium",
                                      ground_truth_col="original_domain")


def test_the_real_context_carries_what_applicability_reads(visium_context):
    assert visium_context.platform == "visium"
    assert visium_context.n_obs > 0
    assert visium_context.n_vars > 0


def test_the_derivation_fires_with_the_real_context(visium_context):
    pool = AnalystAgent._direct_tools_for_step(_Step(), platform_context=visium_context)
    # The tell is not the size but the membership: the hardcoded Visium fallback
    # is exactly ['graphst', 'stagate'], so a pool containing anything else is
    # proof the declarations were read.
    assert pool != ["graphst", "stagate"], (
        "visium got the hardcoded pair; the derivation did not run")
    assert {"banksy", "cellcharter"} & set(pool), pool


def test_a_missing_context_declines_out_loud(capsys):
    """The three gates all hid behind a wordless `return []`."""
    AnalystAgent._direct_tools_for_step(_Step(), platform_context=None)
    out = capsys.readouterr().out
    assert "tool pool NOT derived" in out, out
    assert "none was built for this run" in out, out


def test_run_agent_builds_a_context_on_every_platform():
    """The bug was a branch, not a value: `if platform != visium:` built one and
    the else left it None. Asserted on the syntax tree because reaching this
    through the CLI means loading a 2 GB h5ad."""
    tree = ast.parse((ROOT / "run_agent.py").read_text(encoding="utf-8"))

    def assigns_context(body) -> bool:
        def _names(target):
            # `adata, platform_context = agent.run(...)` is a Tuple target, which
            # an isinstance(t, ast.Name) check walks straight past.
            if isinstance(target, ast.Name):
                return [target.id]
            if isinstance(target, (ast.Tuple, ast.List)):
                return [n for t in target.elts for n in _names(t)]
            return []

        for node in ast.walk(ast.Module(body=body, type_ignores=[])):
            if isinstance(node, ast.Assign) and any(
                    "platform_context" in _names(t) for t in node.targets):
                if not (isinstance(node.value, ast.Constant) and node.value.value is None):
                    return True
        return False

    branches = [n for n in ast.walk(tree)
                if isinstance(n, ast.If) and "_ds_platform" in ast.dump(n.test)
                and "visium" in ast.dump(n.test) and n.orelse]
    assert branches, "could not find the platform branch in run_agent.py"
    for br in branches:
        assert assigns_context(br.body), "the non-Visium branch builds no context"
        assert assigns_context(br.orelse), (
            "the Visium branch leaves platform_context None -- the pool derivation "
            "reads platform='' and declines, which is how it never ran on 14 of 19 "
            "benchmark datasets")
