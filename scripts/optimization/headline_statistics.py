"""Paired statistics for the headline rows (descriptive; computed after every rule was fixed and scored).

For each row: per-dataset differences agent - paper best single method on the datasets both have, the mean
difference with a 95% bootstrap interval over datasets, wins / ties / losses, a two-sided sign test and a
Wilcoxon signed-rank test. Nothing here selects anything; it only describes how stable each verdict is.
"""
import json
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, wilcoxon

ROOT = Path(__file__).resolve().parents[2]
TIE = 1e-4     # differences smaller than this are float noise (running the paper's own method)


def paired(name, ours: dict, paper: dict, higher=True, seed=0):
    keys = sorted(k for k in ours if k in paper and pd.notna(ours[k]) and pd.notna(paper[k]))
    d = np.array([(ours[k] - paper[k]) if higher else (paper[k] - ours[k]) for k in keys], dtype=float)
    rng = np.random.default_rng(seed)
    boot = rng.choice(d, size=(10000, len(d)), replace=True).mean(axis=1)
    wins, losses = int((d > TIE).sum()), int((d < -TIE).sum())
    ties = len(d) - wins - losses
    sign_p = binomtest(wins, wins + losses).pvalue if wins + losses else float("nan")
    nz = d[np.abs(d) > TIE]
    wil_p = wilcoxon(nz).pvalue if len(nz) >= 6 else float("nan")
    return {"row": name, "n": len(d), "agent_mean": statistics.mean(ours[k] for k in keys),
            "paper_mean": statistics.mean(paper[k] for k in keys), "mean_diff": float(d.mean()),
            "ci95": [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))],
            "wins": wins, "ties": ties, "losses": losses, "sign_p": float(sign_p), "wilcoxon_p": float(wil_p),
            "diffs": {k: float(v) for k, v in zip(keys, d)}}   # per dataset, agent - paper (sign: larger = better)


def svg_rows():
    j = json.loads((ROOT / "outputs/full_20260923_o2_svg_ensemble.json").read_text())
    t1 = pd.read_excel(ROOT / "data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx", sheet_name="Table S1", header=None)
    t2 = pd.read_excel(ROOT / "data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx", sheet_name="Table S2", header=None)
    norm = lambda s: str(s).strip().lower().replace(".", "_")
    out = []
    for metric, t, i in (("Kendall", t1, 0), ("auPRC", t2, 1)):
        datasets = [norm(c) for c in t.iloc[1, 1:]]          # header row: datasets; each later row: one method
        spx = t.iloc[2:, :].dropna(subset=[0])
        spx = spx[spx[0].astype(str).str.strip() == "SPARK-X"].iloc[0, 1:]
        paper = dict(zip(datasets, pd.to_numeric(spx, errors="coerce")))
        ours = {norm(k.replace("svg_", "", 1)): v[i] for k, v in j["r3"].items()}
        out.append(paired(f"SVG {metric}: R3 vs SPARK-X", ours, paper))
    return out


def deconv_rows():
    base = ROOT / "data/functions/deconv/baseline/SpatialBenchmarking_Figure4"
    ours = {}
    for f in (ROOT / "outputs/full_20260923_deconv_spatialdwls_sb/deconvolution").glob("*/score.json"):
        s = json.loads(f.read_text())
        if s.get("score_status") == "SCORED":
            ours[f.parent.name.replace("deconv_sb_dataset", "")] = {m["metric"]: m["agent_value"] for m in s["metrics"]}
    out = []
    for metric, fname, method, higher in (("PCC", "PCC.csv", "Cell2location", True), ("JSD", "JS.csv", "SpatialDWLS", False)):
        per = pd.read_csv(base / fname).groupby("dataset")[method].mean()
        paper = {str(k): v for k, v in per.items()}
        out.append(paired(f"Deconvolution {metric}: SpatialDWLS (preregistered default) vs {method}",
                          {k: v.get(metric) for k, v in ours.items()}, paper, higher))
    # O1 L2 (RCTD + SpatialDWLS, leave-one-dataset-out), adopted by the user after the results on 2026-09-25
    ens = ROOT / "outputs/full_20260923_o1_ensemble.json"
    if ens.exists():
        l2 = {k.replace("deconv_sb_dataset", ""): v["l2"] for k, v in json.loads(ens.read_text()).items()
              if not v.get("l2", {}).get("missing")}
        for metric, fname, method, higher in (("PCC", "PCC.csv", "Cell2location", True), ("JSD", "JS.csv", "SpatialDWLS", False)):
            per = pd.read_csv(base / fname).groupby("dataset")[method].mean()
            paper = {str(k): v for k, v in per.items()}
            out.append(paired(f"Deconvolution {metric}: L2 ensemble (adopted post hoc) vs {method}",
                              {k: v.get(metric) for k, v in l2.items()}, paper, higher))
    return out


def sdd_rows():
    j = json.loads((ROOT / "outputs/o3b_sdd_consensus.json").read_text())
    ari = pd.read_excel(ROOT / "data/benchmarks/benchmarkst/metrics/BenchmarkST_ALL_metrics_clean.xlsx", sheet_name="ARI")
    ari = ari.rename(columns={ari.columns[0]: "slice"}).set_index("slice")
    paper = {s.replace("DLPFC", ""): v for s, v in ari["GraphST"].items() if str(s).startswith("DLPFC")}
    rows = [paired("SDD ARI: v2 (S4+ leave-one-donor-out) vs GraphST", j["s4plus_donor"], paper)]
    v3 = ROOT / "outputs/o3b_sdd_consensus_v3.json"   # prereg sdd_v3_deploy_pool_20260925 (09-25 deploy pool)
    if v3.exists():
        rows.append(paired("SDD ARI: v3 (S4+ leave-one-donor-out, 09-25 deploy pool) vs GraphST",
                           json.loads(v3.read_text())["s4plus_donor"], paper))
    v4 = ROOT / "outputs/o3b_sdd_consensus_v4.json"   # user-authorised post hoc rule (k = 1)
    if v4.exists():
        rows.append(paired("SDD ARI: v4 (post hoc, best single tool, smoothed) vs GraphST",
                           json.loads(v4.read_text())["s4plus_donor"], paper))
    v4b = ROOT / "outputs/o3b_sdd_consensus_v4b.json"   # v4 with GraphST under BenchmarkST's script (correction 2)
    if v4b.exists():
        rows.append(paired("SDD ARI: v4b (v4 rule, GraphST aligned to BenchmarkST's script) vs GraphST",
                           json.loads(v4b.read_text())["s4plus_donor"], paper))
    dep = ROOT / "outputs/sdd_deployed_path_20260927/results.json"   # the v4b plan as the agent runs it (ladder)
    if dep.exists():
        per = {s: r["consensus_domains"]["ari"] for s, r in json.loads(dep.read_text()).items()}
        if len(per) == 12:
            rows.append(paired("SDD ARI: deployed path (v4b plan as the agent runs it: ladder K-1/K/K+1, consensus, "
                               "smoothed) vs GraphST", per, paper))
    return rows


def main():
    rows = svg_rows() + deconv_rows() + sdd_rows()
    lines = ["| 比较 | n | 智能体 | 论文 | 平均差（智能体 − 论文，越大越好） | 95% 自助法区间 | 胜 / 平 / 负 | 符号检验 p | Wilcoxon p |",
             "|---|---:|---:|---:|---:|---|---|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['row']} | {r['n']} | {r['agent_mean']:.4f} | {r['paper_mean']:.4f} | {r['mean_diff']:+.4f} | "
                     f"[{r['ci95'][0]:+.4f}, {r['ci95'][1]:+.4f}] | {r['wins']} / {r['ties']} / {r['losses']} | "
                     f"{r['sign_p']:.2g} | {r['wilcoxon_p']:.2g} |")
    print("\n".join(lines))
    (ROOT / "outputs/headline_statistics_20260924.json").write_text(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
