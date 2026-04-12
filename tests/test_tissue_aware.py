"""Phase 1 tests for tissue_aware module.

Test 1: TissueMorphologyAnalyzer — VLM H&E analysis (requires API)
Test 2: RegionMapper — spatial clustering + region assignment (local only)

Usage:
    cd F:/Resource/SpatialExplorer_Standalone
    PYTHONUTF8=1 PYTHONPATH="src;vendored" python tests/test_tissue_aware.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Ensure imports work
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "vendored"))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]

RESULTS_DIR = PROJECT_ROOT / "experiments" / "phase1_test"


def test_morphology_analyzer():
    """Test H&E analysis on DLPFC (calls VLM API)."""
    from spatial_explorer.tissue_aware import TissueMorphologyAnalyzer

    analyzer = TissueMorphologyAnalyzer()

    he_path = PROJECT_ROOT / "data/datasets/dlpfc_151673/spatial/tissue_hires_image.png"
    if not he_path.exists():
        print(f"[SKIP] DLPFC image not found: {he_path}")
        return False

    print("Calling VLM for DLPFC H&E analysis...")
    result = analyzer.analyze_tissue(
        he_image_path=str(he_path),
        tissue_context="Human dorsolateral prefrontal cortex (DLPFC)",
    )

    # Validate structure
    assert "regions" in result, "Missing 'regions' key"
    assert len(result["regions"]) >= 3, f"Too few regions: {len(result['regions'])}"
    assert "hypothesis_seeds" in result, "Missing 'hypothesis_seeds' key"
    assert len(result["hypothesis_seeds"]) >= 3, f"Too few hypotheses: {len(result['hypothesis_seeds'])}"

    print(f"  Regions: {len(result['regions'])}")
    for r in result["regions"]:
        print(f"    - {r['name']} ({r.get('estimated_area_fraction', 0):.0%})")
    print(f"  Hypotheses: {len(result['hypothesis_seeds'])}")

    # Test get_region_summary
    summary = analyzer.get_region_summary(result)
    assert len(summary) > 100, f"Summary too short: {len(summary)}"
    print(f"  Summary ({len(summary)} chars):")
    print(f"    {summary[:200]}...")

    # Test get_hypothesis_seeds
    seeds = analyzer.get_hypothesis_seeds(result)
    assert seeds == result["hypothesis_seeds"]

    # Save result
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_DIR / "morphology_dlpfc.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"  Saved: {RESULTS_DIR / 'morphology_dlpfc.json'}")

    return True


def test_region_mapper():
    """Test spatial clustering + region mapping on DLPFC."""
    import scanpy as sc
    from spatial_explorer.tissue_aware import RegionMapper

    # Load DLPFC data — handle .txt positions file
    data_dir = PROJECT_ROOT / "data/datasets/dlpfc_151673"
    spatial_dir = data_dir / "spatial"

    # scanpy.read_visium expects tissue_positions_list.csv
    csv_path = spatial_dir / "tissue_positions_list.csv"
    txt_path = spatial_dir / "tissue_positions_list.txt"
    created_csv = False
    if not csv_path.exists() and txt_path.exists():
        shutil.copy2(txt_path, csv_path)
        created_csv = True
        print(f"  Copied {txt_path.name} -> {csv_path.name}")

    try:
        print("Loading DLPFC Visium data...")
        adata = sc.read_visium(
            str(data_dir),
            count_file="151673_filtered_feature_bc_matrix.h5",
        )
        adata.var_names_make_unique()
        print(f"  Loaded: {adata.shape[0]} spots x {adata.shape[1]} genes")

        # Use mock morphology result (avoid API call)
        mock_morphology = {
            "regions": [
                {"name": "Layer 1 (Molecular)", "description": "sparse", "estimated_area_fraction": 0.05},
                {"name": "Layer 2/3 (External Pyramidal)", "description": "dense pyramidal", "estimated_area_fraction": 0.25},
                {"name": "Layer 4 (Internal Granular)", "description": "granular", "estimated_area_fraction": 0.15},
                {"name": "Layer 5 (Internal Pyramidal)", "description": "large pyramidal", "estimated_area_fraction": 0.15},
                {"name": "Layer 6 (Multiform)", "description": "polymorphic", "estimated_area_fraction": 0.15},
                {"name": "White Matter", "description": "myelinated axons", "estimated_area_fraction": 0.25},
            ]
        }

        mapper = RegionMapper(n_clusters=6)
        print("Running spatial clustering + region mapping...")
        mapper.map_regions(adata, mock_morphology)

        assert "spatial_cluster" in adata.obs.columns, "Missing spatial_cluster"
        assert "morphology_region" in adata.obs.columns, "Missing morphology_region"

        n_clusters = adata.obs["spatial_cluster"].nunique()
        region_counts = adata.obs["morphology_region"].value_counts()
        print(f"  Spatial clusters: {n_clusters}")
        print(f"  Region distribution:")
        for region, count in region_counts.items():
            print(f"    {region}: {count} spots ({count/len(adata):.1%})")

        # Visualize
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        viz_path = str(RESULTS_DIR / "region_mapping.png")
        print(f"  Generating visualization...")
        mapper.visualize_mapping(adata, save_path=viz_path)
        print(f"  Saved: {viz_path}")

        return True

    finally:
        # Clean up the copied csv if we created it
        if created_csv and csv_path.exists():
            csv_path.unlink()
            print(f"  Cleaned up temporary {csv_path.name}")


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Phase 1: tissue_aware Module Tests")
    print(f"Project: {PROJECT_ROOT}")
    print("=" * 60)

    print("\n=== Test 1: Morphology Analyzer (VLM API) ===")
    t1_ok = test_morphology_analyzer()

    print("\n=== Test 2: Region Mapper (local) ===")
    t2_ok = test_region_mapper()

    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"  Morphology Analyzer: {'PASS' if t1_ok else 'FAIL/SKIP'}")
    print(f"  Region Mapper:       {'PASS' if t2_ok else 'FAIL/SKIP'}")

    if t1_ok and t2_ok:
        print("\n[PASS] Phase 1 tissue_aware module validated")
    else:
        print("\n[PARTIAL] Some tests failed or were skipped")


if __name__ == "__main__":
    main()
