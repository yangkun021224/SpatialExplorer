"""E1 Result-4 + E4 selection — REPRODUCIBLE computation (was previously computed inline; this commits it).

Two leakage-free, GT-scored quantities:
 1. AGENT-POOL COVERAGE per suite: restricting to the agent's candidate pool {graphst,stagate,banksy,spagcn}
    that is PRESENT in each suite, how close does the pool's per-dataset oracle get to the FULL oracle?
    (the "captures ~90% of the oracle" claim + the per-suite gap + which top method is missing).
 2. RUN19 PLATFORM-ADAPTIVE PICKS: the agent's actual blind SDD pick per run19 dataset, grouped by platform
    (the "graphst for Visium / banksy for imaging" claim — with HONEST counts, not the wrong "15/15").

Usage: PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/evolution/E1_agent_pool_coverage.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so crosssuite_toolbox imports without extra PYTHONPATH
from crosssuite_toolbox import matrix_from_benchmarkst, matrix_from_istbench, matrix_from_nar2025  # noqa: E402

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
OUT = REPO / "outputs/evolution_campaign/E1_evolution"
AGENT_POOL = {"graphst", "stagate", "banksy", "spagcn"}


def pool_coverage(name: str, M: pd.DataFrame) -> dict:
    M = M.dropna(axis=1, how="all").dropna(axis=0, how="all")
    present = [c for c in M.columns if str(c).lower() in AGENT_POOL]
    if not present:
        return {"suite": name, "agent_pool_present": [], "note": "no agent-pool method in this suite"}
    pool_oracle = M[present].max(axis=1)          # best the agent COULD do within its pool, per dataset
    full_oracle = M.max(axis=1)                   # best of all methods, per dataset
    # "hit" = the agent-pool's best method on a dataset IS the dataset's global-best method
    hits = int((M[present].max(axis=1).round(6) >= M.max(axis=1).round(6)).sum())
    n = len(M)
    pool_mean = float(pool_oracle.mean())
    full_mean = float(full_oracle.mean())
    # which single method, if added, would most reduce the remaining gap (largest summed shortfall)
    missing = [c for c in M.columns if str(c).lower() not in AGENT_POOL]
    gap_by_method = {m: float((M[m] - pool_oracle).clip(lower=0).sum()) for m in missing}
    top_missing = max(gap_by_method, key=lambda k: gap_by_method[k]) if gap_by_method else None
    return {"suite": name, "n_datasets": n, "agent_pool_present": present,
            "hits": hits, "hit_rate": round(hits / n, 3),
            "pool_oracle_mean": round(pool_mean, 4), "full_oracle_mean": round(full_mean, 4),
            "gap": round(full_mean - pool_mean, 4),
            "coverage_pct": round(100 * pool_mean / full_mean, 1),
            "top_missing_by_impact": top_missing}


def run19_picks() -> dict:
    rows = []
    for d in sorted((REPO / "outputs/final_19_benchmark").glob("*/")):
        f = d / "csv" / "sdd_metric_scores.csv"
        if not f.exists():
            continue
        tool = str(pd.read_csv(f).iloc[0]["tool"]).lower()
        k = d.name
        if "dlpfc" in k or "visium" in k:
            plat = "Visium"
        elif "merfish" in k:
            plat = "MERFISH"
        elif "starmap" in k:
            plat = "STARmap"
        elif "mosta" in k:
            plat = "Stereo-seq"
        elif "her2st" in k or "ipmn" in k:
            plat = "Visium"  # her2st = Visium ST, ipmn = Visium
        elif "seqfish" in k:
            plat = "seqFISH"
        else:
            plat = "other"
        rows.append({"dataset": k, "pick": tool, "platform": plat})
    df = pd.DataFrame(rows)
    by_plat = {p: df[df.platform == p]["pick"].value_counts().to_dict() for p in sorted(df.platform.unique())}
    dlpfc_graphst = int(((df.dataset.str.contains("dlpfc")) & (df.pick == "graphst")).sum())
    dlpfc_total = int(df.dataset.str.contains("dlpfc").sum())
    visium_graphst = int(((df.platform == "Visium") & (df.pick == "graphst")).sum())
    visium_total = int((df.platform == "Visium").sum())
    imaging = df[df.platform.isin(["MERFISH", "STARmap"])]
    imaging_banksy = int((imaging.pick == "banksy").sum())
    return {"n_scored": len(df), "graphst_total": int((df.pick == "graphst").sum()),
            "banksy_total": int((df.pick == "banksy").sum()),
            "graphst_on_DLPFC": f"{dlpfc_graphst}/{dlpfc_total}",
            "graphst_on_Visium": f"{visium_graphst}/{visium_total}",
            "banksy_on_imaging": f"{imaging_banksy}/{len(imaging)}",
            "by_platform": by_plat, "picks": rows}


def main() -> None:
    cov = [pool_coverage(n, fn()) for n, fn in
           [("iSTBench", matrix_from_istbench), ("BenchmarkST", matrix_from_benchmarkst),
            ("NAR2025", matrix_from_nar2025)]]
    r19 = run19_picks()
    out = {"agent_pool_coverage": cov, "run19_platform_adaptive_picks": r19}
    (OUT / "agent_pool_coverage.json").write_text(json.dumps(out, indent=2))
    print("=== AGENT-POOL COVERAGE (pool = graphst/stagate/banksy/spagcn, present subset) ===")
    for c in cov:
        if c.get("agent_pool_present"):
            print(f"  {c['suite']:12s} present={c['agent_pool_present']} | hit {c['hits']}/{c['n_datasets']} "
                  f"({c['hit_rate']}) | pool {c['pool_oracle_mean']} vs oracle {c['full_oracle_mean']} "
                  f"= {c['coverage_pct']}% | gap {c['gap']} | top-missing {c['top_missing_by_impact']}")
    print("\n=== RUN19 PLATFORM-ADAPTIVE PICKS ===")
    print(f"  graphst total {r19['graphst_total']}/{r19['n_scored']} | banksy {r19['banksy_total']}/{r19['n_scored']}")
    print(f"  graphst on DLPFC {r19['graphst_on_DLPFC']} | on Visium {r19['graphst_on_Visium']} "
          f"| banksy on imaging {r19['banksy_on_imaging']}")
    for p, v in r19["by_platform"].items():
        print(f"    {p:12s} {v}")
    print(f"\nwrote {OUT/'agent_pool_coverage.json'}")


if __name__ == "__main__":
    main()
