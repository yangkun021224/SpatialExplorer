"""Blind selection audit: does the agent, choosing a tool without the evaluated dataset's answers, pick the right one?

For each benchmark with several tools and several datasets, a leave-one-out loop (datasets for SVG and
deconvolution, donors for DLPFC) picks the single tool with the best mean score on the OTHER datasets and runs it
on the held-out one. Reported per metric:
  * which tool the blind choice lands on, and how often it is the paper's best single method;
  * the held-out score of that blind choice against the paper's best method on the same datasets (reproduce?);
  * regret against choosing, with the answers in hand, the best tool of the pool on each dataset.
Read-only over per-tool outputs that already exist; descriptive, it selects nothing for the headline.
"""
import json
import statistics
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PAPER_NAME = {"sparkx": "SPARK-X", "moran_i": "Moran's I", "spanve": "Spanve", "scgco": "scGCO",
              "cell2location": "Cell2location", "spatialdwls": "SpatialDWLS", "rctd": "RCTD", "stride": "STRIDE",
              "tangram": "Tangram", "graphst": "GraphST", "stagate": "STAGATE", "sedr": "SEDR", "spagcn": "SpaGCN",
              "deepst": "DeepST", "banksy": "BANKSY", "novae": "Novae", "cellcharter": "CellCharter", "bass_bst": "BASS",
              "graphst_bst": "GraphST"}


def audit(name, scores: dict, folds: dict, paper: dict, paper_best: str, higher=True, paper_all: dict | None = None):
    """scores: {dataset: {tool: value}}; folds: {held-out unit: (train datasets, test datasets)};
    paper: {dataset: paper-best value}. Tools are compared on the training datasets where every tool has a
    result (common support), so a tool that failed on the hard datasets does not gain from their absence."""
    sign = 1 if higher else -1
    tools = sorted({t for v in scores.values() for t in v})
    picks, blind, paper_v, oracle, test_total, sel_only = {}, [], [], [], 0, []
    for unit, (train, test) in folds.items():
        common = [d for d in train if all(t in scores[d] for t in tools)]
        means = {t: statistics.mean(scores[d][t] for d in common) for t in tools}
        test_total += len([d for d in test if d in paper])
        pick = max(means, key=lambda t: sign * means[t])
        picks[unit] = pick
        for d in test:
            if pick in scores[d] and d in paper:
                blind.append(scores[d][pick])
                paper_v.append(paper[d])
                # selection only: the paper's own number for the chosen method on this dataset (None if not benchmarked)
                pv_pick = (paper_all or {}).get(d, {}).get(PAPER_NAME.get(pick, pick))
                sel_only.append(None if pv_pick is None or pv_pick != pv_pick else sign * (pv_pick - paper[d]))
                oracle.append(max(scores[d].values()) if higher else min(scores[d].values()))
    counts = pd.Series(list(picks.values())).value_counts().to_dict()
    agree = sum(PAPER_NAME.get(p, p) == paper_best for p in picks.values())
    b, pv, o = statistics.mean(blind), statistics.mean(paper_v), statistics.mean(oracle)
    diff = sign * (b - pv)
    verdict = "exceeds" if diff >= 0.005 else "reaches" if diff >= -0.01 else "below"
    so = [x for x in sel_only if x is not None]
    return {"selection_only_diff": statistics.mean(so) if so else None, "selection_only_n": len(so),
            "metric": name, "units": len(folds), "n_scored": len(blind), "n_test": test_total, "pool": tools, "picks": counts,
            "agrees_with_paper_best": f"{agree}/{len(picks)}", "paper_best": paper_best, "blind_top1": b,
            "paper_best_value": pv, "diff": diff, "verdict": verdict, "regret_vs_hindsight": sign * (o - b)}


def svg():
    d = json.loads((ROOT / "outputs/o2_svg_singles.json").read_text())
    pool, single = d["complete_tools"], d["single"]
    norm = lambda s: str(s).strip().lower().replace(".", "_")
    out = []
    for metric, sheet, i in (("SVG Kendall", "Table S1", 0), ("SVG auPRC", "Table S2", 1)):
        t = pd.read_excel(ROOT / "data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx", sheet_name=sheet, header=None)
        cols = [norm(c) for c in t.iloc[1, 1:]]
        spx = t.iloc[2:, :].dropna(subset=[0])
        spx = spx[spx[0].astype(str).str.strip() == "SPARK-X"].iloc[0, 1:]
        paper_by_key = dict(zip(cols, pd.to_numeric(spx, errors="coerce")))
        allm = t.iloc[2:, :].dropna(subset=[0])
        by_method = {str(r[0]).strip(): dict(zip(cols, pd.to_numeric(r[1:], errors="coerce"))) for _, r in allm.iterrows()}
        scores = {ds: {tl: v[i] for tl, v in single[ds].items() if tl in pool} for ds in single}
        paper = {ds: paper_by_key.get(norm(ds.replace("svg_", "", 1))) for ds in single}
        paper = {k: v for k, v in paper.items() if v is not None and pd.notna(v)}
        folds = {ds: ([x for x in single if x != ds], [ds]) for ds in single}
        paper_all = {ds: {m: v.get(norm(ds.replace("svg_", "", 1))) for m, v in by_method.items()} for ds in single}
        out.append(audit(metric, scores, folds, paper, "SPARK-X", True, paper_all))
    return out


def deconv():
    ens = json.loads((ROOT / "outputs/full_20260923_o1_ensemble.json").read_text())
    base = ROOT / "data/functions/deconv/baseline/SpatialBenchmarking_Figure4"
    out = []
    for metric, fname, method, higher in (("PCC", "PCC.csv", "Cell2location", True), ("JSD", "JS.csv", "SpatialDWLS", False)):
        full = pd.read_csv(base / fname).groupby("dataset").mean(numeric_only=True)
        full.index = full.index.astype(str)
        per = full[method]
        paper_by = {str(k): float(v) for k, v in per.items()}
        scores = {}
        for ds, v in ens.items():
            vals = {t: s[metric] for t, s in (v.get("scores") or {}).items()   # real tools only, no derived picks
                    if t not in ("ensemble", "medoid_pick") and isinstance(s.get(metric), (int, float)) and s[metric] == s[metric]}
            if vals:
                scores[ds] = vals
        paper = {ds: paper_by[ds.replace("deconv_sb_dataset", "")] for ds in scores if ds.replace("deconv_sb_dataset", "") in paper_by}
        folds = {ds: ([x for x in scores if x != ds], [ds]) for ds in scores}
        paper_all = {ds: full.loc[ds.replace("deconv_sb_dataset", "")].to_dict() for ds in scores
                     if ds.replace("deconv_sb_dataset", "") in full.index}
        out.append(audit(f"Deconvolution {metric}", scores, folds, paper, method, higher, paper_all))
    return out


def sdd():
    u = json.loads((ROOT / "outputs/o3b_sdd_consensus_v3u.json").read_text())["restart_ari"]
    a = json.loads((ROOT / "outputs/o3b_sdd_consensus_v3a.json").read_text())["restart_ari"]
    ra = {t: v for t, v in u.items() if t != "bass"}
    ra["bass_bst"] = a["bass_bst"]
    pools = [("SDD ARI (single run of the chosen tool)", ra)]
    b = ROOT / "outputs/o3b_sdd_consensus_v4b.json"   # GraphST aligned to BenchmarkST's script (correction 2)
    if b.exists():
        rb = {t: v for t, v in ra.items() if t != "graphst"}
        rb["graphst_bst"] = json.loads(b.read_text())["restart_ari"]["graphst_bst"]
        pools = [("SDD ARI (single run, GraphST aligned to BenchmarkST; deployed)", rb),
                 ("SDD ARI (single run, GraphST before alignment)", ra)]
    slices = sorted(next(iter(ra.values())))
    ari = pd.read_excel(ROOT / "data/benchmarks/benchmarkst/metrics/BenchmarkST_ALL_metrics_clean.xlsx", sheet_name="ARI")
    ari = ari.rename(columns={ari.columns[0]: "slice"}).set_index("slice")
    paper = {s: float(ari.loc[f"DLPFC{s}", "GraphST"]) for s in slices}
    paper_all = {s: {m: float(ari.loc[f"DLPFC{s}", m]) for m in ari.columns} for s in slices}
    donor = lambda s: "Br5292" if s < "151600" else "Br5595" if s < "151673" else "Br8100"
    folds = {dn: ([s for s in slices if donor(s) != dn], [s for s in slices if donor(s) == dn])
             for dn in ("Br5292", "Br5595", "Br8100")}
    return [audit(name, {s: {t: pool[t][s] for t in pool} for s in slices}, folds, paper, "GraphST", True, paper_all)
            for name, pool in pools]


def main():
    rows = svg() + deconv() + sdd()
    lines = ["| 指标 | 盲选轮数 | 候选工具 | 盲选选中 | 与论文最佳一致 | 留出数据有结果 | 盲选工具在留出数据上 | 论文最佳（同批） | 差 | 判定 | 只看选择（取论文自己的数） | 对比看答案挑最佳的损失 |",
             "|---|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|"]
    zh = {"exceeds": "**超过**", "reaches": "达到", "below": "未达到"}
    for r in rows:
        picks = "、".join(f"{PAPER_NAME.get(t, t)} {n}" for t, n in r["picks"].items())
        lines.append(f"| {r['metric']} | {r['units']} | {len(r['pool'])} | {picks} | {r['agrees_with_paper_best']} | "
                     f"{r['n_scored']}/{r['n_test']} | {r['blind_top1']:.4f} | {r['paper_best']} {r['paper_best_value']:.4f} | {r['diff']:+.4f} | "
                     f"{zh[r['verdict']]} | {('%+.4f' % r['selection_only_diff']) if r['selection_only_diff'] is not None else '—'} | "
                     f"{r['regret_vs_hindsight']:.4f} |")
    print("\n".join(lines))
    (ROOT / "outputs/blind_selection_audit_20260926.json").write_text(json.dumps(rows, indent=1, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
