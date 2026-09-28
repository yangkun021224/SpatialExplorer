#!/usr/bin/env python3
"""Main result table: the agent vs each paper's best single method (prereg headline_table_20260923).

"Best single method" = the one method with the best mean, over the benchmark's datasets, of the
paper's own per-dataset numbers. The agent's value is the mean of what the agent's GT-free
configuration produced on the same datasets. A per-dataset oracle (the paper's best method on
each dataset) is reported as an upper-bound column only.

Usage: python scripts/headline_table.py [--deconv-root DIR] [--svg-root DIR] [--out docs/tier2/headline_table.md]
       [--deconv-json outputs/full_20260923_o1_ensemble.json] [--svg-json outputs/full_20260923_o2_svg_ensemble.json]
       [--sdd-json outputs/o3b_sdd_consensus.json] [--sdd-v3-json outputs/o3b_sdd_consensus_v3.json]
       [--sdd-v4-json outputs/o3b_sdd_consensus_v4.json] [--sdd-v4b-json outputs/o3b_sdd_consensus_v4b.json]
       [--sdd-deployed-json outputs/sdd_deployed_path_20260927/results.json]
The --*-json options take the agent's value from an adopted multi-tool configuration (its leave-one-out version)
instead of the single-tool runs under --*-root.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
TOL = 0.01      # within this below the best single method: "reaches"
MARGIN = 0.005  # at least this above it: "exceeds" (running the paper's own method differs by float noise)


def verdict(agent: float | None, best: float, higher: bool) -> str:
    if agent is None:
        return "no result"
    gap = (agent - best) if higher else (best - agent)
    if gap >= MARGIN:
        return "exceeds"
    return "reaches" if gap >= -TOL else "below"


def _scores(root: Path, function: str) -> dict[str, dict[str, float]]:
    out = {}
    for f in (root / function).glob("*/score.json"):
        s = json.loads(f.read_text(encoding="utf-8"))
        if s.get("score_status") != "SCORED":
            continue
        out[f.parent.name] = {m["metric"]: m["agent_value"] for m in s.get("metrics") or []
                              if isinstance(m.get("agent_value"), (int, float))}
    return out


def _deconv_from_json(path: Path, rule: str = "l1") -> dict[str, dict[str, float]]:
    """O1 leave-one-dataset-out ensemble per dataset (rule l1, or l2 = adopted by the user after the results on
    2026-09-25, prereg deconv_ensemble); missing datasets stay missing."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: {m: v[rule][m] for m in ("PCC", "JSD") if isinstance(v.get(rule, {}).get(m), (int, float))}
            for k, v in data.items() if not v.get(rule, {}).get("missing")}


def _svg_from_json(path: Path) -> dict[str, dict[str, float]]:
    """O2 headline rule (R3 platform-aware leave-one-dataset-out rank merge; R2 in older files): {dataset: [Kendall, auPRC]}."""
    data = json.loads(path.read_text(encoding="utf-8"))
    res = data.get("r3", data["r2"])
    return {k: {"Kendall": v[0], "auPRC": v[1]} for k, v in res.items()}


def deconv_rows(root: Path, override: dict | None = None, label: str = "") -> list[dict]:
    base = REPO / "data/functions/deconv/baseline/SpatialBenchmarking_Figure4"
    methods = ["RCTD", "Cell2location", "Tangram", "Seurat", "Stereoscope", "SPOTlight", "SpatialDWLS",
               "DestVI", "STRIDE", "DSTG"]
    ours = {k.replace("deconv_sb_dataset", ""): v for k, v in (override or _scores(root, "deconvolution")).items()}
    rows = []
    for metric, fname, higher in (("PCC", "PCC.csv", True), ("JSD", "JS.csv", False)):
        per_ds = pd.read_csv(base / fname).groupby("dataset")[methods].mean()
        per_ds.index = per_ds.index.astype(str)
        means = per_ds.mean()
        best = means.idxmax() if higher else means.idxmin()
        ds = [d for d in per_ds.index if d in ours and metric in ours[d]]
        agent = statistics.mean(ours[d][metric] for d in ds) if ds else None
        best_on_same = per_ds.loc[ds, best].mean() if ds else means[best]
        oracle = (per_ds.loc[ds].max(axis=1) if higher else per_ds.loc[ds].min(axis=1)).mean() if ds else None
        wins = sum((ours[d][metric] > per_ds.loc[d, best]) if higher else (ours[d][metric] < per_ds.loc[d, best])
                   for d in ds)
        rows.append({"function": "deconvolution", "metric": metric + label, "higher": higher, "n": len(ds), "of": len(per_ds),
                     "best_method": best, "best_value": best_on_same, "agent": agent, "oracle": oracle,
                     "wins": wins, "verdict": verdict(agent, best_on_same, higher)})
    return rows


def svg_rows(root: Path, override: dict | None = None) -> list[dict]:
    xlsx = REPO / "data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx"
    norm = lambda name: re.sub(r"[.]", "_", name.lower())   # paper "e9.1" vs ours "e9_1"
    ours = {norm(re.sub(r"^svg_", "", k)): v for k, v in (override or _scores(root, "spatial_variable_genes")).items()}
    rows = []
    for metric, sheet in (("Kendall", "Table S1"), ("auPRC", "Table S2")):
        t = pd.read_excel(xlsx, sheet_name=sheet, header=None)
        header = [str(c) for c in t.iloc[1, 1:]]
        table = t.iloc[2:, :].dropna(subset=[0])
        per_ds = pd.DataFrame({str(r[0]).strip(): pd.to_numeric(r[1:], errors="coerce").to_numpy()
                               for _, r in table.iterrows()}, index=[norm(h) for h in header])
        per_ds = per_ds.dropna(axis=1, how="all")
        means = per_ds.mean()
        best = means.idxmax()
        ds = [d for d in per_ds.index if d in ours and metric in ours[d]]
        agent = statistics.mean(ours[d][metric] for d in ds) if ds else None
        best_on_same = per_ds.loc[ds, best].mean() if ds else means[best]
        oracle = per_ds.loc[ds].max(axis=1).mean() if ds else None
        wins = sum(ours[d][metric] > per_ds.loc[d, best] for d in ds)
        rows.append({"function": "spatial_variable_genes", "metric": metric, "higher": True, "n": len(ds),
                     "of": len(per_ds), "best_method": best, "best_value": best_on_same, "agent": agent,
                     "oracle": oracle, "wins": wins, "verdict": verdict(agent, best_on_same, True)})
    return rows


def celltype_rows(root: Path) -> list[dict]:
    ours = _scores(root, "cell_type_annotation").get("celltype_merfish_hypothalamic_full", {})
    agent = ours.get("Accuracy")
    best = 0.863   # STAMapper paper Fig. 4a: STAMapper 86.3%, scANVI 72.6%, RCTD 67.3% (printed on the figure)
    return [{"function": "cell_type_annotation", "metric": "Accuracy", "higher": True, "n": 1 if agent else 0,
             "of": 1, "best_method": "STAMapper", "best_value": best, "agent": agent, "oracle": best,
             "wins": int(bool(agent and agent > best)), "verdict": verdict(agent, best, True)}]


def celltype_robustness_note(scores_json: Path, best: float = 0.863) -> str | None:
    """Prereg celltype_robustness_20260925: the consensus accuracy of every run whose rebuilt scoring reproduced
    its delivered score (F-stage + identical repeats) and all single members. Descriptive only: the headline row
    stays the preregistered F-stage run whatever this shows."""
    if not scores_json.exists():
        return None
    runs = sorted((r for r in json.loads(scores_json.read_text(encoding="utf-8")).values() if r.get("valid")),
                  key=lambda r: r["run_root"])
    if not runs:
        return None
    cons = [float(r["delivered"]["accuracy"]) for r in runs]
    members = [float(m["accuracy"]) for r in runs for m in r["members"].values()]
    mean_c = statistics.mean(cons)
    n_exceed = sum(c >= best + 0.005 for c in cons)
    held = mean_c >= best + 0.005
    verdict_text = ("均值 ≥ 0.868，\"超过\"在重复运行间稳健" if held
                    else "均值 < 0.868，\"超过\"在重复运行间**不稳健**")
    sd = f" ± {statistics.stdev(members):.4f}" if len(members) > 1 else ""
    return (f"**细胞类型稳健性**（预注册 `celltype_robustness_20260925`；主表行仍取事先登记的 F 阶段运行）：\n"
            f"- {len(cons)} 次 5 成员共识的准确率 {' / '.join(f'{c:.4f}' for c in cons)}，均值 {mean_c:.4f}。\n"
            f"- 其中 {n_exceed} 次单独按主表规则为\"超过\"。{verdict_text}。\n"
            f"- {len(members)} 个单成员（单次运行）：{statistics.mean(members):.4f}{sd}，范围 {min(members):.4f}–{max(members):.4f}。")


def sdd_rows(v2_json: Path | None = None, v3_json: Path | None = None, v4_json: Path | None = None,
             v4b_json: Path | None = None, deployed_json: Path | None = None) -> list[dict]:
    best = 0.557217   # BenchmarkST DLPFC-12 GraphST mean ARI (data/targets/sdd/sdd_target_to_beat.csv)
    agent = 0.4502    # frozen v1 (docs/tier2/SDD_DLPFC12_FINAL.md, truth-K)
    rows = [{"function": "spatial_domain_detection", "metric": "ARI (v1)", "higher": True, "n": 12, "of": 12,
             "best_method": "GraphST", "best_value": best, "agent": agent, "oracle": None, "wins": None,
             "verdict": verdict(agent, best, True)}]
    if v2_json:   # v2: S4+ (refined top-k consensus) leave-one-donor-out on the final pool (prereg sdd_v2, 22:4x item 3)
        per = json.loads(v2_json.read_text(encoding="utf-8"))["s4plus_donor"]
        v2 = statistics.mean(per.values())
        rows.append({"function": "spatial_domain_detection", "metric": "ARI (v2)", "higher": True, "n": len(per),
                     "of": 12, "best_method": "GraphST", "best_value": best, "agent": v2, "oracle": None,
                     "wins": None, "verdict": verdict(v2, best, True)})
    if v3_json:   # v3: S4+ leave-one-donor-out on the 09-25 deploy pool (prereg sdd_v3_deploy_pool_20260925)
        per = json.loads(v3_json.read_text(encoding="utf-8"))["s4plus_donor"]
        v3 = statistics.mean(per.values())
        rows.append({"function": "spatial_domain_detection", "metric": "ARI (v3)", "higher": True, "n": len(per),
                     "of": 12, "best_method": "GraphST", "best_value": best, "agent": v3, "oracle": None,
                     "wins": None, "verdict": verdict(v3, best, True)})
    if v4_json:   # v4: user-authorised post hoc rule (k = 1: best single tool by LODO, restart consensus + smoothing)
        per = json.loads(v4_json.read_text(encoding="utf-8"))["s4plus_donor"]
        v4 = statistics.mean(per.values())
        rows.append({"function": "spatial_domain_detection",
                     "metric": "ARI (v4，事后，GraphST 对齐前)" if v4b_json else "ARI (v4，事后)", "higher": True,
                     "n": len(per), "of": 12, "best_method": "GraphST", "best_value": best, "agent": v4, "oracle": None,
                     "wins": None, "verdict": verdict(v4, best, True)})
    if v4b_json:  # v4b: the v4 rule with GraphST run under BenchmarkST's script (prereg sdd_v3_deploy_pool_20260925,
        # correction 2); fixed in advance to be the row for the deployed agent whichever way it moved
        per = json.loads(v4b_json.read_text(encoding="utf-8"))["s4plus_donor"]
        v4b = statistics.mean(per.values())
        rows.append({"function": "spatial_domain_detection", "metric": "ARI (v4b，事后规则 + GraphST 按基准脚本对齐)",
                     "higher": True, "n": len(per), "of": 12, "best_method": "GraphST", "best_value": best, "agent": v4b,
                     "oracle": None, "wins": None, "verdict": verdict(v4b, best, True)})
    if deployed_json:  # the v4b plan as the agent runs it (ladder K-1/K/K+1, consensus, smoothing); prereg
        # sdd_v3_deploy_pool_20260925, 部署路径评估: fixed in advance to be the SDD headline row either way
        per = {s: r["consensus_domains"]["ari"] for s, r in json.loads(deployed_json.read_text(encoding="utf-8")).items()}
        dep = statistics.mean(per.values())
        rows.append({"function": "spatial_domain_detection", "metric": "ARI（部署路径，事后）", "higher": True,
                     "n": len(per), "of": 12, "best_method": "GraphST", "best_value": best, "agent": dep,
                     "oracle": None, "wins": None, "verdict": verdict(dep, best, True)})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deconv-root", default="outputs/full_20260923")
    ap.add_argument("--svg-root", default="outputs/full_20260923")
    ap.add_argument("--celltype-root", default="outputs/full_20260923")
    ap.add_argument("--deconv-json")
    ap.add_argument("--deconv-rule", default="l1", choices=["l1", "l2"])
    ap.add_argument("--svg-json")
    ap.add_argument("--sdd-json")
    ap.add_argument("--sdd-v3-json")
    ap.add_argument("--sdd-v4-json")
    ap.add_argument("--sdd-v4b-json")
    ap.add_argument("--sdd-deployed-json")
    ap.add_argument("--celltype-robustness-json", default="outputs/celltype_member_scores_20260925.json")
    ap.add_argument("--out", default="docs/tier2/headline_table.md")
    a = ap.parse_args()
    dlabel = "（L2 集成，事后采纳）" if (a.deconv_json and a.deconv_rule == "l2") else ""
    rows = (deconv_rows(REPO / a.deconv_root, _deconv_from_json(REPO / a.deconv_json, a.deconv_rule) if a.deconv_json else None,
                        dlabel)
            + svg_rows(REPO / a.svg_root, _svg_from_json(REPO / a.svg_json) if a.svg_json else None)
            + celltype_rows(REPO / a.celltype_root) + sdd_rows(REPO / a.sdd_json if a.sdd_json else None,
                       REPO / a.sdd_v3_json if a.sdd_v3_json else None,
                       REPO / a.sdd_v4_json if a.sdd_v4_json else None,
                       REPO / a.sdd_v4b_json if a.sdd_v4b_json else None,
                       REPO / a.sdd_deployed_json if a.sdd_deployed_json else None))
    rows.append({"function": "cell_communication", "metric": "pathway F1", "verdict": "not comparable"})
    f = lambda v: f"{v:.4f}" if isinstance(v, (int, float)) else "—"
    lines = ["# 主结果总表：智能体 vs 论文最佳单方法", "",
             "由 `scripts/headline_table.py` 生成；口径见 `prereg/headline_table_20260923.md`。", "",
             "| 功能 | 指标 | 数据集 | 论文最佳单方法 | 其值 | 智能体 | 判定 | 逐数据集胜 | 逐数据集最优（上限） |",
             "|---|---|---:|---|---:|---:|---|---:|---:|"]
    for r in rows:
        if r["verdict"] == "not comparable":
            lines.append(f"| {r['function']} | {r['metric']} | — | — | — | — | 不可比 | — | — |")
            continue
        zh = {"exceeds": "**超过**", "reaches": "达到", "below": "未达到", "no result": "无结果"}[r["verdict"]]
        wins = f"{r['wins']}/{r['n']}" if r.get("wins") is not None else "—"
        lines.append(f"| {r['function']} | {r['metric']}{'' if r['higher'] else '（越低越好）'} | {r['n']}/{r['of']} | "
                     f"{r['best_method']} | {f(r['best_value'])} | {f(r['agent'])} | {zh} | {wins} | {f(r.get('oracle'))} |")
    note = celltype_robustness_note(REPO / a.celltype_robustness_json)
    if note:
        lines += ["", note]
    out = REPO / a.out
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out.with_suffix(".json")).write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
