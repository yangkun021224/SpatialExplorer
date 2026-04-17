"""Task 3.4-b validation: run DataScoutAgent end-to-end on three datasets.

Pipeline per dataset:
    adata = run_agent._load_data(ds_name)
    report = DataScoutAgent().scout(adata, dataset_name, ground_truth_col, has_he_image)
    report.save_json(f"scripts/scout_report_{dataset_name}_{timestamp}.json")

Uses real 108-tool tools.json and real LLM (TopologyClassifier).

Usage:
    python scripts/validate_scout_agent.py              # run all 3 datasets
    python scripts/validate_scout_agent.py mouse_brain  # run just one

Output:
    scripts/scout_report_{dataset}_{timestamp}.json     # one per dataset
    scripts/scout_validation_summary_{timestamp}.json   # combined summary
    stdout: per-dataset summary via DataScoutReport.summary_lines()

Cost: ~60s total for all three (three real LLM calls via TopologyClassifier).

Expected after D13 tie-breaker (Task 3.4-a):
    mouse_brain top-1: banksy (was banksy, unchanged)
    dlpfc top-1:       stagate (was graphst; tie-breaker favors higher
                       ground_truth_benchmark max value)
    breast_cancer top-1: novae (was novae, unchanged)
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

from spatial_explorer.data_scout import DataScoutAgent

import run_agent as _run_agent_module

DATASETS = _run_agent_module.DATASETS
_load_data = _run_agent_module._load_data


# Expected top-1 tool_ids under topology-aware tie-breaker (Task 3.4-c).
# - mouse_brain: no mouse_brain_ARI benchmarks → tie-breaker falls to alphabetical
#   → 'banksy' < 'novae' → banksy wins (matches Phase 2 Agent's STAGATE->BANKSY choice)
# - dlpfc: DLPFC_ARI benchmarks — graphst=0.66 > stagate=0.52 → graphst wins
#   (this is a legitimate supersession of Phase 2's stagate choice by published benchmark)
# - breast_cancer: mixed topology, Novae has unique strong fit, clear winner
EXPECTED_TOP1 = {
    "mouse_brain": "banksy",
    "dlpfc": "graphst",
    "breast_cancer": "novae",
}


def _check_top1(dataset: str, report) -> str:
    """Return a human-readable match/mismatch token for SUMMARY."""
    expected = EXPECTED_TOP1.get(dataset)
    if not expected:
        return f"(no expected)"
    matches = report.tool_recommendations.get("spatial_domain_detection", [])
    if not matches:
        return f"FAIL (no matches)"
    actual = matches[0].tool_id
    symbol = "MATCH   " if actual == expected else "MISMATCH"
    return f"{symbol} top1={actual} (expected={expected})"


def main(dataset_filter: str | None = None) -> int:
    agent = DataScoutAgent()
    print(f"DataScoutAgent ready (top_k={agent._top_k}, categories={agent._categories})")

    summary = {}
    targets = (
        [dataset_filter] if dataset_filter
        else ["mouse_brain", "dlpfc", "breast_cancer"]
    )
    timestamp = time.strftime("%Y%m%d_%H%M%S")

    for ds_name in targets:
        if ds_name not in DATASETS:
            print(f"Unknown dataset: {ds_name}. Skipping.")
            continue

        print(f"\n{'='*72}")
        print(f"SCOUTING: {ds_name}  (expected top1: {EXPECTED_TOP1.get(ds_name, '?')})")
        print(f"{'='*72}")

        t0 = time.time()
        try:
            _h5ad_path, _summary, adata, gt_col = _load_data(ds_name)
        except Exception as e:
            print(f"  FAIL to load: {type(e).__name__}: {e}")
            summary[ds_name] = {"error": f"load_failed: {e}"}
            continue

        has_he = False
        if "spatial" in adata.uns:
            for lib_id, lib_data in adata.uns["spatial"].items():
                if isinstance(lib_data, dict) and "images" in lib_data:
                    has_he = True
                    break
        load_elapsed = time.time() - t0

        try:
            report = agent.scout(
                adata,
                dataset_name=ds_name,
                ground_truth_col=gt_col,
                has_he_image=has_he,
                has_reference_scrna=False,
            )
        except Exception as e:
            print(f"  FAIL to scout: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            summary[ds_name] = {"error": f"scout_failed: {e}"}
            continue

        print()
        for line in report.summary_lines():
            print(line)

        print(f"\n  Tool top-5 rationale (category=spatial_domain_detection):")
        matches = report.tool_recommendations.get("spatial_domain_detection", [])
        for i, m in enumerate(matches, 1):
            print(f"    #{i} {m.tool_name} (id={m.tool_id}) score={m.score:.2f}")

        report_path = ROOT / "scripts" / f"scout_report_{ds_name}_{timestamp}.json"
        report.save_json(report_path)
        print(f"\n  Saved: {report_path.name}")

        check = _check_top1(ds_name, report)
        print(f"  Expected check: {check}")

        summary[ds_name] = {
            "top1_tool_id": matches[0].tool_id if matches else None,
            "top1_score": matches[0].score if matches else None,
            "top3_tool_ids": [m.tool_id for m in matches[:3]],
            "top3_scores": [m.score for m in matches[:3]],
            "expected_top1": EXPECTED_TOP1.get(ds_name),
            "top1_match": (
                matches[0].tool_id == EXPECTED_TOP1.get(ds_name)
                if matches and EXPECTED_TOP1.get(ds_name) else None
            ),
            "topology": report.topology.topology_label,
            "topology_confidence": report.topology.confidence,
            "scout_total_seconds": (
                sum(report.elapsed_seconds.values())
                + load_elapsed
            ),
            "report_path": str(report_path.relative_to(ROOT)),
        }

    print(f"\n{'='*72}")
    print("SUMMARY")
    print(f"{'='*72}")
    for ds_name, r in summary.items():
        if "error" in r:
            print(f"  {ds_name:15s}  ERROR: {r['error']}")
            continue
        top3 = ", ".join(r["top3_tool_ids"])
        expected = r.get("expected_top1") or "(none)"
        flag = "MATCH" if r.get("top1_match") else "MISMATCH" if r.get("top1_match") is False else "N/A"
        print(
            f"  {ds_name:15s}  topology={r['topology']:20s}  "
            f"top1={r['top1_tool_id']:12s}  expected={expected:12s}  [{flag}]"
        )

    out_path = ROOT / "scripts" / f"scout_validation_summary_{timestamp}.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
    print(f"\nSummary written to: {out_path}")

    return 0


if __name__ == "__main__":
    filter_arg = sys.argv[1] if len(sys.argv) > 1 else None
    raise SystemExit(main(filter_arg))
