"""Task 3.3-b validation: ToolMatcher on three datasets with real tools.json.

Pipeline per dataset:
    adata = run_agent._load_data(ds_name)
    profile = DataProfiler().profile(adata, ...)
    topology = TopologyClassifier().classify(profile)  # real LLM
    matches = ToolSelector().match_by_data_features(
        profile, topology.topology_label, category="spatial_domain_detection", top_k=5,
    )

Uses the real 108-tool tools.json (not the mock mini registry of unit tests).

Usage:
    python scripts/validate_tool_matcher.py              # run all 3 datasets
    python scripts/validate_tool_matcher.py mouse_brain  # run just one

Output:
    scripts/tool_matcher_validation_{timestamp}.json     # combined JSON
    stdout: ranked top-5 per dataset + rationale + Phase 2 baseline comparison

Cost: ~45-60s total (same as validate_topology.py — reuses profile + classify).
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
from spatial_explorer.tool_registry import ToolSelector

import run_agent as _run_agent_module

DATASETS = _run_agent_module.DATASETS
_load_data = _run_agent_module._load_data


# Phase 2 Agent's final tool choices — used for comparison, not assertion.
# Values are tool_id from tools.json (not adata.obs column names produced by
# the tools; e.g., "banksy" not "banksy_domains").
# breast_cancer's Phase 2 choice (spatial_leiden / default Leiden) is not a
# registered tool_id in spatial_domain_detection category, so no baseline.
PHASE2_BASELINE = {
    "mouse_brain": "banksy",
    "dlpfc": "stagate",
    "breast_cancer": None,
}


def _format_match(m, rank: int) -> str:
    """One tool match rendered as multi-line block."""
    lines = [
        f"  #{rank}  {m.tool_name}  (id: {m.tool_id})  score={m.score:.2f}",
        f"       rationale:",
    ]
    for r in m.rationale:
        lines.append(f"         - {r}")
    if m.warnings:
        lines.append(f"       warnings:")
        for w in m.warnings:
            lines.append(f"         ! {w}")
    return "\n".join(lines)


def _baseline_comparison(matches: list, baseline_tool_id: str | None) -> str:
    """Render baseline comparison: is Phase 2's choice in the top-k?"""
    if not baseline_tool_id:
        return "  (no Phase 2 baseline for this dataset)"

    ids = [m.tool_id for m in matches]
    if baseline_tool_id in ids:
        rank = ids.index(baseline_tool_id) + 1
        score = matches[rank - 1].score
        return f"  Phase 2 baseline '{baseline_tool_id}' found at rank #{rank} (score={score:.2f})"
    else:
        return (
            f"  Phase 2 baseline '{baseline_tool_id}' NOT in top-{len(matches)} — "
            f"matcher diverges from Agent's learned choice"
        )


def main(dataset_filter: str | None = None) -> int:
    profiler = DataProfiler()
    classifier = TopologyClassifier()
    selector = ToolSelector()
    print(f"Loaded tools.json: {selector.total_tools} tools total")

    results = {}
    targets = (
        [dataset_filter] if dataset_filter
        else ["mouse_brain", "dlpfc", "breast_cancer"]
    )

    for ds_name in targets:
        if ds_name not in DATASETS:
            print(f"Unknown dataset: {ds_name}. Skipping.")
            continue

        print(f"\n{'='*72}")
        print(f"MATCHING: {ds_name}")
        print(f"{'='*72}")

        t0 = time.time()
        try:
            _h5ad_path, _summary, adata, gt_col = _load_data(ds_name)
        except Exception as e:
            print(f"  FAIL to load: {type(e).__name__}: {e}")
            results[ds_name] = {"error": f"load_failed: {e}"}
            continue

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

        t2 = time.time()
        try:
            topology_result = classifier.classify(profile)
        except Exception as e:
            print(f"  FAIL to classify: {type(e).__name__}: {e}")
            results[ds_name] = {
                "error": f"classify_failed: {e}",
                "profile": profile.to_dict(),
            }
            continue
        classify_elapsed = time.time() - t2

        t3 = time.time()
        matches = selector.match_by_data_features(
            profile,
            topology=topology_result.topology_label,
            category="spatial_domain_detection",
            top_k=5,
        )
        match_elapsed = time.time() - t3

        print(f"\nDataProfile summary:")
        print(f"  n_obs={profile.n_obs}  scale={profile.scale_bin}  sparsity={profile.sparsity_bin}")
        print(f"  platform={profile.platform_guess}  has_he={profile.has_he_image}")
        print(f"  Moran's I: mean={profile.morans_I_top20_mean:.3f}  max={profile.morans_I_top20_max:.3f}")
        print(f"\nTopologyClassifier:")
        print(f"  label={topology_result.topology_label}  confidence={topology_result.confidence}")
        print(f"\nToolMatcher top-5 for category='spatial_domain_detection':")
        if not matches:
            print("  (no candidates — all tools failed hard filter)")
        for i, m in enumerate(matches, 1):
            print(_format_match(m, i))

        print(f"\nPhase 2 baseline comparison:")
        print(_baseline_comparison(matches, PHASE2_BASELINE.get(ds_name)))

        print(f"\nTiming: load={time.time()-t0-profile_elapsed-classify_elapsed-match_elapsed:.1f}s "
              f"profile={profile_elapsed:.1f}s classify={classify_elapsed:.1f}s match={match_elapsed:.3f}s")

        results[ds_name] = {
            "profile": profile.to_dict(),
            "topology": topology_result.to_dict(),
            "matches": [m.to_dict() for m in matches],
            "phase2_baseline": PHASE2_BASELINE.get(ds_name),
            "phase2_in_topk": (
                PHASE2_BASELINE.get(ds_name) in [m.tool_id for m in matches]
                if PHASE2_BASELINE.get(ds_name) else None
            ),
            "timing": {
                "profile_s": profile_elapsed,
                "classify_s": classify_elapsed,
                "match_s": match_elapsed,
            },
        }

    print(f"\n{'='*72}")
    print("SUMMARY")
    print(f"{'='*72}")
    for ds_name, r in results.items():
        if "error" in r:
            print(f"  {ds_name:15s}  ERROR: {r['error']}")
            continue
        top_ids = [m["tool_id"] for m in r["matches"]]
        top3 = ", ".join(top_ids[:3])
        baseline = r.get("phase2_baseline") or "(none)"
        match_flag = "IN_TOPK" if r.get("phase2_in_topk") else "DIVERGED"
        print(f"  {ds_name:15s}  topology={r['topology']['topology_label']:20s}  top3=[{top3}]  baseline={baseline}  [{match_flag}]")

    out_dir = ROOT / "scripts"
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"tool_matcher_validation_{timestamp}.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False, default=str)
    print(f"\nResults written to: {out_path}")

    return 0


if __name__ == "__main__":
    filter_arg = sys.argv[1] if len(sys.argv) > 1 else None
    raise SystemExit(main(filter_arg))
