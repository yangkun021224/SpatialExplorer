#!/usr/bin/env python3
"""Adjudicate prereg sdd_nonvisium_delivery_20260929: consensus (C) vs the PAS-selected column (A), non-Visium.

Reads, for each of the eight preregistered BenchmarkST sections, the run's delivered column
(result.json -> report.delivered_domain_col, rule A) and the per-column scores the Core8 report wrote
(csv/sdd_metric_scores.csv; the "consensus" row is rule C), applies the four criteria exactly as written, and
writes verdict.json next to the runs. A section counts only if its run finished (analysis_report.json present,
scores present, both A and C scored).
Usage: python scripts/optimization/adjudicate_nonvisium_delivery.py outputs/delivery_rule_heldout_20260929
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

SECTIONS = ["benchmarkst_mhypo_0_04", "benchmarkst_mhypo_0_09", "benchmarkst_mhypo_0_14", "benchmarkst_mhypo_0_19",
            "benchmarkst_mhypo_0_24", "benchmarkst_mpfc1", "benchmarkst_mpfc2", "benchmarkst_mpfc3"]
MIN_SECTIONS, MEAN_GAIN, TIE, WORST = 6, 0.02, 0.005, 0.10


def section(root: Path, key: str) -> dict:
    d = root / key
    rec = {"section": key}
    scores = d / "csv" / "sdd_metric_scores.csv"
    if not (d / "analysis_report.json").is_file() or not (d / "result.json").is_file() or not scores.is_file():
        return {**rec, "status": "did not finish"}
    rows = {r["tool"]: r for r in csv.DictReader(scores.open(encoding="utf-8"))}
    delivered = json.loads((d / "result.json").read_text(encoding="utf-8"))["report"].get("delivered_domain_col")
    a_tool = "consensus" if delivered == "consensus_domains" else str(delivered or "").removesuffix("_domains")
    if "consensus" not in rows or a_tool not in rows:
        return {**rec, "status": f"not scorable (delivered={delivered}, scored={sorted(rows)})"}
    return {**rec, "status": "ok", "delivered": delivered,
            "A_ari": float(rows[a_tool]["ARI"]), "C_ari": float(rows["consensus"]["ARI"]),
            "A_nmi": float(rows[a_tool]["NMI"]), "C_nmi": float(rows["consensus"]["NMI"]),
            "columns": {t: round(float(r["ARI"]), 4) for t, r in rows.items()}}


def main(argv=None) -> int:
    root = Path((argv or sys.argv[1:])[0])
    recs = [section(root, k) for k in SECTIONS]
    ok = [r for r in recs if r["status"] == "ok"]
    diffs = [r["C_ari"] - r["A_ari"] for r in ok]
    n = len(ok)
    wins = sum(d > TIE for d in diffs)
    losses = sum(d < -TIE for d in diffs)
    mean_gain = statistics.mean(diffs) if diffs else None
    crit = {
        "4_sample": {"n_finished": n, "required": MIN_SECTIONS, "passed": n >= MIN_SECTIONS},
        "1_mean_gain": {"gain": None if mean_gain is None else round(mean_gain, 4), "required": MEAN_GAIN,
                        "passed": mean_gain is not None and mean_gain >= MEAN_GAIN},
        "2_wins_vs_losses": {"wins": wins, "losses": losses, "ties": n - wins - losses, "passed": n > 0 and wins >= losses},
        "3_no_disaster": {"worst": None if not diffs else round(min(diffs), 4), "limit": -WORST,
                          "passed": bool(diffs) and min(diffs) >= -WORST},
    }
    verdict = "ADOPT" if all(c["passed"] for c in crit.values()) else "REJECT"
    out = {"prereg": "docs/tier2/prereg/sdd_nonvisium_delivery_20260929.md", "sections": recs, "criteria": crit,
           "descriptive": {"mean_A_ari": round(statistics.mean(r["A_ari"] for r in ok), 4) if ok else None,
                           "mean_C_ari": round(statistics.mean(r["C_ari"] for r in ok), 4) if ok else None,
                           "mean_nmi_gain": round(statistics.mean(r["C_nmi"] - r["A_nmi"] for r in ok), 4) if ok else None},
           "VERDICT": verdict}
    (root / "verdict.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"| section | delivered (A) | A ARI | consensus (C) ARI | C - A |")
    print("|---|---|---:|---:|---:|")
    for r in recs:
        if r["status"] == "ok":
            print(f"| {r['section']} | {r['delivered']} | {r['A_ari']:.4f} | {r['C_ari']:.4f} | {r['C_ari'] - r['A_ari']:+.4f} |")
        else:
            print(f"| {r['section']} | {r['status']} | | | |")
    print(json.dumps(crit, indent=1))
    print("VERDICT:", verdict)
    return 0


if __name__ == "__main__":
    sys.exit(main())
