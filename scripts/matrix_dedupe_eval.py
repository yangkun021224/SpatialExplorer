#!/usr/bin/env python3
"""Adjudicate the duplicate-partition rule against its preregistered criteria.

Rule and criteria: docs/tier2/prereg/duplicate_partitions_inflate_the_vote.md
Written before any matrix cell beyond the discovery dataset existed.

The rule: before pooling, drop partitions that are point-wise identical to one
already in the pool. A deterministic tool returns the same partition on every
restart, and every copy votes, so its single opinion carries N times the weight
of one that explores. Evidence accumulation (Fred & Jain 2005) reads the
co-association entry as "what fraction of partitions agree", which only means
what it is supposed to mean when the partitions are distinct samples. Identical
replicates are pseudo-replication at the partition level -- the same error this
project already corrects at the dataset level for the 12 DLPFC sections.

celltype_merfish_retina is DISCOVERY data: the mechanism was found there and its
numbers were seen before the rule was written. It is reported separately and
excluded from every criterion.

    python scripts/matrix_dedupe_eval.py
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

DISCOVERY = {"celltype_merfish_retina"}
MIN_PARTITIONS = 3          # the pipeline's own refusal threshold
D2_MAX_SINGLE_DROP = 0.05   # prereg D2
D2_MAX_WORSE_FRACTION = 1 / 3


def load_partitions(dataset: str, rep: int, tools: list[str]):
    """Every restart partition of every tool, plus k and the shared obs index."""
    parts, k, obs = [], None, None
    for t in tools:
        f = OUT_ROOT / dataset / t / f"rep{rep}"
        cj, lz = f / "cell.json", f / "labels.npz"
        if not (cj.is_file() and lz.is_file()):
            continue
        meta = json.loads(cj.read_text())
        if meta.get("status") != "ok":
            continue
        k = k or meta.get("n_clusters_target")
        z = np.load(lz, allow_pickle=True)
        names = np.asarray(z["obs_names"], dtype=object)
        if obs is None:
            obs = names
        elif not np.array_equal(obs, names):
            return None, None, None, f"{t} obs_names differ -- not poolable"
        for key in z.files:
            if key.startswith("restart_"):
                parts.append((t, np.asarray(z[key], dtype=object)))
    if k is None or obs is None:
        return None, None, None, "no usable cells"
    return parts, k, obs, ""


def dedupe(parts):
    """Drop a partition whose labelling is point-wise identical to an earlier one.

    Compared across tools as well as within one: if two tools return the same
    partition, that is one opinion held by two, not two pieces of evidence.
    Labels are canonicalised first so that {A,B} and {B,A} -- the same grouping
    under different names -- count as the same partition, because the
    co-association only ever reads "are i and j together", never the name.
    """
    import pandas as pd
    seen, kept = set(), []
    for t, p in parts:
        canon = tuple(pd.factorize(pd.Series(p).astype(str))[0].tolist())
        if canon in seen:
            continue
        seen.add(canon)
        kept.append((t, p))
    return kept


def median_member(dataset: str, tools: list[str], n_reps: int) -> float | None:
    """The median tool's ARI on this dataset -- what picking one at random gets.

    Per-tool score is the mean over repetitions, matching the main prereg (the
    best of N repetitions would be the cherry-pick the red lines forbid).
    """
    per_tool = []
    for t in tools:
        vals = []
        for rep in range(n_reps):
            cj = OUT_ROOT / dataset / t / f"rep{rep}" / "cell.json"
            if not cj.is_file():
                continue
            c = json.loads(cj.read_text())
            if c.get("status") == "ok" and isinstance(c.get("delivered"), dict):
                vals.append(c["delivered"]["ari"])
        if vals:
            per_tool.append(float(np.mean(vals)))
    return float(np.median(per_tool)) if per_tool else None


def consensus(parts, k, obs):
    import pandas as pd
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform
    if len(parts) < MIN_PARTITIONS:
        return None
    n = len(obs)
    co = np.zeros((n, n), dtype=np.float32)
    for _t, p in parts:
        code = pd.factorize(pd.Series(p).astype(str))[0]
        co += (code[:, None] == code[None, :]).astype(np.float32)
    co /= float(len(parts))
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
    ds_meta = {d["dataset"]: d for d in plan["datasets"]}
    groups = {d: ds_meta[d]["group"] for d in ds_meta}

    rows, skipped, incomplete = [], [], []
    for dataset in ds_meta:
        truth = truth_of(dataset, ds_meta[dataset]["truth_col"])
        before_reps, after_reps, shapes = [], [], []
        for rep in range(plan["n_reps"]):
            parts, k, obs, why = load_partitions(dataset, rep, tools)
            if not parts:
                continue
            # A pool missing a tool is not the pool the rule is about. While the
            # matrix is still filling, a dataset with only graphst finished
            # would otherwise be scored as if it were a four-tool consensus and
            # averaged in beside the complete ones -- a verdict computed over a
            # pool that never existed. Require every tool, or skip and say so.
            present = {t for t, _ in parts}
            if present != set(tools):
                incomplete.append((dataset, rep, sorted(set(tools) - present)))
                continue
            kept = dedupe(parts)
            cb = consensus(parts, k, obs)
            ca = consensus(kept, k, obs)
            if cb is None or ca is None:
                skipped.append((dataset, rep,
                                f"{len(parts)}->{len(kept)} partitions, "
                                f"below the {MIN_PARTITIONS}-partition floor"))
                continue
            before_reps.append(ari(cb, truth))
            after_reps.append(ari(ca, truth))
            shapes.append((len(parts), len(kept),
                           {t: sum(1 for tt, _ in kept if tt == t) for t in tools}))
        if not before_reps:
            continue
        rows.append({
            "dataset": dataset, "group": groups[dataset],
            "discovery": dataset in DISCOVERY,
            "before": float(np.mean(before_reps)),
            "after": float(np.mean(after_reps)),
            "median_member": median_member(dataset, tools, plan["n_reps"]),
            "n_reps": len(before_reps),
            "n_parts": shapes[0][0], "n_kept": shapes[0][1],
            "kept_by_tool": shapes[0][2],
        })

    if not rows:
        print("no dataset has enough finished cells yet")
        return 0

    print(f"{'dataset':<28}{'去重前':>9}{'去重后':>9}{'差值':>9}"
          f"{'划分数':>10}  每工具保留")
    print("-" * 88)
    for r in sorted(rows, key=lambda r: (r["discovery"], r["dataset"])):
        mark = "  [发现数据]" if r["discovery"] else ""
        kb = " ".join(f"{t[:3]}={n}" for t, n in r["kept_by_tool"].items())
        print(f"{r['dataset'][:26]:<28}{r['before']:>9.4f}{r['after']:>9.4f}"
              f"{r['after']-r['before']:>+9.4f}{r['n_parts']:>5}->{r['n_kept']:<4}  {kb}{mark}")

    if skipped:
        print("\n未产出（去重后划分数不足，两侧都记为未产出）：")
        for d, rep, why in skipped:
            print(f"  {d} rep{rep}: {why}")

    if incomplete:
        # Per REPETITION, not per dataset: a dataset whose rep0 is complete still
        # contributes that rep even while rep1 is mid-flight. Printing it as
        # "dataset excluded" would read as if the whole row were dropped.
        by_ds = defaultdict(list)
        for d, rep, m in incomplete:
            by_ds[d].append((rep, m))
        print(f"\n以下【单次重复】工具未跑齐，该次重复不计入（数据集本身仍按已跑齐的重复计算）：")
        for d, items in sorted(by_ds.items()):
            for rep, m in sorted(items):
                print(f"  {d} rep{rep}: 缺 {', '.join(m)}")

    conf = [r for r in rows if not r["discovery"]]
    if not conf:
        print("\n验证集为空——只有发现数据完成了，无法裁决。")
        return 0

    n_expected = len([d for d in ds_meta if d not in DISCOVERY])
    if len(conf) < n_expected:
        print(f"\n*** 这不是裁决：验证集只有 {len(conf)}/{n_expected} 个数据集跑齐四工具。***")
        print("*** 下面的数字仅供检查脚本是否工作，矩阵跑完后才算数。            ***")

    # ── the three criteria ──
    def agg(key):
        by_group = defaultdict(list)
        for r in conf:
            by_group[r["group"]].append(r[key])
        return (float(np.mean([r[key] for r in conf])),
                float(np.mean([np.mean(v) for v in by_group.values()])))

    b_uw, b_gw = agg("before")
    a_uw, a_gw = agg("after")
    deltas = [r["after"] - r["before"] for r in conf]
    worse = [r for r in conf if r["after"] < r["before"]]
    worst_drop = min(deltas) if deltas else 0.0

    print(f"\n验证集 n = {len(conf)} 个数据集"
          f"（已排除发现数据 {sorted(DISCOVERY)}）")
    print(f"  去重前  逐数据集等权 {b_uw:.4f}   按研究分组 {b_gw:.4f}")
    print(f"  去重后  逐数据集等权 {a_uw:.4f}   按研究分组 {a_gw:.4f}")

    d1 = a_gw >= b_gw
    d2 = (len(worse) <= D2_MAX_WORSE_FRACTION * len(conf)
          and worst_drop >= -D2_MAX_SINGLE_DROP)

    # D3: the share of datasets where the consensus is at least the median
    # member -- the "better than picking one at random" floor -- must not fall.
    have_med = [r for r in conf if r["median_member"] is not None]
    ge_before = sum(1 for r in have_med if r["before"] >= r["median_member"])
    ge_after = sum(1 for r in have_med if r["after"] >= r["median_member"])
    d3 = ge_after >= ge_before

    print("\n预注册判准（docs/tier2/prereg/duplicate_partitions_inflate_the_vote.md）:")
    print(f"  [{'PASS' if d1 else 'FAIL'}]  D1 去重后均值 >= 去重前（分组等权）    "
          f"{a_gw:.4f} vs {b_gw:.4f}")
    print(f"  [{'PASS' if d2 else 'FAIL'}]  D2 变差 <= 1/3 且单个最大变差 <= 0.05   "
          f"变差 {len(worse)}/{len(conf)}, 最大变差 {worst_drop:+.4f}")
    print(f"  [{'PASS' if d3 else 'FAIL'}]  D3 >= 中位成员的比例不低于去重前       "
          f"去重后 {ge_after}/{len(have_med)} vs 去重前 {ge_before}/{len(have_med)}")

    if d1 and d2 and d3:
        print("\nD1/D2/D3 全部通过 —— 采纳该规则，并进入主预注册的 C1/C2/C3 评估。")
    else:
        failed = [n for n, ok in (("D1", d1), ("D2", d2), ("D3", d3)) if not ok]
        print(f"\n{'、'.join(failed)} 未通过 —— 按预注册拒绝该规则，如实记录；"
              f"不得改判准、不得剔除数据集、不得只报通过的子集。")

    out = OUT_ROOT / "DEDUPE_REPORT.json"
    out.write_text(json.dumps({
        "rows": rows, "skipped": skipped,
        "confirmatory_n": len(conf),
        "before": {"unweighted": b_uw, "grouped": b_gw},
        "after": {"unweighted": a_uw, "grouped": a_gw},
        "D1_pass": bool(d1), "D2_pass": bool(d2), "D3_pass": bool(d3),
        "ge_median_before": ge_before, "ge_median_after": ge_after,
        "n_worse": len(worse), "worst_drop": worst_drop,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"written: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
