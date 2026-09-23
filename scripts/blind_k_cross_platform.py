#!/usr/bin/env python3
"""盲态 K 的跨平台检验。协议与判准：prereg/blind_k_cross_platform.md

已定稿结论在 DLPFC-12 上观察到 K̂ 7 片低估 / 0 片高估，并把机制归因为
"单调上升的 gap 曲线 + 取第一个变平的 k ⇒ 伪触发只能把 K̂ 拉小"。
那批数据全是 Visium 脑组织，无法排除这是该类数据特有的曲线形状。
starmap 上出现过唯一一次高估（K̂=8 对真值 7），是个反例信号。

本脚本只做一件事：在所有可用的非 Visium-DLPFC 数据集上测 K̂ 与真值 K 的
**偏差方向**。不跑工具、不算 ARI —— 跑工具会引入工具×平台交互，
把一个干净的问题搅浑（预注册 §三）。

    python scripts/blind_k_cross_platform.py --list     # 先看纳入了哪些
    python scripts/blind_k_cross_platform.py            # 执行
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

OUT = ROOT / "outputs/blind_k_cross_platform"
# 已定稿实验覆盖的范围，本实验排除，避免重复计入
# 已定稿实验覆盖的 Visium-DLPFC。按预注册"非 Visium-DLPFC"的措辞排除。
# 注意：早先写的前缀 "dlpfc151" 匹配不到任何真实 key（真实形如
# sdmbench_01_151507 / istbench_dlpfc_sample1）。该前缀从未被执行过——
# 写它时 SDMBench 因路径失配整体不可用，排除逻辑是死代码。
DLPFC12_SLICE_IDS = ("151507", "151508", "151509", "151510", "151669", "151670",
                     "151671", "151672", "151673", "151674", "151675", "151676")


def is_visium_dlpfc(key: str) -> bool:
    k = key.lower()
    return "dlpfc" in k or any(sid in k for sid in DLPFC12_SLICE_IDS)


def available() -> list[dict]:
    """可用的注册数据集。纳入由"是否可用"决定，不由任何分数决定。"""
    import importlib
    mod = importlib.import_module("registry_availability")
    rows = []
    for bench, d in mod.registries().items():
        for key, meta in d.items():
            hit = None
            for pk in mod.PATH_KEYS:
                q = mod.resolve(meta.get(pk))
                if q and q.exists():
                    hit = q
                    break
            if hit is None:
                continue
            rows.append(dict(bench=bench, key=key, path=str(hit),
                             platform=meta.get("platform") or "?",
                             tissue=meta.get("tissue_type") or "?",
                             truth_col=meta.get("ground_truth_col"),
                             n_vars=meta.get("n_vars")))
    return rows


def eligible(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """排除已定稿覆盖的 Visium-DLPFC。其余全部纳入，不按分数挑选。

    返回 (可测, 已排除)。**非 h5ad 的数据集不静默丢弃**——估 K 器只接受
    h5ad，但这些数据集确实可用，必须带理由出现在结果里，否则读者无从
    分辨"没跑"和"不存在"。
    """
    out, skipped = [], []
    for r in rows:
        if is_visium_dlpfc(r["key"]):
            skipped.append({**r, "status": "excluded_visium_dlpfc12_已定稿"})
        elif r["path"].endswith(".h5ad"):
            out.append(r)
        else:
            skipped.append({**r, "status": "excluded_not_h5ad_需先转格式"})
    return out, skipped


def measure(row: dict) -> dict:
    """K̂（不读标注）与真值 K（仅事后对比）。参数一律默认，不得调整。"""
    import anndata as ad
    import numpy as np
    from trace_st.granularity import estimate_domain_count_from_h5ad

    rec = dict(row)
    # backed 模式：只取 obs 读真值列。全量读会与估 K 器内部的读取叠加，
    # 单片峰值本就接近机器上限。
    try:
        adata = ad.read_h5ad(row["path"], backed="r")
    except Exception as e:
        rec.update(status=f"load_failed: {type(e).__name__}")
        return rec
    rec["n_obs"], rec["n_vars_actual"] = int(adata.n_obs), int(adata.n_vars)

    col = row.get("truth_col")
    if not col or col not in adata.obs.columns:
        cands = [c for c in adata.obs.columns
                 if c.lower() in ("original_domain", "region", "layer", "ground_truth",
                                  "celltype", "cell_type", "annotation", "domain")]
        col = cands[0] if cands else None
    if col is None:
        rec.update(status="no_truth_column")
        return rec
    tv = adata.obs[col]
    k_true = int(tv[tv.notna() & (tv.astype(str) != "nan")].nunique())
    rec.update(truth_col_used=col, k_true=k_true)
    if k_true < 2:
        rec.update(status=f"truth has {k_true} classes")
        return rec

    try:                      # 估 K 前先放掉 obs 的句柄
        adata.file.close()
    except Exception:
        pass
    del adata

    t0 = time.time()
    try:
        est = estimate_domain_count_from_h5ad(row["path"], platform=str(row["platform"]))
    except Exception as e:
        rec.update(status=f"estimator_failed: {type(e).__name__}: {str(e)[:120]}")
        return rec
    rec["elapsed_sec"] = round(time.time() - t0, 1)
    if est is None:
        rec.update(status="estimator_returned_none")
        return rec
    kh = int(est.k_hat)
    rec.update(status="ok", k_hat=kh, diff=kh - k_true,
               direction="命中" if kh == k_true else ("低估" if kh < k_true else "高估"))

    # 诊断量：区分"方法在这个平台上确实是这个行为"与"这个数根本不是估计值"。
    # 估计器本来就返回这些，先前的版本把它们丢了，只留 k_hat——
    # 于是一个撞到上限的兜底值和一个判据真正触发的估计值长得一模一样。
    d = est.to_dict()
    bs = d.get("bound_sensitivity") or {}
    rec.update(
        rule_fired=bs.get("rule_fired"),        # False ⇒ k_hat 是撞 k_max 后的兜底，不是估计
        bound_sensitivity=bs,
        search_range=d.get("search_range"),     # 是否触发过 expand_until_fired 放宽
        ladder=d.get("ladder"),
        gap_curve=d.get("gap_curve"),
        admissibility=d.get("admissibility"),   # 与"同基因、无共表达"的零模型对照
        resolution_context=d.get("resolution_context"),  # 该平台分辨率下 k_hat 与区域级标注是否可比
    )
    return rec


def adjudicate(rows: list[dict]) -> dict:
    done = [r for r in rows if r.get("status") == "ok"]
    off = [r for r in done if r["direction"] != "命中"]
    M = len(off)
    under = sum(1 for r in off if r["direction"] == "低估")
    frac = under / M if M else float("nan")
    if M == 0:
        verdict, label = "无偏差样本", "全部命中，无法判定方向"
    elif frac >= 0.8:
        verdict, label = "X1", "单边偏低是判据的普遍性质"
    elif frac > 0.2:
        verdict, label = "X2", "双向偏差 —— 单边性是 Visium 局部现象，已定稿结论适用范围须收窄"
    else:
        verdict, label = "X3", "反而偏高 —— 原机制解释在非 Visium 上不成立，须重新分析"
    return dict(n_ok=len(done), M=M, under=under, over=M - under,
                under_fraction=frac, verdict=verdict, label=label,
                sample_warning=(M < 10))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="只列纳入范围，不执行")
    ap.add_argument("--shard", default="0/1",
                    help="分片 i/n：本进程只测 rank%%n==i 的数据集。"
                         "估计器确定性（KMeans/PCA 均固定 random_state，见 "
                         "src/trace_st/granularity/domain_count.py:153/158/322），"
                         "各片互不影响，分片纯属并行执行，不改变任何一片的 K̂。")
    ap.add_argument("--merge", action="store_true", help="只合并各分片结果并裁决")
    ap.add_argument("--only-resolution", default=None,
                    help="只测该分辨率的数据集（spot / cellular）。"
                         "分辨率由 trace_st.granularity.resolution_context 按平台给出，"
                         "是数据的既有属性，与任何结果无关。见预注册修订 4。")
    args = ap.parse_args()

    rows, skipped = eligible(available())
    # 按细胞数降序排 rank，再轮转分片：两片巨型数据（~20 万 / ~16 万细胞）
    # 占总量四成，必须分到不同进程并发，否则墙钟被它们锁死。
    # 排序只影响"谁先跑"，不影响任何一片的结果。
    import anndata as _ad

    def _n_obs(r):
        try:
            a = _ad.read_h5ad(r["path"], backed="r")
            n = int(a.n_obs)
            a.file.close()
            return n
        except Exception:
            return 0

    rows.sort(key=_n_obs, reverse=True)

    if args.only_resolution:
        from trace_st.granularity.domain_count import resolution_context
        want = args.only_resolution
        keep, dropped = [], []
        for r in rows:
            res = (resolution_context(str(r["platform"]), 8) or {}).get("resolution")
            (keep if res == want else dropped).append({**r, "platform_resolution": res})
        skipped.extend({**r, "status": f"excluded_resolution_{r['platform_resolution']}_范畴不可比"}
                       for r in dropped)
        rows = keep
    print(f"纳入 {len(rows)} 个数据集（可用 且 非 Visium-DLPFC；不按分数挑选）")
    print(f"带理由排除 {len(skipped)} 个：{dict(Counter(r['status'] for r in skipped))}\n")
    by = Counter(r["platform"] for r in rows)
    print(f"平台分布: {dict(by)}")
    print(f"组织分布: {dict(Counter(r['tissue'] for r in rows))}\n")
    if args.list:
        for r in rows:
            print(f"  {r['bench']:<13}{r['key']:<32}{r['platform']:<13}{r['tissue']}")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    per = OUT / "per_dataset"
    per.mkdir(exist_ok=True)

    def _collect() -> list[dict]:
        """汇总各分片写下的单片结果。"""
        out = []
        for f in sorted(per.glob("*.json")):
            try:
                out.append(json.loads(f.read_text(encoding="utf-8")))
            except Exception:
                pass
        return out

    if args.merge:
        done = _collect()
        print(f"合并 {len(done)} 个单片结果\n")
        (OUT / "raw.json").write_text(
            json.dumps(done, indent=2, ensure_ascii=False), encoding="utf-8")
        done.extend(skipped)
        v = adjudicate(done)
        _emit(done, v)
        return 0

    si, sn = (int(x) for x in args.shard.split("/"))
    # 分片归属已按细胞数降序定 rank（两片巨型数据因此落入不同进程）。
    # 但每个分片内部改为从小到大跑：每片的总工作量不变，墙钟基本不变，
    # 而诊断量（rule_fired / admissibility / resolution_context）几分钟内
    # 就能积累出来，支持修订 3.3 的 n=8 检查点，而不必等最大的那片跑完。
    rows = [(i, r) for i, r in enumerate(rows, 1) if i % sn == si]
    rows.reverse()
    # 断点续跑 + 分片：单片结果各写一个文件，进程间不共享状态，无需加锁。
    for i, r in rows:
        dst = per / f"{r['key']}.json"
        if dst.exists():
            continue
        print(f"[分片{si}] [rank {i}/39] {r['key']} ({r['platform']}) ...", flush=True)
        rec = measure(r)
        dst.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        if rec.get("status") == "ok":
            print(f"      真值K={rec['k_true']}  K̂={rec['k_hat']}  "
                  f"{rec['direction']}  {rec['elapsed_sec']}s", flush=True)
        else:
            print(f"      跳过: {rec.get('status')}", flush=True)

    print(f"\n[分片{si}] 本分片完成。汇总请运行 --merge", flush=True)
    return 0


def _emit(done: list[dict], v: dict) -> int:
    print("\n" + "=" * 78)
    print(f"{'数据集':<32}{'平台':<13}{'真值K':>6}{'K̂':>5}{'差':>6}  方向")
    print("-" * 78)
    for r in done:
        if r.get("status") != "ok":
            continue
        print(f"{r['key'][:30]:<32}{r['platform'][:11]:<13}{r['k_true']:>6}"
              f"{r['k_hat']:>5}{r['diff']:>+6}  {r['direction']}")
    print("-" * 78)
    print(f"\n成功测量 {v['n_ok']} 个；其中偏差样本 M={v['M']}"
          f"（低估 {v['under']} / 高估 {v['over']}）")
    if v["M"]:
        print(f"低估占比 {v['under_fraction']:.1%}")
    print(f"\n判定: {v['verdict']} —— {v['label']}")
    if v["sample_warning"]:
        print("⚠ 偏差样本 M < 10，样本量不足以区分 X1 与 X2；"
              "按预注册照常报告，不得扩大数据集去凑。")

    print("\n按平台分组（辅助报告，不作为判准）：")
    g = defaultdict(list)
    for r in done:
        if r.get("status") == "ok":
            g[r["platform"]].append(r)
    for p, rs in sorted(g.items()):
        c = Counter(x["direction"] for x in rs)
        mae = sum(abs(x["diff"]) for x in rs) / len(rs)
        print(f"  {p:<14}n={len(rs):<4}命中 {c['命中']:<3}低估 {c['低估']:<3}"
              f"高估 {c['高估']:<3}平均绝对误差 {mae:.2f}")

    collapse = [r for r in done if r.get("k_hat") == 2]
    print(f"\nK̂=2 塌缩出现 {len(collapse)} 次"
          + (f": {[r['key'] for r in collapse]}" if collapse else ""))

    (OUT / "VERDICT.json").write_text(
        json.dumps({"prereg": "docs/tier2/prereg/blind_k_cross_platform.md",
                    "verdict": v, "rows": done}, indent=2, ensure_ascii=False),
        encoding="utf-8")
    print(f"\nwritten: {(OUT / 'VERDICT.json').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
