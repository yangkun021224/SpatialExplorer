"""Phase 2 test: verify multi-scale planning + hypothesis context injection.

Test 1: MultiScaleSpatialPlanner generates 4 valid scales (local only)
Test 2: HypothesisGenerator accepts spatial context (LLM API call)
Test 3: AnalysisAgentV2 initializes with tissue-aware params (local only)

Usage:
    cd F:/Resource/SpatialExplorer_Standalone
    PYTHONUTF8=1 PYTHONPATH="src;vendored" python tests/test_agent_multiscale.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "vendored"))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]


def test_multiscale_planning():
    """Test that MultiScaleSpatialPlanner generates 4 valid scales."""
    from spatial_explorer.tissue_aware.spatial_planner import (
        MultiScaleSpatialPlanner, SpatialScale,
    )

    # Load cached morphology result from Phase 1
    morph_path = PROJECT_ROOT / "experiments/phase1_test/morphology_dlpfc.json"
    if not morph_path.exists():
        print(f"[SKIP] Cached morphology result not found: {morph_path}")
        return False

    with open(morph_path, encoding="utf-8") as f:
        morphology_result = json.load(f)

    planner = MultiScaleSpatialPlanner()
    scales = planner.generate_plan(
        morphology_result,
        adata_summary="3639 spots x 33538 genes",
        paper_context="DLPFC spatial transcriptomics study",
    )

    # Validate 4 scales
    assert len(scales) == 4, f"Expected 4 scales, got {len(scales)}"

    for i, scale in enumerate(scales):
        assert isinstance(scale, SpatialScale), f"Scale {i} is not SpatialScale"
        assert scale.name, f"Scale {i} has no name"
        assert scale.goal, f"Scale {i} has no goal"
        assert len(scale.methods) > 0, f"Scale {i} has no methods"
        assert scale.prompt_context, f"Scale {i} has no prompt_context"
        print(f"  Scale {i+1}: {scale.name}")
        print(f"    Goal: {scale.goal[:80]}...")
        print(f"    Methods: {scale.methods}")
        print(f"    Context length: {len(scale.prompt_context)} chars")

    # Test update_scale_context
    planner.update_scale_context(scales[1], "Scale 1 found 6 spatial domains.")
    assert "Previous analysis findings" in scales[1].prompt_context
    print("  update_scale_context: OK")

    print("[PASS] test_multiscale_planning")
    return True


def test_hypothesis_with_spatial_context():
    """Test that HypothesisGenerator accepts and uses spatial context."""
    from cellvoyager.hypothesis import HypothesisGenerator
    from cellvoyager.logger import Logger

    # Minimal logger
    logger = Logger("test_phase2", log_dir=str(PROJECT_ROOT / "logs" / "test_phase2"))

    prompt_dir = str(PROJECT_ROOT / "src" / "spatial_explorer" / "prompts")
    coding_guidelines_template = open(
        os.path.join(prompt_dir, "coding_guidelines.txt")
    ).read()
    coding_system_prompt = open(
        os.path.join(prompt_dir, "coding_system_prompt.txt")
    ).read().format(max_iterations=6)
    coding_guidelines = coding_guidelines_template.format(
        name="test_phase2",
        adata_path="data/datasets/dlpfc_151673/151673_filtered_feature_bc_matrix.h5",
        available_packages="scanpy, anndata, matplotlib, numpy, seaborn, pandas, scipy, squidpy",
        analyses_overview="",
    )

    model_name = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    gen = HypothesisGenerator(
        model_name=model_name,
        prompt_dir=prompt_dir,
        coding_guidelines=coding_guidelines,
        coding_system_prompt=coding_system_prompt,
        adata_summary="3639 spots x 33538 genes, spatial Visium data",
        paper_summary="DLPFC spatial transcriptomics with 6 cortical layers + white matter",
        logger=logger,
        use_self_critique=False,  # Skip critique to save API calls
        use_documentation=False,
        max_iterations=3,
    )

    # Set morphology context
    region_summary = (
        "Tissue type: Human DLPFC\n"
        "- Layer 1 (Molecular): sparse neurons (~5% area)\n"
        "- Layer 2/3 (External Pyramidal): dense pyramidal cells (~25% area)\n"
        "- Layer 4 (Internal Granular): granular cells (~15% area)\n"
        "- Layer 5 (Internal Pyramidal): large pyramidal cells (~15% area)\n"
        "- Layer 6 (Multiform): polymorphic cells (~15% area)\n"
        "- White Matter: myelinated axons (~25% area)"
    )
    hypothesis_seeds = [
        "MBP and PLP1 should show high spatial autocorrelation in white matter",
        "Layer-specific markers (CUX2 for L2/3, RORB for L4) should define spatial domains",
    ]
    gen.set_morphology_context(region_summary, hypothesis_seeds)

    # Verify context was stored
    assert gen._morphology_context == region_summary
    assert len(gen._hypothesis_seeds) == 2

    # Test _build_extra_context
    spatial_ctx = "## Scale 1: Spatial Domain Discovery\nRun leiden clustering..."
    extra = gen._build_extra_context(spatial_context=spatial_ctx)
    assert "H&E Morphology Analysis" in extra
    assert "Hypothesis Seeds" in extra
    assert "Scale 1" in extra
    print("  _build_extra_context: OK")

    # Test that None spatial_context produces empty extra
    gen2 = HypothesisGenerator(
        model_name=model_name, prompt_dir=prompt_dir,
        coding_guidelines=coding_guidelines,
        coding_system_prompt=coding_system_prompt,
        adata_summary="", paper_summary="", logger=logger,
        use_self_critique=False, use_documentation=False,
    )
    assert gen2._build_extra_context() == ""
    print("  None context backward compat: OK")

    # Generate idea with spatial context (1 LLM API call)
    print("  Calling LLM for hypothesis generation with spatial context...")
    analysis = gen.generate_idea(
        past_analyses="",
        analysis_idx=0,
        spatial_context=spatial_ctx,
    )

    assert "hypothesis" in analysis, "Missing hypothesis"
    assert "analysis_plan" in analysis, "Missing analysis_plan"
    assert "first_step_code" in analysis, "Missing first_step_code"
    print(f"  Hypothesis: {analysis['hypothesis'][:100]}...")
    print(f"  Plan steps: {len(analysis['analysis_plan'])}")
    print(f"  Code length: {len(analysis['first_step_code'])} chars")

    print("[PASS] test_hypothesis_with_spatial_context")
    return True


def test_agent_init_with_tissue_awareness():
    """Test AnalysisAgentV2 initializes correctly with tissue params."""
    from cellvoyager.agent import AnalysisAgentV2

    # Test 1: use_tissue_awareness=False should not load tissue_aware
    # We need a minimal paper summary file
    paper_path = PROJECT_ROOT / "data" / "spatial" / "dlpfc" / "dlpfc_background.txt"
    h5ad_path = PROJECT_ROOT / "data" / "datasets" / "dlpfc_151673" / "151673_filtered_feature_bc_matrix.h5"
    prompt_dir = str(PROJECT_ROOT / "src" / "spatial_explorer" / "prompts")

    if not paper_path.exists() or not h5ad_path.exists():
        print(f"[SKIP] DLPFC data not found")
        return False

    # use_tissue_awareness=False: should behave like original CellVoyager
    agent_off = AnalysisAgentV2(
        h5ad_path=str(h5ad_path),
        paper_summary_path=str(paper_path),
        model_name="claude-sonnet-4-6",
        analysis_name="test_ablation",
        num_analyses=1,
        max_iterations=3,
        prompt_dir=prompt_dir,
        output_dir=str(PROJECT_ROOT / "experiments" / "phase2_test" / "ablation"),
        use_self_critique=False,
        use_VLM=False,
        use_documentation=False,
        use_deepresearch_background=False,
        use_tissue_awareness=False,
    )
    assert agent_off.use_tissue_awareness is False
    assert not hasattr(agent_off, "morphology_analyzer")
    print("  use_tissue_awareness=False: OK (no tissue_aware loaded)")

    # use_tissue_awareness=True but no he_image_path: should disable
    agent_no_he = AnalysisAgentV2(
        h5ad_path=str(h5ad_path),
        paper_summary_path=str(paper_path),
        model_name="claude-sonnet-4-6",
        analysis_name="test_no_he",
        num_analyses=1,
        max_iterations=3,
        prompt_dir=prompt_dir,
        output_dir=str(PROJECT_ROOT / "experiments" / "phase2_test" / "no_he"),
        use_self_critique=False,
        use_VLM=False,
        use_documentation=False,
        use_deepresearch_background=False,
        use_tissue_awareness=True,
        he_image_path=None,
    )
    assert agent_no_he.use_tissue_awareness is False
    print("  use_tissue_awareness=True, no H&E: OK (auto-disabled)")

    # use_tissue_awareness=True with H&E path
    he_path = PROJECT_ROOT / "data" / "datasets" / "dlpfc_151673" / "spatial" / "tissue_hires_image.png"
    if he_path.exists():
        agent_on = AnalysisAgentV2(
            h5ad_path=str(h5ad_path),
            paper_summary_path=str(paper_path),
            model_name="claude-sonnet-4-6",
            analysis_name="test_tissue_on",
            num_analyses=1,
            max_iterations=3,
            prompt_dir=prompt_dir,
            output_dir=str(PROJECT_ROOT / "experiments" / "phase2_test" / "tissue_on"),
            use_self_critique=False,
            use_VLM=False,
            use_documentation=False,
            use_deepresearch_background=False,
            use_tissue_awareness=True,
            he_image_path=str(he_path),
            tissue_context="Human DLPFC",
        )
        assert agent_on.use_tissue_awareness is True
        assert hasattr(agent_on, "morphology_analyzer")
        assert hasattr(agent_on, "spatial_planner")
        assert agent_on.morphology_result is None  # Not yet run
        print("  use_tissue_awareness=True, with H&E: OK (components loaded)")
    else:
        print(f"  [SKIP] H&E image not found: {he_path}")

    print("[PASS] test_agent_init_with_tissue_awareness")
    return True


def main():
    print("=" * 60)
    print("Phase 2: Multi-Scale Agent Loop Tests")
    print(f"Project: {PROJECT_ROOT}")
    print("=" * 60)

    print("\n=== Test 1: MultiScaleSpatialPlanner (local) ===")
    t1_ok = test_multiscale_planning()

    print("\n=== Test 2: HypothesisGenerator + spatial context (API) ===")
    t2_ok = test_hypothesis_with_spatial_context()

    print("\n=== Test 3: Agent init with tissue awareness (local) ===")
    t3_ok = test_agent_init_with_tissue_awareness()

    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"  MultiScaleSpatialPlanner: {'PASS' if t1_ok else 'FAIL/SKIP'}")
    print(f"  Hypothesis + spatial ctx: {'PASS' if t2_ok else 'FAIL/SKIP'}")
    print(f"  Agent init:              {'PASS' if t3_ok else 'FAIL/SKIP'}")

    if t1_ok and t2_ok and t3_ok:
        print("\n[PASS] Phase 2 multi-scale agent loop validated")
    else:
        print("\n[PARTIAL] Some tests failed or were skipped")


if __name__ == "__main__":
    main()
