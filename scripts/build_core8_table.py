#!/usr/bin/env python3
"""把一次 run 的 19（或 N）个数据集 × 8 功能汇总成一张表。

纯读取 `analysis_report.json`，不重跑任何东西。存在的理由：
`summary.json` 只汇总 SDD 一个功能，其余七个功能的指标散落在各数据集的
`benchmark_metrics` 里，从来没有被拼到一起看过。

报告三件容易被混淆的事，分开列：
  - gating_status：ready 还是 proxy（proxy 不是"跑出来的真指标"）
  - blocked：因缺前置条件（如参考 h5ad）直接没跑，不是跑砸了
  - benchmark_claim_ready：指标本身是否达到可对外声明的证据等级

    python scripts/build_core8_table.py outputs/run20_trace_st_20260913
    python scripts/build_core8_table.py outputs/run21_rest7_20260916
"""
from __future__ import annotations
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FUNCS = ["quality_control", "spatial_domain_detection", "spatial_variable_genes",
         "cell_type_annotation", "deconvolution", "pathway_enrichment",
         "cell_communication", "gene_regulatory_network"]
SHORT = {"quality_control":"QC","spatial_domain_detection":"SDD",
         "spatial_variable_genes":"SVG","cell_type_annotation":"CellType",
         "deconvolution":"Deconv","pathway_enrichment":"Pathway",
         "cell_communication":"CCI","gene_regulatory_network":"GRN"}


def load(run: Path):
    rows = []
    for d in sorted(p.name for p in run.iterdir() if p.is_dir()):
        f = run / d / "analysis_report.json"
        if not f.is_file():
            continue
        j = json.loads(f.read_text())
        gate = {}
        for fn in j.get("functions") or []:
            if isinstance(fn, dict) and fn.get("function"):
                gate[fn["function"]] = {"status": fn.get("gating_status"),
                                        "tool": fn.get("tool_used"),
                                        "route": fn.get("realized_route")}
        blocked = {b.get("function"): b.get("reasons")
                   for b in (j.get("blocked") or []) if isinstance(b, dict)}
        metrics = {}
        for m in j.get("benchmark_metrics") or []:
            metrics.setdefault(m.get("function"), []).append(m)
        rows.append(dict(dataset=d, gate=gate, blocked=blocked, metrics=metrics))
    return rows


def main() -> int:
    run = Path(sys.argv[1] if len(sys.argv) > 1
               else "outputs/run20_trace_st_20260913")
    if not run.is_absolute():
        run = ROOT / run
    rows = load(run)
    if not rows:
        print(f"{run} 下没有 analysis_report.json")
        return 2

    print(f"# Core-8 汇总  ·  {run.name}  ·  {len(rows)} 个数据集\n")

    # ---- 状态矩阵 ----
    print("## 一、功能状态矩阵")
    print(f"\n{'数据集':<32}" + "".join(f"{SHORT[f]:>10}" for f in FUNCS))
    print("-" * (32 + 10 * len(FUNCS)))
    tally = {f: {"ready":0, "proxy":0, "blocked":0, "missing":0} for f in FUNCS}
    for r in rows:
        line = f"{r['dataset'][:30]:<32}"
        for f in FUNCS:
            if f in r["blocked"]:
                s, k = "blocked", "blocked"
            elif f in r["gate"]:
                s = r["gate"][f]["status"] or "?"
                k = s if s in ("ready","proxy") else "missing"
            else:
                s, k = "—", "missing"
            tally[f][k] += 1
            line += f"{s:>10}"
        print(line)
    print("-" * (32 + 10 * len(FUNCS)))
    print(f"{'ready':<32}" + "".join(f"{tally[f]['ready']:>10}" for f in FUNCS))
    print(f"{'proxy':<32}" + "".join(f"{tally[f]['proxy']:>10}" for f in FUNCS))
    print(f"{'blocked':<32}" + "".join(f"{tally[f]['blocked']:>10}" for f in FUNCS))
    print(f"{'未记录':<30}" + "".join(f"{tally[f]['missing']:>10}" for f in FUNCS))

    # ---- 指标明细 ----
    print("\n\n## 二、实际产出的基准指标")
    any_metric = False
    for f in FUNCS:
        got = [(r["dataset"], m) for r in rows for m in r["metrics"].get(f, [])]
        if not got:
            continue
        any_metric = True
        print(f"\n### {SHORT[f]}  ({f})")
        print(f"{'数据集':<30}{'指标':<12}{'值':>10}{'方法':<16}{'对照':>10}"
              f"{'可声明':>8}  依据")
        print("-" * 106)
        for d, m in got:
            v = m.get("agent_value")
            vs = f"{v:.4f}" if isinstance(v,(int,float)) else str(v)[:10]
            tgt = m.get("target_value")
            ts = f"{tgt:.4f}" if isinstance(tgt,(int,float)) else str(tgt)[:10]
            claim = m.get("benchmark_claim_ready")
            cs = {True:"是", False:"否", None:"—"}.get(claim, str(claim))
            lo = " (越小越好)" if m.get("lower_is_better") else ""
            print(f"{d[:28]:<30}{str(m.get('metric'))[:10]:<12}{vs:>10}"
                  f"{str(m.get('agent_method'))[:14]:<16}{ts:>10}{cs:>8}  "
                  f"{str(m.get('selection_basis') or m.get('scoring_method') or '')[:34]}{lo}")
    if not any_metric:
        print("  （无 benchmark_metrics）")

    # ---- blocked 明细 ----
    blocked = [(r["dataset"], f, why) for r in rows for f, why in r["blocked"].items()]
    print("\n\n## 三、被阻断的功能（缺前置条件，不是失败）")
    if blocked:
        for d, f, why in blocked:
            print(f"  {d:<30}{SHORT.get(f,f):<10}{'; '.join(why or [])}")
    else:
        print("  无")

    out = run / "CORE8_TABLE.json"
    out.write_text(json.dumps({
        "run": run.name, "n_datasets": len(rows), "tally": tally,
        "rows": [{"dataset": r["dataset"],
                  "gate": {k: v["status"] for k, v in r["gate"].items()},
                  "blocked": list(r["blocked"]),
                  "metrics": {f: [{kk: m.get(kk) for kk in
                                   ("metric","agent_value","agent_method","target_value",
                                    "benchmark_claim_ready","lower_is_better","selection_basis")}
                                  for m in ms] for f, ms in r["metrics"].items()}}
                 for r in rows],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
