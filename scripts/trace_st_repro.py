#!/usr/bin/env python3
"""Reproduce TRACE-ST run19's SDD benchmark under ITS OWN protocol.

This is a REPRODUCTION, not a robustness benchmark. The only question is
whether this repo, on the same data under the same selection rule, lands on the
same numbers. It must not be quoted alongside the 15-dataset robustness figures
as if they measured the same thing -- they do not.

The protocol is taken from TRACE-ST's CODE, because TRACE-ST's own task_plan.md
carries a 2026-07-08 correction saying its headline framing ("blind PAS tool
selection") is superseded by what the code actually does:

    analyst_agent.py::_fallback_verified_direct_tools
        if "starmap" in platform:               return ["banksy", "graphst"]
        if "merfish" in platform or "mhypo":    return ["banksy", "novae"]
        if "visium" in platform:
            if n_vars and n_vars < 500:         return ["banksy", "graphst"]
            return ["graphst", "stagate"]
        return ["graphst", "stagate"]
    orchestrator.py: min-PAS WITHIN that <=2-tool pool

So the pool is a hard-coded platform prior and PAS only refines within it.
TRACE-ST states this itself: "the 11/12=oracle result is driven by the PLATFORM
PRIOR, not PAS (pure PAS-argmin over all tools LOSES to a fixed default)".

PAS never sees the truth. ARI is read only afterwards, for scoring.

    python scripts/trace_st_repro.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs/tool_dataset_matrix"

# TRACE-ST run19, docs/tier2/run19_final_results.md
TRACE_DLPFC = {
    "dlpfc151507_visium": 0.492, "dlpfc151508_visium": 0.497,
    "dlpfc151509_visium": 0.510, "dlpfc151510_visium": 0.481,
    "dlpfc151669_visium": 0.683, "dlpfc151670_visium": 0.591,
    "dlpfc151671_visium": 0.643, "dlpfc151672_visium": 0.671,
    "dlpfc151673_visium": 0.633, "dlpfc151674_visium": 0.602,
    "dlpfc151675_visium": 0.600, "dlpfc151676_visium": 0.573,
}
TRACE_DLPFC_MEAN = 0.5814
TRACE_STARMAP = 0.5734          # "banksy(=oracle)"

# TRACE-ST's SDD contract. Its run19 table marks the rest
# "non-laminar tissue, SDD not a contract (n/a)".
OUT_OF_CONTRACT = {
    "celltype_merfish_retina": "TRACE-ST run19: SDD n/a (scored under cell_type instead)",
    "her2st_f1": "TRACE-ST run19: SDD n/a (non-laminar)",
}


def platform_pool(dataset: str, n_vars: int) -> tuple[str, ...]:
    """TRACE-ST's hard-coded platform prior, transcribed."""
    p = dataset.lower()
    if "starmap" in p:
        return ("banksy", "graphst")
    if "merfish" in p or "mhypo" in p:
        return ("banksy", "novae")
    if "visium" in p:
        return ("banksy", "graphst") if n_vars < 500 else ("graphst", "stagate")
    return ("graphst", "stagate")


def load(dataset: str, tool: str) -> dict[int, tuple[float, float]]:
    """rep -> (delivered PAS, delivered ARI)."""
    out = {}
    d = OUT / dataset / tool
    if not d.is_dir():
        return out
    for rep in sorted(d.glob("rep*")):
        f = rep / "cell.json"
        if not f.is_file():
            continue
        c = json.loads(f.read_text())
        if c.get("status") == "ok" and isinstance(c.get("delivered"), dict):
            out[c["rep"]] = (c["delivered_pas"], c["delivered"]["ari"])
    return out


def run_dataset(dataset: str, n_vars: int):
    pool = platform_pool(dataset, n_vars)
    byt = {t: load(dataset, t) for t in pool}
    reps = sorted(set.intersection(*(set(v) for v in byt.values()))) if all(byt.values()) else []
    if not reps:
        return pool, None, None, 0
    picks = [min(pool, key=lambda t: byt[t][r][0]) for r in reps]
    aris = [byt[picks[i]][r][1] for i, r in enumerate(reps)]
    return pool, float(np.mean(aris)), sorted(set(picks)), len(reps)


def main() -> int:
    plan = json.loads((OUT / "PLAN.json").read_text())
    nvars = {}
    for d in (x["dataset"] for x in plan["datasets"]):
        f = next((OUT / d).glob("*/rep0/cell.json"), None)
        nvars[d] = json.loads(f.read_text())["n_vars"] if f else 0

    print("TRACE-ST run19 SDD 复现 —— 按其代码里的平台先验 + 池内 min-PAS")
    print("=" * 88)
    print("\n【契约内 · DLPFC-12】池 = {graphst, stagate}（Visium, n_vars=33538 >= 500）")
    print(f"{'切片':<22}{'TRACE-ST':>10}{'本仓库':>9}{'差':>9}{'选中':>10}{'重复':>6}")
    print("-" * 68)
    ours, theirs = [], []
    for d in sorted(TRACE_DLPFC):
        pool, ari, picks, n = run_dataset(d, nvars[d])
        if ari is None:
            print(f"{d:<22}{TRACE_DLPFC[d]:>10.3f}{'缺格子':>9}")
            continue
        ours.append(ari); theirs.append(TRACE_DLPFC[d])
        print(f"{d:<22}{TRACE_DLPFC[d]:>10.3f}{ari:>9.4f}"
              f"{ari-TRACE_DLPFC[d]:>+9.4f}{'/'.join(picks):>10}{n:>6}")
    print("-" * 68)
    m_o, m_t = float(np.mean(ours)), float(np.mean(theirs))
    diffs = np.abs(np.array(ours) - np.array(theirs))
    print(f"{'12 片均值':<22}{m_t:>10.4f}{m_o:>9.4f}{m_o-m_t:>+9.4f}")
    print(f"\n  TRACE-ST 自报: {TRACE_DLPFC_MEAN:.4f}    本仓库: {m_o:.4f}    "
          f"差 {m_o-TRACE_DLPFC_MEAN:+.4f}")
    print(f"  逐片平均绝对差 {diffs.mean():.4f} | "
          f"<=0.005 {int((diffs<=0.005).sum())}/12 | "
          f"<=0.02 {int((diffs<=0.02).sum())}/12")

    print("\n【契约内 · starmap】池 = {banksy, graphst}")
    pool, ari, picks, n = run_dataset("starmap_benchmarkst", nvars.get("starmap_benchmarkst", 0))
    star_diff = None
    if ari is not None:
        star_diff = ari - TRACE_STARMAP
        print(f"{'starmap_benchmarkst':<22}{TRACE_STARMAP:>10.4f}{ari:>9.4f}"
              f"{star_diff:>+9.4f}{'/'.join(picks):>10}{n:>6}   "
              f"TRACE-ST 记的是 banksy(=oracle)")

    print("\n【契约外 · TRACE-ST 自己标为 SDD n/a】仅列出，不计入任何均值")
    for d, why in OUT_OF_CONTRACT.items():
        pool, ari, picks, n = run_dataset(d, nvars.get(d, 0))
        shown = f"{ari:.4f}" if ari is not None else "缺格子"
        print(f"  {d:<26}池={str(pool):<24}本仓库 {shown:<10}{why}")

    print("\n【mosta E10.5】TRACE-ST 报 0.3138 —— 本仓库没有这个数据集，不复现，不估算。")

    payload = {
        "protocol": "TRACE-ST platform prior + min-PAS within pool (code-verified)",
        "dlpfc12": {"trace_st": TRACE_DLPFC_MEAN, "ours": m_o,
                    "diff": m_o - TRACE_DLPFC_MEAN,
                    "mean_abs_per_slice": float(diffs.mean()),
                    "within_0.005": int((diffs <= 0.005).sum()),
                    "within_0.02": int((diffs <= 0.02).sum())},
        "starmap": {"trace_st": TRACE_STARMAP, "ours": ari, "diff": star_diff},
        "out_of_contract": OUT_OF_CONTRACT,
        "mosta": "dataset absent in this repo; not reproduced",
    }
    (OUT / "TRACE_ST_REPRO.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: outputs/tool_dataset_matrix/TRACE_ST_REPRO.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
