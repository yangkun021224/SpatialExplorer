"""Tests for DataAnalystAgent and supporting modules (Steps 3-8).

Covers:
- quick_validate: pass/fail for each check type
- PlatformContext: from_adata, to_prompt_section, empty
- KnowledgeBase: get_template, get_spec, get_variants, archive_variant
- DataAnalystAgent: skip for valid data, never-raise contract
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from scipy import sparse

import anndata as ad

from spatial_explorer.data_io.quick_validate import quick_validate, ValidationResult
from spatial_explorer.data_io.platform_context import PlatformContext
from spatial_explorer.data_io.knowledge import KnowledgeBase
from spatial_explorer.agents.data_analyst_agent import DataAnalystAgent, _strip_code_fences


# ─── Fixtures ─────────────────────────────────────────────────────────


def _make_valid_adata(n_obs=200, n_vars=280):
    """Create a valid AnnData that passes quick_validate."""
    X = sparse.random(n_obs, n_vars, density=0.2, format="csr", dtype=np.float32)
    adata = ad.AnnData(X=X)
    adata.obsm["spatial"] = np.random.rand(n_obs, 2).astype(np.float64) * 9000
    adata.uns["spatial_metadata"] = {
        "platform": "xenium",
        "resolution_um": 1.0,
        "has_he": True,
        "coord_unit": "um",
    }
    return adata


def _make_bad_adata_nan_coords(n_obs=200, n_vars=280):
    """Create AnnData with NaN coordinates."""
    adata = _make_valid_adata(n_obs, n_vars)
    adata.obsm["spatial"][50:80] = np.nan
    return adata


def _make_bad_adata_no_spatial(n_obs=200, n_vars=280):
    """Create AnnData without obsm['spatial']."""
    X = sparse.random(n_obs, n_vars, density=0.2, format="csr", dtype=np.float32)
    adata = ad.AnnData(X=X)
    return adata


def _make_bad_adata_object_dtype(n_obs=200, n_vars=280):
    """Create AnnData with object-dtype obs column."""
    adata = _make_valid_adata(n_obs, n_vars)
    adata.obs["bad_col"] = [{"nested": i} for i in range(n_obs)]  # object dtype
    return adata


# ─── quick_validate tests ─────────────────────────────────────────────


class TestQuickValidate:
    def test_valid_adata_passes(self):
        adata = _make_valid_adata()
        result = quick_validate(adata, "xenium")
        assert result.passed is True
        assert result.issues == []

    def test_missing_spatial_fails(self):
        adata = _make_bad_adata_no_spatial()
        result = quick_validate(adata, "xenium")
        assert result.passed is False
        assert any("MISSING_SPATIAL" in i for i in result.issues)

    def test_nan_coords_fails(self):
        adata = _make_bad_adata_nan_coords()
        result = quick_validate(adata, "slide_seq")
        assert result.passed is False
        assert any("NAN_COORDS" in i for i in result.issues)
        assert "30" in result.issues[0]  # 30 NaN rows (50:80)

    def test_object_dtype_fails(self):
        adata = _make_bad_adata_object_dtype()
        result = quick_validate(adata, "merfish")
        assert result.passed is False
        assert any("OBJECT_DTYPE" in i for i in result.issues)

    def test_empty_matrix_fails(self):
        X = sparse.csr_matrix((100, 280), dtype=np.float32)  # all zeros
        adata = ad.AnnData(X=X)
        adata.obsm["spatial"] = np.random.rand(100, 2) * 5000
        result = quick_validate(adata, "xenium")
        assert result.passed is False
        assert any("EMPTY_MATRIX" in i for i in result.issues)

    def test_wrong_spatial_shape_fails(self):
        adata = _make_valid_adata()
        adata.obsm["spatial"] = np.random.rand(200, 3)  # 3 columns instead of 2
        result = quick_validate(adata, "xenium")
        assert result.passed is False
        assert any("WRONG_SPATIAL_SHAPE" in i for i in result.issues)

    def test_zero_cells_fails(self):
        X = sparse.csr_matrix((0, 100), dtype=np.float32)
        adata = ad.AnnData(X=X)
        result = quick_validate(adata, "visium")
        assert result.passed is False
        assert any("ZERO_CELLS" in i for i in result.issues)

    def test_low_gene_count_warning(self):
        adata = _make_valid_adata(n_vars=30)
        result = quick_validate(adata, "xenium")
        assert result.passed is True  # warning, not error
        assert any("LOW_GENE_COUNT" in w for w in result.warnings)

    def test_needs_fix_property(self):
        result = ValidationResult(passed=False, issues=["something"])
        assert result.needs_fix is True
        result2 = ValidationResult(passed=True, issues=[])
        assert result2.needs_fix is False


# ─── PlatformContext tests ────────────────────────────────────────────


class TestPlatformContext:
    def test_from_adata_xenium(self):
        adata = _make_valid_adata(n_obs=500, n_vars=280)
        ctx = PlatformContext.from_adata(adata, "xenium")
        assert ctx.platform == "xenium"
        assert ctx.n_obs == 500
        assert ctx.n_vars == 280
        assert ctx.is_targeted_panel is True
        assert ctx.skip_hvg_selection is True
        assert ctx.resolution_category == "single_cell"
        assert ctx.has_he_image is True
        assert ctx.validation_status == "passed"

    def test_from_adata_slide_seq(self):
        adata = _make_valid_adata(n_obs=50000, n_vars=20000)
        adata.uns["spatial_metadata"]["platform"] = "slide_seq"
        adata.uns["spatial_metadata"]["resolution_um"] = 10.0
        adata.uns["spatial_metadata"]["has_he"] = False
        ctx = PlatformContext.from_adata(adata, "slide_seq")
        assert ctx.is_targeted_panel is False
        assert ctx.resolution_category == "bead"
        assert ctx.has_he_image is False

    def test_from_adata_preserves_coord_unit(self):
        adata = _make_valid_adata(n_obs=300, n_vars=120)
        adata.uns["spatial_metadata"]["platform"] = "benchmarkst_her2st"
        adata.uns["spatial_metadata"]["coord_unit"] = "pixel"
        ctx = PlatformContext.from_adata(adata, "benchmarkst_her2st")
        assert ctx.platform == "visium"
        assert ctx.coord_unit == "pixel"

    def test_from_adata_canonicalizes_10x_visium(self):
        adata = _make_valid_adata(n_obs=300, n_vars=3000)
        adata.uns["spatial_metadata"]["platform"] = "10x_visium"
        ctx = PlatformContext.from_adata(adata, "10x_visium")
        assert ctx.platform == "visium"
        assert ctx.resolution_category == "spot"

    def test_from_adata_with_ground_truth(self):
        adata = _make_valid_adata()
        adata.obs["Cell_class"] = np.random.choice(["A", "B", "C"], size=200)
        ctx = PlatformContext.from_adata(adata, "merfish", ground_truth_col="Cell_class")
        assert ctx.has_ground_truth is True
        assert ctx.ground_truth_col == "Cell_class"
        assert ctx.ground_truth_n_classes == 3

    def test_from_adata_ground_truth_ignores_unlabeled(self):
        adata = _make_valid_adata()
        adata.obs["ground_truth_region"] = np.random.choice(
            ["R1", "R2", "R3", "Unlabeled"], size=200
        )
        ctx = PlatformContext.from_adata(
            adata, "xenium", ground_truth_col="ground_truth_region"
        )
        assert ctx.has_ground_truth is True
        assert ctx.ground_truth_n_classes == 3

    def test_to_prompt_section_contains_key_info(self):
        adata = _make_valid_adata(n_vars=280)
        ctx = PlatformContext.from_adata(adata, "xenium")
        section = ctx.to_prompt_section()
        assert "PLATFORM CONTEXT" in section
        assert "xenium" in section
        assert "targeted" in section.lower()
        assert "280" in section
        assert "DO NOT" in section  # platform notes

    def test_to_prompt_section_with_fixes(self):
        ctx = PlatformContext(
            platform="slide_seq", n_obs=53000, n_vars=23000,
            resolution_um=10.0, validation_status="fixed",
            fixes_applied=["re-parsed coordinates", "removed NaN rows"],
        )
        section = ctx.to_prompt_section()
        assert "fixed" in section
        assert "re-parsed" in section

    def test_empty_context(self):
        ctx = PlatformContext.empty("unknown")
        assert ctx.validation_status == "failed"
        assert ctx.n_obs == 0
        assert "failed" in ctx.platform_notes[0].lower()

    def test_platform_notes_merfish(self):
        adata = _make_valid_adata(n_vars=162)
        adata.uns["spatial_metadata"]["platform"] = "merfish"
        ctx = PlatformContext.from_adata(adata, "merfish")
        notes_text = " ".join(ctx.platform_notes)
        assert "NORMALIZED" in notes_text or "normalized" in notes_text.lower()
        assert "HVG" in notes_text or "targeted" in notes_text.lower()


# ─── KnowledgeBase tests ──────────────────────────────────────────────


class TestKnowledgeBase:
    def test_get_template_exists(self):
        kb = KnowledgeBase()
        tmpl = kb.get_template("xenium")
        assert tmpl is not None
        assert "def detect" in tmpl
        assert "def load" in tmpl
        assert "def validate" in tmpl

    def test_get_template_unknown_returns_none(self):
        kb = KnowledgeBase()
        assert kb.get_template("nonexistent") is None

    def test_get_spec_exists(self):
        kb = KnowledgeBase()
        spec = kb.get_spec("slide_seq")
        assert spec is not None
        assert "hippocampus" in spec.lower()

    def test_get_variants_initially_empty(self):
        kb = KnowledgeBase()
        assert kb.get_variants("xenium") == []

    def test_platforms_list(self):
        kb = KnowledgeBase()
        platforms = kb.platforms
        assert len(platforms) == 8
        assert "xenium" in platforms
        assert "slide_seq" in platforms
        assert "starmap" in platforms

    def test_archive_variant(self, tmp_path):
        # Copy knowledge dir to temp
        kb_src = Path("src/spatial_explorer/data_io/knowledge")
        kb_dir = tmp_path / "knowledge"
        shutil.copytree(kb_src, kb_dir)

        kb = KnowledgeBase(kb_dir)
        result = kb.archive_variant(
            platform="slide_seq",
            code="# fix code\ndf = pd.read_csv(f, skiprows=1)",
            description="mixed delimiter fix",
            error_context="NaN in coordinates",
        )
        assert result is not None
        assert "variants/" in result

        # Verify retrieval
        variants = kb.get_variants("slide_seq")
        assert len(variants) == 1
        assert "fix code" in variants[0]

    def test_build_agent_context(self):
        kb = KnowledgeBase()
        ctx = kb.build_agent_context("merfish")
        assert ctx["platform"] == "merfish"
        assert ctx["spec"] is not None
        assert ctx["template"] is not None
        assert isinstance(ctx["variants"], list)


# ─── DataAnalystAgent tests ───────────────────────────────────────────


class TestDataAnalystAgent:
    def test_valid_adata_returns_immediately(self):
        """Agent should not invoke LLM when adata passes validation."""
        adata = _make_valid_adata()
        agent = DataAnalystAgent(
            h5ad_path="/tmp/test.h5ad",
            output_dir="/tmp/out",
            platform="xenium",
        )
        result_adata, ctx = agent.run(adata)
        assert ctx.validation_status == "passed"
        assert result_adata is adata  # same object, no modification
        assert agent._agent_invoked is False

    # These two exercise the never-raise contract. Without a patch they reach
    # llm_call, which makes a real network request and waits on it (the test
    # timed out at 200 s); an unavailable LLM is exactly the failure the agent
    # must survive, so the patch makes llm_call raise instead.
    @patch("spatial_explorer.agents.llm_utils.llm_call", side_effect=RuntimeError("LLM unavailable in tests"))
    def test_never_raise_with_broken_inputs(self, _llm):
        """Agent must not crash even with completely broken inputs."""
        adata = _make_bad_adata_nan_coords()
        agent = DataAnalystAgent(
            h5ad_path="/nonexistent/path.h5ad",
            output_dir="/nonexistent/dir",
            platform="slide_seq",
            data_path="/nonexistent/data",
            max_fix_attempts=1,
        )
        # Should not raise
        result_adata, ctx = agent.run(adata)
        assert result_adata is not None
        assert ctx is not None
        assert ctx.validation_status in ("failed", "passed")

    @patch("spatial_explorer.agents.llm_utils.llm_call", side_effect=RuntimeError("LLM unavailable in tests"))
    def test_never_raise_with_none_adata(self, _llm):
        """Agent must handle edge cases gracefully."""
        agent = DataAnalystAgent(
            h5ad_path="/tmp/test.h5ad",
            output_dir="/tmp/out",
            platform="xenium",
        )
        # Pass something that will fail quick_validate
        adata = ad.AnnData(X=sparse.csr_matrix((0, 0), dtype=np.float32))
        result_adata, ctx = agent.run(adata)
        assert ctx.validation_status in ("failed", "passed")

    def test_strip_code_fences(self):
        assert _strip_code_fences("") == ""
        assert _strip_code_fences("print(1)") == "print(1)"
        assert _strip_code_fences("```python\nprint(1)\n```") == "print(1)"
        assert _strip_code_fences("```\nprint(1)\n```") == "print(1)"
        assert _strip_code_fences("  ```python\n  x=1\n  ```  ") == "x=1"


# ─── Integration: PlatformContext → Planner prompt ────────────────────


class TestPlatformContextPromptInjection:
    def test_format_platform_context_none(self):
        """_format_platform_context(None) should return empty string."""
        from spatial_explorer.agents.planner_agent import PlannerAgent
        result = PlannerAgent._format_platform_context(None)
        assert result == ""

    def test_format_platform_context_valid(self):
        """_format_platform_context with real context should return markdown."""
        from spatial_explorer.agents.planner_agent import PlannerAgent
        ctx = PlatformContext(
            platform="xenium", n_obs=200000, n_vars=280,
            resolution_um=1.0, is_targeted_panel=True,
            skip_hvg_selection=True, resolution_category="single_cell",
            platform_notes=["DO NOT do HVG selection"],
        )
        result = PlannerAgent._format_platform_context(ctx)
        assert "PLATFORM CONTEXT" in result
        assert "DO NOT" in result
        assert result.endswith("\n\n")


class TestNoCoordinateSource:
    """SpatialBenchmarking's simulated spots have no coordinates at all. The only
    'fix' an LLM can write for that is to invent them -- fabricated data."""

    def _non_spatial(self):
        return ad.AnnData(
            X=sparse.csr_matrix(np.ones((30, 5), dtype=np.float32)),
            obs=pd.DataFrame({"cell_counts": np.arange(30)}, index=[f"s{i}" for i in range(30)]),
        )

    @patch("spatial_explorer.agents.llm_utils.llm_call",
           side_effect=AssertionError("must not ask an LLM to invent coordinates"))
    def test_missing_coordinates_without_a_source_are_reported_not_fixed(self, _llm, tmp_path):
        agent = DataAnalystAgent(
            h5ad_path=str(tmp_path / "a.h5ad"), output_dir=str(tmp_path),
            platform="simulated_spot", data_path=None, max_fix_attempts=1,
        )
        result_adata, ctx = agent.run(self._non_spatial())
        assert "spatial" not in result_adata.obsm
        assert ctx.validation_status == "failed"

    def test_obs_coordinate_columns_count_as_a_source(self, tmp_path):
        adata = self._non_spatial()
        adata.obs["x"] = np.arange(30, dtype=float)
        adata.obs["y"] = np.arange(30, dtype=float)
        agent = DataAnalystAgent(h5ad_path=str(tmp_path / "a.h5ad"), output_dir=str(tmp_path),
                                 platform="simulated_spot")
        assert agent._has_coordinate_source(adata) is True
        assert agent._has_coordinate_source(self._non_spatial()) is False
