"""Task 3.2-b validation: run TopologyClassifier with real LLM on three datasets.

Pipeline per dataset:
    adata = run_agent._load_data(ds_name)
    profile = DataProfiler().profile(adata, ...)
    result = TopologyClassifier().classify(profile)  # <- real LLM call

Usage:
    python scripts/validate_topology.py              # run all 3 datasets
    python scripts/validate_topology.py mouse_brain  # run just one

Output:
    scripts/topology_validation_{timestamp}.json     # combined JSON
    stdout: human-readable summary per dataset

Cost: ~3-5s LLM per dataset + ~10s profiler = ~45s total for all three.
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

from spatial_explorer.data_scout import DataProfiler, TopologyClassifier

import run_agent as _run_agent_module

DATASETS = _run_agent_module.DATASETS
_load_data = _run_agent_module._load_data


EXPECTED = {
    "mouse_brain": "discrete_patches",
    "dlpfc": "layered",
    "breast_cancer": "mixed",
}


def _format_result(ds_name: str, profile, result) -> str:
    expected = EXPECTED.get(ds_name, "(unknown)")
    match_symbol = "MATCH" if result.topology_label == expected else "MISMATCH"
    lines = [
        f"  Dataset: {ds_name}",
        f"  DataProfile (input to classifier):",
        f"    n_obs: {profile.n_obs}  |  GT n_classes: {profile.ground_truth_n_classes}",
        f"    Moran's I: mean={profile.morans_I_top20_mean:.3f}  max={profile.morans_I_top20_max:.3f}  min={profile.morans_I_top20_min:.3f}",
        f"    Top 5 M.I. genes: {list(profile.morans_I_top5_genes.keys())}",
        f"    Scale: {profile.scale_bin}  Sparsity: {profile.sparsity_bin}  Species: {profile.species_guess}",
        f"",
        f"  TopologyClassifier output:",
        f"    Label       : {result.topology_label}",
        f"    Confidence  : {result.confidence}",
        f"    Reasoning   : {result.reasoning}",
        f"    Alternatives: {result.alternative_labels}",
        f"",
        f"  Expected: {expected}  ->  [{match_symbol}]",
    ]
    return "\n".join(lines)


def main(dataset_filter: str | None = None) -> int:
    profiler = DataProfiler()
    classifier = TopologyClassifier()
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
        print(f"Classifying: {ds_name}  (expected: {EXPECTED.get(ds_name, '?')})")
        print(f"{'='*70}")

        t0 = time.time()
        try:
            _h5ad_path, _summary, adata, gt_col = _load_data(ds_name)
        except Exception as e:
            print(f"  FAIL to load: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            results[ds_name] = {"error": f"load_failed: {e}"}
            continue

        has_he = False
        if "spatial" in adata.uns:
            for lib_id, lib_data in adata.uns["spatial"].items():
                if isinstance(lib_data, dict) and "images" in lib_data:
                    has_he = True
                    break

        t1 = time.time()
        try:
            profile = profiler.profile(
                adata,
                dataset_name=ds_name,
                ground_truth_col=gt_col,
                has_he_image=has_he,
                has_reference_scrna=False,
            )
        except Exception as e:
            print(f"  FAIL to profile: {type(e).__name__}: {e}")
            results[ds_name] = {"error": f"profile_failed: {e}"}
            continue
        profile_elapsed = time.time() - t1

        t2 = time.time()
        try:
            result = classifier.classify(profile)
        except Exception as e:
            print(f"  FAIL to classify: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            results[ds_name] = {
                "error": f"classify_failed: {e}",
                "profile": profile.to_dict(),
            }
            continue
        classify_elapsed = time.time() - t2

        print(_format_result(ds_name, profile, result))
        print(f"\n  Timing: load={time.time() - t0 - profile_elapsed - classify_elapsed:.1f}s "
              f"profile={profile_elapsed:.1f}s classify={classify_elapsed:.1f}s")

        results[ds_name] = {
            "profile": profile.to_dict(),
            "topology": result.to_dict(),
            "expected_label": EXPECTED.get(ds_name),
            "match": result.topology_label == EXPECTED.get(ds_name),
            "timing": {
                "profile_s": profile_elapsed,
                "classify_s": classify_elapsed,
            },
        }

    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")
    for ds_name, r in results.items():
        if "error" in r:
            print(f"  {ds_name:15s}  ERROR: {r['error']}")
        else:
            symbol = "MATCH   " if r["match"] else "MISMATCH"
            print(f"  {ds_name:15s}  {symbol}  label={r['topology']['topology_label']:20s}  "
                  f"confidence={r['topology']['confidence']}")

    out_dir = ROOT / "scripts"
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"topology_validation_{timestamp}.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False, default=str)
    print(f"\nResults written to: {out_path}")

    return 0


if __name__ == "__main__":
    filter_arg = sys.argv[1] if len(sys.argv) > 1 else None
    raise SystemExit(main(filter_arg))
