"""Quick profile summary viewer — avoids PowerShell escaping hell.

Usage:
    python scripts/view_profile_summary.py                    # latest JSON
    python scripts/view_profile_summary.py <json_filename>    # specific file
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def main():
    if len(sys.argv) > 1:
        fpath = SCRIPTS / sys.argv[1]
    else:
        candidates = sorted(SCRIPTS.glob("profiler_validation_*.json"))
        if not candidates:
            print("No profiler_validation_*.json files found in scripts/")
            return 1
        fpath = candidates[-1]

    print(f"Viewing: {fpath.name}")
    print()

    with fpath.open(encoding="utf-8") as f:
        data = json.load(f)

    for ds_name, result in data.items():
        print("=" * 70)
        print(f"=== {ds_name} ===")
        print("=" * 70)
        if "error" in result:
            print(f"  ERROR: {result['error']}")
            print()
            continue

        p = result["profile"]
        print(f"  Shape              : {p['n_obs']} x {p['n_vars']}")
        print(f"  Zero ratio         : {p['zero_ratio']:.3f}  ({p['sparsity_bin']})")
        print(f"  Median UMI         : {p['median_umi']:.0f}")
        print(f"  Scale bin          : {p['scale_bin']}")
        print(f"  Platform           : {p['platform_guess']} (confidence: {p['platform_confidence']})")
        print(f"  Bbox               : {p['spatial_bbox_width']:.0f} x {p['spatial_bbox_height']:.0f}")
        print(f"  Spot density       : {p['spot_density']:.6f}")
        print(f"  Species            : {p['species_guess']} (confidence: {p['species_confidence']})")
        print(f"  Has H&E            : {p['has_he_image']}")
        print(f"  Has GT             : {p['has_ground_truth']}")
        if p["has_ground_truth"]:
            print(f"    GT col           : {p['ground_truth_col']}")
            print(f"    GT n_classes     : {p['ground_truth_n_classes']}")
        print(f"  Moran's I top20:")
        print(f"    mean             : {p['morans_I_top20_mean']:.3f}")
        print(f"    max              : {p['morans_I_top20_max']:.3f}")
        print(f"    min              : {p['morans_I_top20_min']:.3f}")
        print(f"  Top 5 M.I. genes:")
        for gene, I in p["morans_I_top5_genes"].items():
            print(f"    {gene:25s}  I = {I:.3f}")
        if "timing" in result:
            print(f"  Timing             : load={result['timing']['load_s']:.1f}s  profile={result['timing']['profile_s']:.1f}s")
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
