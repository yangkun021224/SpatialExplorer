"""Phase 3 dry-run: full pipeline init → Phase 0 → plan → Scale 1 hypothesis.

Does NOT execute code in Jupyter. Only verifies:
1. Agent initializes with DLPFC dataset
2. Phase 0 morphology analysis completes (VLM call)
3. Multi-scale plan is generated (4 scales)
4. Scale 1 hypothesis is generated (LLM call)
5. Generated code contains squidpy spatial functions
6. SpatialValidator works on DLPFC data (Moran's I)

Usage:
    cd F:/Resource/SpatialExplorer_Standalone
    PYTHONUTF8=1 PYTHONPATH="src;vendored" python tests/test_end_to_end_dryrun.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "vendored"))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]

RESULTS_DIR = PROJECT_ROOT / "experiments" / "phase3_test"


def test_spatial_validator():
    """Test SpatialValidator on DLPFC with known genes."""
    import scanpy as sc
    from spatial_explorer.tissue_aware import SpatialValidator

    data_dir = PROJECT_ROOT / "data/datasets/dlpfc_151673"
    spatial_dir = data_dir / "spatial"

    # Handle .txt → .csv
    csv_path = spatial_dir / "tissue_positions_list.csv"
    txt_path = spatial_dir / "tissue_positions_list.txt"
    created_csv = False
    if not csv_path.exists() and txt_path.exists():
        shutil.copy2(txt_path, csv_path)
        created_csv = True

    try:
        print("  Loading DLPFC data...")
        adata = sc.read_visium(
            str(data_dir),
            count_file="151673_filtered_feature_bc_matrix.h5",
        )
        adata.var_names_make_unique()

        # Preprocess minimally for Moran's I
        sc.pp.normalize_total(adata, target_sum=1e4)
        sc.pp.log1p(adata)

        validator = SpatialValidator(significance_threshold=0.05)

        # Test known spatially variable genes
        test_genes = ["MBP", "PLP1", "MOBP", "CUX2", "RORB"]
        print(f"  Validating {len(test_genes)} genes...")
        for gene in test_genes:
            result = validator.validate_spatial_gene(adata, gene)
            status = "SV" if result["is_spatially_variable"] else "not SV"
            if result["morans_I"] is not None:
                print(f"    {gene}: I={result['morans_I']:.3f}, p={result['pvalue']:.2e} [{status}]")
            else:
                print(f"    {gene}: {result['interpretation']}")

        # Test nonexistent gene
        result_bad = validator.validate_spatial_gene(adata, "FAKEGENE123")
        assert not result_bad["is_spatially_variable"]
        assert result_bad["morans_I"] is None
        print("    FAKEGENE123: correctly flagged as not found")

        # Test batch validation
        findings = [
            {"description": "White matter markers", "genes": ["MBP", "PLP1", "MOBP"]},
            {"description": "Cortical layer markers", "genes": ["CUX2", "RORB"]},
        ]
        batch = validator.validate_findings_batch(adata, findings)
        for b in batch:
            print(f"    Batch: {b['description']} — {b['n_genes_validated']}/{b['n_genes_total']} validated")

        # Save results
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        with open(RESULTS_DIR / "validator_results.json", "w", encoding="utf-8") as f:
            json.dump(batch, f, indent=2, ensure_ascii=False, default=str)

        print("[PASS] test_spatial_validator")
        return True

    finally:
        if created_csv and csv_path.exists():
            csv_path.unlink()


def test_dryrun_pipeline():
    """Dry-run: init → Phase 0 → plan → Scale 1 hypothesis (no execution)."""
    from cellvoyager.agent import AnalysisAgentV2
    from spatial_explorer.tissue_aware import TissueMorphologyAnalyzer
    from spatial_explorer.tissue_aware.spatial_planner import MultiScaleSpatialPlanner

    h5ad_path = PROJECT_ROOT / "data/datasets/dlpfc_151673/151673_filtered_feature_bc_matrix.h5"
    paper_path = PROJECT_ROOT / "data/spatial/dlpfc/dlpfc_background.txt"
    he_path = PROJECT_ROOT / "data/datasets/dlpfc_151673/spatial/tissue_hires_image.png"
    prompt_dir = str(PROJECT_ROOT / "src" / "spatial_explorer" / "prompts")

    for p in [h5ad_path, paper_path, he_path]:
        if not p.exists():
            print(f"[SKIP] Missing: {p}")
            return False

    output_dir = str(RESULTS_DIR / "dryrun_output")

    # Step 1: Initialize agent
    print("  Step 1: Initializing agent...")
    agent = AnalysisAgentV2(
        h5ad_path=str(h5ad_path),
        paper_summary_path=str(paper_path),
        model_name="claude-sonnet-4-6",
        analysis_name="dlpfc_dryrun",
        num_analyses=4,
        max_iterations=4,
        prompt_dir=prompt_dir,
        output_dir=output_dir,
        use_self_critique=False,
        use_VLM=False,
        use_documentation=False,
        use_deepresearch_background=False,
        use_tissue_awareness=True,
        he_image_path=str(he_path),
        tissue_context="Human dorsolateral prefrontal cortex (DLPFC)",
        use_multiscale_planning=True,
    )
    assert agent.use_tissue_awareness is True
    assert hasattr(agent, "morphology_analyzer")
    assert hasattr(agent, "spatial_planner")
    print("    Agent initialized OK")

    # Step 2: Phase 0 — morphology analysis (VLM call)
    print("  Step 2: Phase 0 morphology analysis (VLM call)...")
    morphology_result = agent.morphology_analyzer.analyze_tissue(
        he_image_path=str(he_path),
        tissue_context="Human dorsolateral prefrontal cortex (DLPFC)",
    )
    regions = morphology_result.get("regions", [])
    seeds = morphology_result.get("hypothesis_seeds", [])
    print(f"    Regions: {len(regions)}, Hypothesis seeds: {len(seeds)}")
    assert len(regions) >= 3, f"Too few regions: {len(regions)}"

    # Step 3: Generate multi-scale plan
    print("  Step 3: Generating multi-scale plan...")
    scales = agent.spatial_planner.generate_plan(
        morphology_result,
        agent.adata_summary,
        agent.paper_summary,
    )
    assert len(scales) == 4
    for i, s in enumerate(scales):
        print(f"    Scale {i+1}: {s.name} ({len(s.prompt_context)} chars context)")

    # Step 4: Inject morphology context + generate Scale 1 hypothesis (LLM call)
    print("  Step 4: Generating Scale 1 hypothesis (LLM call)...")
    region_summary = agent.morphology_analyzer.get_region_summary(morphology_result)
    agent.hypothesis_generator.set_morphology_context(region_summary, seeds)

    analysis = agent.hypothesis_generator.generate_idea(
        past_analyses="",
        analysis_idx=0,
        spatial_context=scales[0].prompt_context,
    )

    hypothesis = analysis["hypothesis"]
    plan_steps = analysis["analysis_plan"]
    code = analysis["first_step_code"]

    print(f"    Hypothesis: {hypothesis[:120]}...")
    print(f"    Plan steps: {len(plan_steps)}")
    print(f"    Code length: {len(code)} chars")

    # Step 5: Verify code contains spatial functions
    spatial_keywords = ["sq.", "squidpy", "spatial", "leiden", "neighbors"]
    found = [kw for kw in spatial_keywords if kw in code.lower()]
    print(f"    Spatial keywords in code: {found}")
    assert len(found) >= 1, f"Generated code lacks spatial functions: {code[:200]}"

    # Save results
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    result = {
        "morphology_regions": len(regions),
        "hypothesis_seeds": len(seeds),
        "scales": [s.name for s in scales],
        "hypothesis": hypothesis,
        "plan_steps": plan_steps,
        "first_step_code": code,
        "spatial_keywords_found": found,
    }
    with open(RESULTS_DIR / "dryrun_result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"    Saved: {RESULTS_DIR / 'dryrun_result.json'}")

    print("[PASS] test_dryrun_pipeline")
    return True


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Phase 3: End-to-End Dry-Run Tests")
    print(f"Project: {PROJECT_ROOT}")
    print("=" * 60)

    print("\n=== Test 1: SpatialValidator (Moran's I on DLPFC) ===")
    t1_ok = test_spatial_validator()

    print("\n=== Test 2: Dry-Run Pipeline (init → Phase 0 → plan → hypothesis) ===")
    t2_ok = test_dryrun_pipeline()

    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"  SpatialValidator:  {'PASS' if t1_ok else 'FAIL/SKIP'}")
    print(f"  Dry-run pipeline:  {'PASS' if t2_ok else 'FAIL/SKIP'}")

    if t1_ok and t2_ok:
        print("\n[PASS] Phase 3 end-to-end dry-run validated")
    else:
        print("\n[PARTIAL] Some tests failed or were skipped")


if __name__ == "__main__":
    main()
