"""Where the agent lands on each benchmark's own leaderboard (descriptive; every rule was fixed before this).

For each headline metric the agent is compared with every published method pairwise, on the datasets both have:
its rank = 1 + the number of published methods that beat it there. Also reported: the best published method, the
median published method, and the share of the headroom between the best single method and the per-dataset oracle
(the best published method on each dataset) that the agent captures. Nothing here selects anything.
"""
import json
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def position(name, agent: dict, table: pd.DataFrame, higher=True, note=""):
    """agent: {dataset: value}; table: datasets x methods (published). Pairwise rank on shared datasets."""
    table = table.loc[[d for d in table.index if d in agent]]
    sign = 1 if higher else -1
    beats, rows = 0, []
    for m in table.columns:
        ds = [d for d in table.index if pd.notna(table.loc[d, m]) and pd.notna(agent.get(d))]
        if not ds:
            continue
        a = statistics.mean(agent[d] for d in ds)
        p = float(table.loc[ds, m].mean())
        rows.append((m, p, a, len(ds)))
        beats += sign * (p - a) > 0
    means = pd.Series({m: p for m, p, _, _ in rows})
    best = means.idxmax() if higher else means.idxmin()
    ds_all = [d for d in table.index if pd.notna(agent.get(d))]
    agent_mean = statistics.mean(agent[d] for d in ds_all)
    best_on = float(table.loc[ds_all, best].mean())
    oracle = float((table.loc[ds_all].max(axis=1) if higher else table.loc[ds_all].min(axis=1)).mean())
    headroom = sign * (oracle - best_on)
    captured = (sign * (agent_mean - best_on) / headroom) if headroom > 1e-12 else float("nan")
    median = float(np.median(list(means.values)))
    return {"metric": name, "n_datasets": len(ds_all), "n_methods": len(rows), "agent": agent_mean,
            "rank": beats + 1, "best_method": best, "best_value": best_on, "median_method_value": median,
            "gain_over_median": sign * (agent_mean - median), "oracle": oracle, "headroom_captured": captured,
            "note": note}


def svg():
    j = json.loads((ROOT / "outputs/full_20260923_o2_svg_ensemble.json").read_text())
    norm = lambda s: str(s).strip().lower().replace(".", "_")
    out = []
    for metric, sheet, i in (("SVG Kendall (R3)", "Table S1", 0), ("SVG auPRC (R3)", "Table S2", 1)):
        t = pd.read_excel(ROOT / "data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx", sheet_name=sheet, header=None)
        datasets = [norm(c) for c in t.iloc[1, 1:]]
        rows = t.iloc[2:, :].dropna(subset=[0])
        table = pd.DataFrame({str(r[0]).strip(): pd.to_numeric(r[1:], errors="coerce").to_numpy() for _, r in rows.iterrows()},
                             index=datasets)
        agent = {norm(k.replace("svg_", "", 1)): v[i] for k, v in j["r3"].items()}
        out.append(position(metric, agent, table, True))
    return out


def deconv():
    base = ROOT / "data/functions/deconv/baseline/SpatialBenchmarking_Figure4"
    methods = ["RCTD", "Cell2location", "Tangram", "Seurat", "Stereoscope", "SPOTlight", "SpatialDWLS", "DestVI", "STRIDE", "DSTG"]
    ens = json.loads((ROOT / "outputs/full_20260923_o1_ensemble.json").read_text())
    l2 = {k.replace("deconv_sb_dataset", ""): v["l2"] for k, v in ens.items() if not v.get("l2", {}).get("missing")}
    dwls = {}
    for f in (ROOT / "outputs/full_20260923_deconv_spatialdwls_sb/deconvolution").glob("*/score.json"):
        s = json.loads(f.read_text())
        if s.get("score_status") == "SCORED":
            dwls[f.parent.name.replace("deconv_sb_dataset", "")] = {m["metric"]: m["agent_value"] for m in s["metrics"]}
    out = []
    for metric, fname, higher in (("PCC", "PCC.csv", True), ("JSD", "JS.csv", False)):
        table = pd.read_csv(base / fname).groupby("dataset")[methods].mean()
        table.index = table.index.astype(str)
        out.append(position(f"Deconvolution {metric} (L2, adopted post hoc)", {k: v.get(metric) for k, v in l2.items()},
                            table, higher))
        out.append(position(f"Deconvolution {metric} (SpatialDWLS, preregistered)", {k: v.get(metric) for k, v in dwls.items()},
                            table, higher))
    return out


def sdd():
    ari = pd.read_excel(ROOT / "data/benchmarks/benchmarkst/metrics/BenchmarkST_ALL_metrics_clean.xlsx", sheet_name="ARI")
    ari = ari.rename(columns={ari.columns[0]: "slice"}).set_index("slice")
    table = ari[[str(s).startswith("DLPFC") for s in ari.index]].copy()
    table.index = [str(s).replace("DLPFC", "") for s in table.index]
    out = []
    dep = ROOT / "outputs/sdd_deployed_path_20260927/results.json"   # the v4b plan as the agent runs it (ladder)
    if dep.exists():
        per = {s: r["consensus_domains"]["ari"] for s, r in json.loads(dep.read_text()).items()}
        if len(per) == 12:
            out.append(position("SDD ARI (deployed path, post hoc)", per, table.apply(pd.to_numeric, errors="coerce"), True))
    for tag, label in (("v4b", "SDD ARI (v4b, post hoc, GraphST aligned to BenchmarkST)"), ("v4", "SDD ARI (v4, post hoc)"),
                       ("v3", "SDD ARI (v3, preregistered)")):
        f = ROOT / f"outputs/o3b_sdd_consensus_{tag}.json"
        if f.exists():
            out.append(position(label, json.loads(f.read_text())["s4plus_donor"], table.apply(pd.to_numeric, errors="coerce"), True))
    return out


def celltype():
    runs = json.loads((ROOT / "outputs/celltype_member_scores_20260925.json").read_text())
    fstage = next(v for k, v in runs.items() if "full_20260923" in k)
    table = pd.DataFrame({"STAMapper": [0.863], "scANVI": [0.726], "RCTD": [0.673]}, index=["hypothalamus"])   # Fig. 4a
    return [position("Cell type accuracy (F-stage run)", {"hypothalamus": fstage["delivered"]["accuracy"]}, table, True,
                     note="single dataset; only 3 methods are printed on Fig. 4a")]


def main():
    rows = svg() + celltype() + deconv() + sdd()
    f = lambda v: f"{v:+.4f}" if isinstance(v, float) and not np.isnan(v) else "—"
    lines = ["| 指标 | 数据集 | 已发表方法数 | 智能体 | 名次 | 最佳已发表方法（同批数据集） | 中位方法 | 比中位高 | 逐数据集最优上限 | 拿到的上限空间 |",
             "|---|---:|---:|---:|---:|---|---:|---:|---:|---:|"]
    for r in rows:
        cap = "—" if np.isnan(r["headroom_captured"]) else f"{100 * r['headroom_captured']:.0f}%"
        lines.append(f"| {r['metric']} | {r['n_datasets']} | {r['n_methods']} | {r['agent']:.4f} | {r['rank']} / {r['n_methods'] + 1} | "
                     f"{r['best_method']} {r['best_value']:.4f} | {r['median_method_value']:.4f} | {f(r['gain_over_median'])} | "
                     f"{r['oracle']:.4f} | {cap} |")
    print("\n".join(lines))
    (ROOT / "outputs/leaderboard_position_20260925.json").write_text(json.dumps(rows, indent=1, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
