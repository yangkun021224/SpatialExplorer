#!/usr/bin/env python3
"""Adjudicate global agreement weighting against its preregistered criteria.

Rule and criteria: docs/tier2/prereg/global_agreement_weighting.md
Written before any weighted consensus score existed.

Baseline is the DEDUPED consensus -- the rule already accepted by D1/D2/D3 --
not the original one, so this measures what weighting adds on top of what is
already in, rather than crediting it with the dedupe gain.

The weight for tool t on held-out dataset d is t's mean pairwise agreement with
the other tools, averaged over the OTHER datasets. Leave-one-out is what keeps
the weights from being fitted on the dataset they are scored on. Nothing else
is fitted: no threshold, no hyperparameter.

Why this is not the rule that already failed: E-2 selected a member by its
agreement WITHIN each dataset, and 6 of 15 datasets have the best member in the
minority, so it chose wrong exactly where it mattered. Here every member keeps
its vote and the weight comes from other datasets entirely, so a locally
dissenting graphst is not penalised for dissenting.

    python scripts/matrix_weight_eval.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from matrix_report import OUT_ROOT, PLAN_PATH, ari, truth_of, tools_for   # noqa: E402
from matrix_dedupe_eval import load_partitions, dedupe, MIN_PARTITIONS  # noqa: E402

W2_MAX_SINGLE_DROP = 0.05
W2_MAX_WORSE_FRACTION = 1 / 3


def delivered(dataset: str, tool: str, rep: int):
    """The partition this tool delivered -- what a weight is estimated from."""
    import pandas as pd
    f = OUT_ROOT / dataset / tool / f"rep{rep}"
    if not (f / "labels.npz").is_file():
        return None
    if json.loads((f / "cell.json").read_text()).get("status") != "ok":
        return None
    z = np.load(f / "labels.npz", allow_pickle=True)
    return pd.Series(np.asarray(z["delivered"], dtype=object),
                     index=np.asarray(z["obs_names"], dtype=object))


def agreement_on(dataset: str, tools: list[str], n_reps: int) -> dict:
    """Each tool's mean pairwise ARI with the other tools, averaged over reps.

    Truth is not involved: this compares partitions with partitions.
    """
    from sklearn.metrics import adjusted_rand_score
    out = defaultdict(list)
    for rep in range(n_reps):
        lab = {t: delivered(dataset, t, rep) for t in tools}
        if any(v is None for v in lab.values()):
            continue
        for t in tools:
            out[t].append(float(np.mean([
                adjusted_rand_score(lab[t].to_numpy(), lab[o].to_numpy())
                for o in tools if o != t])))
    return {t: float(np.mean(v)) for t, v in out.items() if v}


def weighted_consensus(parts, k, obs, weights: dict):
    import pandas as pd
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform
    if len(parts) < MIN_PARTITIONS:
        return None
    n = len(obs)
    co = np.zeros((n, n), dtype=np.float32)
    tot = 0.0
    for t, p in parts:
        w = float(weights.get(t, 1.0))
        code = pd.factorize(pd.Series(p).astype(str))[0]
        co += w * (code[:, None] == code[None, :]).astype(np.float32)
        tot += w
    co /= tot
    dist = np.clip(1.0 - co, 0.0, 1.0)
    np.fill_diagonal(dist, 0.0)
    lab = fcluster(linkage(squareform(dist, checks=False), method="average"),
                   int(k), criterion="maxclust").astype(str)
    return pd.Series(lab, index=obs)


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", default="all", choices=["base", "all"])
    args = ap.parse_args()
    plan = json.loads(PLAN_PATH.read_text())
    tools = tools_for(plan, args.pool)
    print(f"工具池 ({args.pool}): {tools}")
    n_reps = plan["n_reps"]
    ds_meta = {d["dataset"]: d for d in plan["datasets"]}
    groups = {d: ds_meta[d]["group"] for d in ds_meta}

    print("每个数据集上各工具的一致度（不看真值，只比划分）：")
    per_ds = {}
    for d in ds_meta:
        a = agreement_on(d, tools, n_reps)
        if len(a) == len(tools):
            per_ds[d] = a
    print(f"  可用于定权重的数据集: {len(per_ds)}/{len(ds_meta)}")
    if len(per_ds) < 3:
        print("  数据不足，无法留一。")
        return 1

    rows, skipped = [], []
    for d in ds_meta:
        if d not in per_ds:
            skipped.append((d, "该数据集的一致度无法计算"))
            continue
        # Leave-one-out: weights come from every dataset except this one.
        others = [x for x in per_ds if x != d]
        w = {t: float(np.mean([per_ds[o][t] for o in others])) for t in tools}
        s = sum(w.values())
        wn = {t: v / s for t, v in w.items()}

        truth = truth_of(d, ds_meta[d]["truth_col"])
        base_reps, wt_reps, shapes = [], [], []
        for rep in range(n_reps):
            parts, k, obs, _why = load_partitions(d, rep, tools)
            if not parts or {t for t, _ in parts} != set(tools):
                continue
            kept = dedupe(parts)                      # accepted rule first
            b = weighted_consensus(kept, k, obs, {t: 1.0 for t in tools})
            wc = weighted_consensus(kept, k, obs, w)
            if b is None or wc is None:
                continue
            base_reps.append(ari(b, truth))
            wt_reps.append(ari(wc, truth))
            shapes.append(len(kept))
        if not base_reps:
            skipped.append((d, "无完整重复"))
            continue
        rows.append(dict(dataset=d, group=groups[d],
                         base=float(np.mean(base_reps)),
                         weighted=float(np.mean(wt_reps)),
                         n_reps=len(base_reps), n_parts=shapes[0], w=wn))

    if not rows:
        print("没有可评估的数据集")
        return 0

    print(f"\n{'数据集':<28}{'去重共识':>10}{'+全局加权':>11}{'差值':>9}   留一权重")
    print("-" * 96)
    for r in sorted(rows, key=lambda r: r["dataset"]):
        ws = " ".join(f"{t[:3]}={r['w'][t]:.2f}" for t in tools)
        print(f"{r['dataset'][:26]:<28}{r['base']:>10.4f}{r['weighted']:>11.4f}"
              f"{r['weighted']-r['base']:>+9.4f}   {ws}")
    if skipped:
        print("\n未参与评估：")
        for d, why in skipped:
            print(f"  {d}: {why}")

    def agg(key):
        by = defaultdict(list)
        for r in rows:
            by[r["group"]].append(r[key])
        return (float(np.mean([r[key] for r in rows])),
                float(np.mean([np.mean(v) for v in by.values()])))

    b_uw, b_gw = agg("base")
    w_uw, w_gw = agg("weighted")
    deltas = [r["weighted"] - r["base"] for r in rows]
    worse = [r for r in rows if r["weighted"] < r["base"]]
    worst_drop = min(deltas)

    print(f"\n评估集 n = {len(rows)} 个数据集")
    print(f"  去重共识    逐数据集等权 {b_uw:.4f}   按研究分组 {b_gw:.4f}")
    print(f"  + 全局加权  逐数据集等权 {w_uw:.4f}   按研究分组 {w_gw:.4f}")

    # median-member count, for W3
    from matrix_dedupe_eval import median_member
    med = {r["dataset"]: median_member(r["dataset"], tools, n_reps) for r in rows}
    have = [r for r in rows if med[r["dataset"]] is not None]
    ge_b = sum(1 for r in have if r["base"] >= med[r["dataset"]])
    ge_w = sum(1 for r in have if r["weighted"] >= med[r["dataset"]])

    w1 = w_gw >= b_gw
    w2 = (len(worse) <= W2_MAX_WORSE_FRACTION * len(rows)
          and worst_drop >= -W2_MAX_SINGLE_DROP)
    w3 = ge_w >= ge_b

    print("\n预注册判准（docs/tier2/prereg/global_agreement_weighting.md）:")
    print(f"  [{'PASS' if w1 else 'FAIL'}]  W1 加权后均值 >= 去重共识（分组等权）  "
          f"{w_gw:.4f} vs {b_gw:.4f}")
    print(f"  [{'PASS' if w2 else 'FAIL'}]  W2 变差 <= 1/3 且最大变差 <= 0.05      "
          f"变差 {len(worse)}/{len(rows)}, 最大变差 {worst_drop:+.4f}")
    print(f"  [{'PASS' if w3 else 'FAIL'}]  W3 >= 中位成员的数量不低于基线        "
          f"加权 {ge_w}/{len(have)} vs 基线 {ge_b}/{len(have)}")

    # The prereg named two datasets where the globally-lowest-weight tool is the
    # local best; it asked for them to be checked separately rather than left
    # inside an average.
    print("\n预注册 §四 风险 1 指定单独检查的数据集：")
    for d in ("starmap_benchmarkst", "celltype_merfish_retina"):
        r = next((x for x in rows if x["dataset"] == d), None)
        if r:
            print(f"  {d:<28}{r['base']:.4f} -> {r['weighted']:.4f} "
                  f"({r['weighted']-r['base']:+.4f})")

    if w1 and w2 and w3:
        print("\nW1/W2/W3 全部通过 —— 采纳，并重跑主预注册的 C1/C2/C3。")
    else:
        failed = [n for n, ok in (("W1", w1), ("W2", w2), ("W3", w3)) if not ok]
        print(f"\n{'、'.join(failed)} 未通过 —— 按预注册拒绝该方案，如实记录；"
              f"不得改判准、不得剔除数据集、不得只报通过的子集。")

    out = OUT_ROOT / "WEIGHT_REPORT.json"
    out.write_text(json.dumps({
        "rows": rows, "skipped": skipped,
        "base": {"unweighted": b_uw, "grouped": b_gw},
        "weighted": {"unweighted": w_uw, "grouped": w_gw},
        "W1_pass": bool(w1), "W2_pass": bool(w2), "W3_pass": bool(w3),
        "n_worse": len(worse), "worst_drop": worst_drop,
        "ge_median_base": ge_b, "ge_median_weighted": ge_w,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"written: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
