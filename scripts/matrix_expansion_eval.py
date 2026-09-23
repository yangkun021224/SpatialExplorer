#!/usr/bin/env python3
"""Adjudicate pool expansion against X1 and X2.

Criteria: docs/tier2/prereg/pool_expansion.md §四, written before any expansion
cell existed.

    X1  expanded per-dataset oracle > the 4-tool pool's oracle
        (otherwise the new tools never beat the old four anywhere)
    X2  expanded deduped consensus >= the 4-tool pool's, grouped aggregation
        (otherwise the new tools dilute the vote rather than strengthen it)

Both are reported in both aggregations and with her2st in and out, as the
prereg requires. X1 is also reported on the DLPFC-12 block on its own, because
that block is where the "can this pass 0.58" question actually lives: the
4-tool oracle there is 0.5814 and graphst alone is 0.5786, so the 4-tool
ceiling is known exactly and the only way past it is a new tool.

The comparison is between two POOLS over the SAME datasets. Nothing here picks
tools by score -- a pool is all of its members or none, per the prereg and the
project's red lines.

    python scripts/matrix_expansion_eval.py
    python scripts/matrix_expansion_eval.py --rep0-only   # sensitivity check
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from matrix_report import (   # noqa: E402
    OUT_ROOT, PLAN_PATH, all_cells, ari, load_cells, tools_for, truth_of,
)
from matrix_dedupe_eval import dedupe, load_partitions, consensus  # noqa: E402

# PLAN.json calls it her2st_f1. Spelling it wrong here silently makes the
# "her2st held out" scope identical to "all datasets" -- which it did, until
# the smoke run printed n = 15 for both.
HER2ST = "her2st_f1"


def scores_over(cells: dict, datasets: list[str], tools: list[str],
                reps: list[int] | None) -> dict:
    """A(t,d) = mean delivered ARI over the reps that ran, per the prereg."""
    A = {}
    for d in datasets:
        for t in tools:
            vals = [c["delivered"]["ari"]
                    for (dd, tt, rr), c in cells.items()
                    if dd == d and tt == t and c.get("status") == "ok"
                    and isinstance(c.get("delivered"), dict)
                    and (reps is None or rr in reps)]
            if vals:
                A[(t, d)] = float(np.mean(vals))
    return A


def oracle(A: dict, datasets: list[str], tools: list[str]) -> dict:
    """Per dataset, the best tool in the pool -- with hindsight. An upper bound
    no blind policy can beat, which is exactly why it answers "is the ceiling
    higher now"."""
    out = {}
    for d in datasets:
        vals = [A[(t, d)] for t in tools if (t, d) in A]
        if vals:
            out[d] = max(vals)
    return out


def best_tool(A: dict, d: str, tools: list[str]) -> str | None:
    have = [(A[(t, d)], t) for t in tools if (t, d) in A]
    return max(have)[1] if have else None


def agg(vals: dict, groups: dict) -> tuple[float, float]:
    """(per-dataset equal weight, per-study equal weight)."""
    if not vals:
        return float("nan"), float("nan")
    by = defaultdict(list)
    for d, v in vals.items():
        by[groups[d]].append(v)
    return (float(np.mean(list(vals.values()))),
            float(np.mean([np.mean(v) for v in by.values()])))


def consensus_scores(datasets: list[str], tools: list[str], n_reps: int,
                     ds_meta: dict, reps: list[int] | None) -> tuple[dict, dict]:
    """Deduped co-association consensus, averaged over the reps where EVERY
    tool in the pool ran. A rep missing one member is not a smaller pool, it is
    a different experiment, so it is skipped and counted."""
    out, used = {}, {}
    for d in datasets:
        truth = truth_of(d, ds_meta[d]["truth_col"])
        vals = []
        for rep in range(n_reps):
            if reps is not None and rep not in reps:
                continue
            parts, k, obs, _ = load_partitions(d, rep, tools)
            if not parts or {t for t, _ in parts} != set(tools):
                continue
            c = consensus(dedupe(parts), k, obs)
            if c is not None:
                vals.append(ari(c, truth))
        if vals:
            out[d] = float(np.mean(vals))
            used[d] = len(vals)
    return out, used


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rep0-only", action="store_true",
                    help="restrict BOTH pools to rep0, so the two pools rest on "
                         "the same number of repetitions")
    args = ap.parse_args()
    reps = [0] if args.rep0_only else None

    plan = json.loads(PLAN_PATH.read_text())
    base = tools_for(plan, "base")
    full = tools_for(plan, "all")
    new = [t for t in full if t not in base]
    n_reps = plan["n_reps"]
    ds_meta = {d["dataset"]: d for d in plan["datasets"]}
    groups = {d: ds_meta[d]["group"] for d in ds_meta}
    datasets = list(ds_meta)

    cells = load_cells(plan)

    # --- completeness, stated before any verdict ---
    planned = defaultdict(int)
    done = defaultdict(int)
    for c in all_cells(plan):
        planned[c["tool"]] += 1
        k = (c["dataset"], c["tool"], c["rep"])
        if cells.get(k, {}).get("status") == "ok":
            done[c["tool"]] += 1
    print("工具池:")
    print(f"  原有 4 个: {base}")
    print(f"  新增 {len(new)} 个: {new}")
    print("\n每个工具的完成情况 (ok / 计划):")
    incomplete = []
    for t in full:
        flag = "" if done[t] == planned[t] else "  <<< 未跑齐"
        if done[t] != planned[t]:
            incomplete.append(t)
        print(f"  {t:<14}{done[t]:>3} / {planned[t]:<3}{flag}")
    if incomplete:
        print("\n" + "=" * 70)
        print("这不是裁决。以下工具尚未跑齐，X1/X2 只能作为中途读数：")
        print(f"  {incomplete}")
        print("=" * 70)

    A_full = scores_over(cells, datasets, full, reps)
    A_base = scores_over(cells, datasets, base, reps)

    # Only datasets where BOTH pools have something to say are comparable.
    o_full = oracle(A_full, datasets, full)
    o_base = oracle(A_base, datasets, base)
    common = [d for d in datasets if d in o_full and d in o_base]

    scopes = [("全部数据集", common),
              ("剔除 her2st", [d for d in common if d != HER2ST]),
              ("仅 DLPFC-12", [d for d in common if d.startswith("dlpfc")])]

    print(f"\n{'数据集':<28}{'4 工具 oracle':>14}{'扩池 oracle':>13}{'差':>9}   扩池最好的工具")
    print("-" * 92)
    for d in sorted(common):
        bt = best_tool(A_full, d, full)
        mark = "" if bt in base else "  ← 新工具"
        print(f"{d[:26]:<28}{o_base[d]:>14.4f}{o_full[d]:>13.4f}"
              f"{o_full[d]-o_base[d]:>+9.4f}   {bt}{mark}")

    lifted = [d for d in common if o_full[d] > o_base[d] + 1e-9]
    print(f"\n被新工具抬高 oracle 的数据集: {len(lifted)}/{len(common)}  {sorted(lifted)}")

    results = {"rep0_only": bool(args.rep0_only), "scopes": {}}
    for name, ds in scopes:
        if not ds:
            continue
        ob_uw, ob_gw = agg({d: o_base[d] for d in ds}, groups)
        of_uw, of_gw = agg({d: o_full[d] for d in ds}, groups)
        print(f"\n【{name}】 n = {len(ds)}")
        print(f"  4 工具 oracle   逐数据集等权 {ob_uw:.4f}   按研究分组 {ob_gw:.4f}")
        print(f"  扩池   oracle   逐数据集等权 {of_uw:.4f}   按研究分组 {of_gw:.4f}")
        x1 = of_gw > ob_gw + 1e-9 or of_uw > ob_uw + 1e-9
        print(f"  [{'PASS' if x1 else 'FAIL'}]  X1 扩池 oracle > 4 工具 oracle")
        results["scopes"][name] = {
            "n": len(ds), "oracle_base": {"unweighted": ob_uw, "grouped": ob_gw},
            "oracle_full": {"unweighted": of_uw, "grouped": of_gw},
            "X1_pass": bool(x1),
        }

    # ---- X2: consensus, the policy that actually ships ----
    print("\n共识（含已采纳的去重规则）：")
    c_base, used_b = consensus_scores(datasets, base, n_reps, ds_meta, reps)
    c_full, used_f = consensus_scores(datasets, full, n_reps, ds_meta, reps)
    common_c = [d for d in datasets if d in c_base and d in c_full]
    if not common_c:
        print("  扩池共识还没有任何一个数据集上全部成员都跑齐，X2 暂无法计算。")
    else:
        print(f"\n{'数据集':<28}{'4 工具共识':>12}{'扩池共识':>11}{'差':>9}   重复数")
        print("-" * 78)
        for d in sorted(common_c):
            print(f"{d[:26]:<28}{c_base[d]:>12.4f}{c_full[d]:>11.4f}"
                  f"{c_full[d]-c_base[d]:>+9.4f}   {used_b[d]}/{used_f[d]}")
        for name, ds in scopes:
            ds = [d for d in ds if d in common_c]
            if not ds:
                continue
            cb_uw, cb_gw = agg({d: c_base[d] for d in ds}, groups)
            cf_uw, cf_gw = agg({d: c_full[d] for d in ds}, groups)
            x2 = cf_gw >= cb_gw - 1e-9
            print(f"\n【{name}】 n = {len(ds)}")
            print(f"  4 工具共识   逐数据集等权 {cb_uw:.4f}   按研究分组 {cb_gw:.4f}")
            print(f"  扩池   共识   逐数据集等权 {cf_uw:.4f}   按研究分组 {cf_gw:.4f}")
            print(f"  [{'PASS' if x2 else 'FAIL'}]  X2 扩池共识 >= 4 工具共识（分组等权）")
            results["scopes"].setdefault(name, {}).update({
                "consensus_base": {"unweighted": cb_uw, "grouped": cb_gw},
                "consensus_full": {"unweighted": cf_uw, "grouped": cf_gw},
                "X2_pass": bool(x2), "n_consensus": len(ds),
            })

    print("\n预注册 §四 提醒：X2 不过不得回头只留下有帮助的工具——"
          "那是按分数选池，红线禁止。")

    out = OUT_ROOT / ("EXPANSION_REPORT_rep0.json" if args.rep0_only
                      else "EXPANSION_REPORT.json")
    results["incomplete_tools"] = incomplete
    results["lifted_datasets"] = sorted(lifted)
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"written: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
