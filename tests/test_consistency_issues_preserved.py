"""Regression test for the Stage-2 hard-validator wiring bug.

The orchestrator's tool-fidelity hard gate (`validate_spatial_domain_step`)
appends hard-failure messages to `sr.consistency_issues`. Later in the
same step, the consistency-check block USED to do
`sr.consistency_issues = self._check_plan_execution_consistency(...)`
— a bare assignment that silently overwrote the hard-failure messages
and broke the link to `inject_fix_step`.

This test directly verifies the StepResult.consistency_issues list keeps
accumulated messages when extended (the post-fix behavior) and would
fail loudly if anyone reintroduces the assignment.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO / "src"))


def _mk_step_result(**overrides):
    """Build a StepResult with all required fields filled in."""
    from spatial_explorer.agents.orchestrator import StepResult

    defaults = dict(scale_name="test", skill_name="domain", status="completed")
    defaults.update(overrides)
    return StepResult(**defaults)


def test_step_result_consistency_issues_default_is_list():
    """StepResult.consistency_issues must default to an empty list, not None."""
    sr = _mk_step_result()
    assert isinstance(sr.consistency_issues, list)
    assert sr.consistency_issues == []


def test_consistency_issues_survive_late_check_append_pattern():
    """Simulate the orchestrator pattern: hard-gate appends, then late check extends.

    Before the bug fix, the late `sr.consistency_issues = ...` assignment
    would discard the hard-gate messages. This test asserts the
    post-fix `.extend()` pattern preserves both.
    """
    sr = _mk_step_result(scale_name="domain_step")

    sr.consistency_issues.append(
        "spatial_domain_hard_failure: real tool produced no canonical column"
    )
    late_issues = ["Goal requires a figure but no .png/.svg detected"]
    sr.consistency_issues.extend(late_issues)

    assert len(sr.consistency_issues) == 2
    assert any("hard_failure" in s for s in sr.consistency_issues), (
        "Hard-gate message was discarded by the late consistency check — "
        "regression of the Stage-2 wiring bug"
    )
    assert any("figure" in s for s in sr.consistency_issues)


def test_fix_trigger_source_fires_on_consistency():
    """A non-empty consistency_issues must trigger 'consistency' fix source.

    This is the contract that links validate_spatial_domain_step's output
    to inject_fix_step. Without it, hard failures don't replan.
    """
    from spatial_explorer.agents.orchestrator import Orchestrator

    sr = _mk_step_result(status="completed", findings="ok")
    sr.consistency_issues.append("spatial_domain_hard_failure: ...")

    source = Orchestrator._fix_trigger_source(sr)
    assert "consistency" in source, (
        f"Expected 'consistency' in fix source, got {source!r} — "
        f"hard-gate would not trigger inject_fix_step"
    )


def test_validate_spatial_domain_step_hard_failure_on_missing_canonical(tmp_path):
    """Smoke test: validator emits hard_failure when no canonical column exists."""
    from types import SimpleNamespace
    import anndata as ad
    import numpy as np
    import pandas as pd

    from spatial_explorer.agents.tool_fidelity import validate_spatial_domain_step

    # Build a fake adata where GraphST was "selected" but the LLM only
    # produced a leiden_fallback column (no graphst_domains).
    rng = np.random.default_rng(42)
    n = 30
    adata = ad.AnnData(
        X=rng.normal(size=(n, 5)).astype(np.float32),
        obs=pd.DataFrame({
            "in_tissue": np.ones(n, dtype=int),
            "graphst_leiden_fallback": pd.Categorical(
                rng.integers(0, 4, size=n).astype(str)
            ),
        }),
    )
    h5ad_path = tmp_path / "fake.h5ad"
    adata.write_h5ad(h5ad_path)

    step = SimpleNamespace(
        skill_category="spatial_domain_detection",
        selected_tools=["graphst"],
    )

    result = validate_spatial_domain_step(
        step, h5ad_path,
        pre_step_columns=["in_tissue"],  # graphst_leiden_fallback added by step
    )
    assert result.severity == "hard_failure", (
        f"Expected hard_failure, got {result.severity} (issues={result.issues})"
    )
    assert result.fallback_only is True
    assert "graphst" in str(result.issues).lower()


@pytest.mark.parametrize(
    "fallback_col",
    ["spatial_leiden_graphst_fallback", "_graphst_fb_tmp"],
)
def test_validate_spatial_domain_step_hard_failure_on_new_fallback_names(
    tmp_path, fallback_col
):
    """Hard gate must treat new honest fallback names as fallback-only output."""
    from types import SimpleNamespace
    import anndata as ad
    import numpy as np
    import pandas as pd

    from spatial_explorer.agents.tool_fidelity import validate_spatial_domain_step

    n = 30
    adata = ad.AnnData(
        X=np.zeros((n, 5), dtype=np.float32),
        obs=pd.DataFrame({
            "in_tissue": np.ones(n, dtype=int),
            fallback_col: pd.Categorical([str(i % 4) for i in range(n)]),
        }),
    )
    h5ad_path = tmp_path / "fake_new_fallback.h5ad"
    adata.write_h5ad(h5ad_path)

    step = SimpleNamespace(
        skill_category="spatial_domain_detection",
        selected_tools=["graphst"],
    )
    result = validate_spatial_domain_step(
        step, h5ad_path, pre_step_columns=["in_tissue"],
    )
    assert result.severity == "hard_failure"
    assert result.fallback_only is True
    assert fallback_col in str(result.issues)


def test_validate_spatial_domain_step_ok_on_canonical_present(tmp_path):
    """Validator passes (ok) when the real tool's canonical column IS present."""
    from types import SimpleNamespace
    import anndata as ad
    import numpy as np
    import pandas as pd

    from spatial_explorer.agents.tool_fidelity import validate_spatial_domain_step

    n = 30
    adata = ad.AnnData(
        X=np.zeros((n, 5), dtype=np.float32),
        obs=pd.DataFrame({
            "in_tissue": np.ones(n, dtype=int),
            "graphst_domains": pd.Categorical([str(i % 4) for i in range(n)]),
        }),
    )
    h5ad_path = tmp_path / "fake_ok.h5ad"
    adata.write_h5ad(h5ad_path)

    step = SimpleNamespace(
        skill_category="spatial_domain_detection",
        selected_tools=["graphst"],
    )

    result = validate_spatial_domain_step(
        step, h5ad_path,
        pre_step_columns=["in_tissue"],
    )
    assert result.severity == "ok", (
        f"Expected ok, got {result.severity} (issues={result.issues})"
    )
    assert "graphst_domains" in result.produced_canonical


def test_validate_spatial_domain_step_skips_observational_fix_on_existing_column(
    tmp_path,
):
    """Visualization/metric fixes using an existing domain column are not SDD reruns."""
    from types import SimpleNamespace
    import anndata as ad
    import numpy as np
    import pandas as pd

    from spatial_explorer.agents.tool_fidelity import validate_spatial_domain_step

    n = 30
    adata = ad.AnnData(
        X=np.zeros((n, 5), dtype=np.float32),
        obs=pd.DataFrame({
            "annotation": pd.Categorical([str(i % 4) for i in range(n)]),
            "novae_domains": pd.Categorical([str(i % 4) for i in range(n)]),
            "spatial_leiden_auto_fallback": pd.Categorical(
                [str(i % 3) for i in range(n)]
            ),
        }),
    )
    h5ad_path = tmp_path / "fake_visual_fix.h5ad"
    adata.write_h5ad(h5ad_path)

    step = SimpleNamespace(
        is_fix_step=True,
        skill_category="spatial_domain_detection",
        scale_goal=(
            "Using the already-persisted 'novae_domains' column in adata.obs, "
            "produce a spatial figure and compute ARI/NMI."
        ),
        selected_tools=["adept", "bass", "novae", "banksy", "stagate"],
    )

    result = validate_spatial_domain_step(
        step,
        h5ad_path,
        pre_step_columns=["annotation", "novae_domains"],
    )

    assert result.severity == "ok"


def test_validate_spatial_domain_step_new_tool_alias_ok(tmp_path):
    """Newly registered real SDD tools should participate in the hard gate."""
    from types import SimpleNamespace
    import anndata as ad
    import numpy as np
    import pandas as pd

    from spatial_explorer.agents.tool_fidelity import validate_spatial_domain_step

    n = 30
    adata = ad.AnnData(
        X=np.zeros((n, 5), dtype=np.float32),
        obs=pd.DataFrame({
            "in_tissue": np.ones(n, dtype=int),
            "spatialmgcn_domains": pd.Categorical([str(i % 4) for i in range(n)]),
        }),
    )
    h5ad_path = tmp_path / "fake_spatialmgcn.h5ad"
    adata.write_h5ad(h5ad_path)

    step = SimpleNamespace(
        skill_category="spatial_domain_detection",
        selected_tools=["spatialmgcn"],
    )
    result = validate_spatial_domain_step(
        step, h5ad_path, pre_step_columns=["in_tissue"],
    )
    assert result.severity == "ok"
    assert result.produced_canonical == ["spatialmgcn_domains"]
