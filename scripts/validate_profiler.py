"""Task 3.1 validation: run DataProfiler on all three registered datasets.

Uses run_agent.py's own DATASETS registry and _load_data function so we stay
synchronized with the production loader logic.

Usage:
    python scripts/validate_profiler.py            # run all 3 datasets
    python scripts/validate_profiler.py mouse_brain # run just one

Output:
    scripts/profiler_validation_{timestamp}.json   # combined JSON for review
    stdout: human-readable summary per dataset
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "vendored"))
sys.path.insert(0, str(ROOT))

from spatial_explorer.data_scout import DataProfiler

import run_agent as _run_agent_module

DATASETS = _run_agent_module.DATASETS
_load_data = _run_agent_module._load_data


def _summarize(profile) -> str:
    d = profile.to_dict()
    lines = [
        f"  Dataset: {d['dataset_name']}",
        f"  Shape: {d['n_obs']} spots x {d['n_vars']} genes",
        f"  Scale bin: {d['scale_bin']}  Sparsity: {d['sparsity_bin']} (zero_ratio={d['zero_ratio']:.3f})",
        f"  Median UMI: {d['median_umi']:.0f}",
        f"  Platform: {d['platform_guess']} (confidence: {d['platform_confidence']})",
        f"  Bbox: {d['spatial_bbox_width']:.0f} x {d['spatial_bbox_height']:.0f}, density: {d['spot_density']:.5f}",
        f"  Species: {d['species_guess']} (confidence: {d['species_confidence']})",
        f"  Ground truth: {d['has_ground_truth']} (col={d['ground_truth_col']}, n_classes={d['ground_truth_n_classes']})",
        f"  Moran's I top20: mean={d['morans_I_top20_mean']:.3f} max={d['morans_I_top20_max']:.3f} min={d['morans_I_top20_min']:.3f}",
        f"  Top 5 Moran's I genes: {list(d['morans_I_top5_genes'].keys())}",
    ]
    return "\n".join(lines)


def main(dataset_filter: str | None = None) -> int:
    profiler = DataProfiler()
    results = {}

    targets = (
        [dataset_filter] if dataset_filter
        else ["mouse_brain", "dlpfc", "breast_cancer"]
    )

    for ds_name in targets:
        if ds_name not in DATASETS:
            print(f"Unknown dataset: {ds_name}. Skipping.")
            continue
        print(f"\n{'='*70}")
        print(f"Profiling: {ds_name}")
        print(f"{'='*70}")

        t0 = time.time()
        try:
            # Production loader: handles h5ad→visium fallback, DLPFC layer_map
            # injection, obs_names_make_unique, obs column cleaning.
            # Returns (h5ad_path, adata_summary, adata, ground_truth_col).
            _h5ad_path, _summary, adata, gt_col = _load_data(ds_name)
        except Exception as e:
            print(f"  FAIL to load: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            results[ds_name] = {"error": f"{type(e).__name__}: {e}"}
            continue

        load_elapsed = time.time() - t0
        print(f"  Loaded in {load_elapsed:.1f}s")

        has_he = False
        if "spatial" in adata.uns:
            for lib_id, lib_data in adata.uns["spatial"].items():
                if isinstance(lib_data, dict) and "images" in lib_data:
                    has_he = True
                    break

        t1 = time.time()
        profile = profiler.profile(
            adata,
            dataset_name=ds_name,
            ground_truth_col=gt_col,
            has_he_image=has_he,
            has_reference_scrna=False,
        )
        profile_elapsed = time.time() - t1
        print(f"  Profiled in {profile_elapsed:.1f}s (Moran's I dominant)")
        print()
        print(_summarize(profile))

        results[ds_name] = {
            "profile": profile.to_dict(),
            "timing": {"load_s": load_elapsed, "profile_s": profile_elapsed},
        }

    out_dir = ROOT / "scripts"
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"profiler_validation_{timestamp}.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False, default=str)
    print(f"\n{'='*70}")
    print(f"Results written to: {out_path}")
    print(f"{'='*70}")

    return 0


if __name__ == "__main__":
    filter_arg = sys.argv[1] if len(sys.argv) > 1 else None
    raise SystemExit(main(filter_arg))
