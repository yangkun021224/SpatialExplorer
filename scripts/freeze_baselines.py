#!/usr/bin/env python
"""把**已确认**的基线指标与其原始出处钉死：出快照（--write）或复查（默认）。

钉死的是"数字 + 出处文件的 sha256"。之后任何一方被改动、移动或删除，复查立刻报出来。

范围由 FROZEN 控制，**只放已经把原始数据集收集齐、且数字逐格核过的功能**。
其余功能的靶值文件仍在 data/targets/ 下，但尚未冻结——数据集还没收完，
现在钉死等于把没确认的东西当成已确认。收一个、核一个、加一个。
"""
from __future__ import annotations
import argparse, glob, hashlib, json, os, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data/targets/BASELINE_FREEZE.json"

# 已确认、可冻结的功能。加入条件：原始数据集齐 + 数字对着论文图/表逐格核过。
FROZEN = {
    "cell_communication": {
        "confirmed": "2026-09-22",
        "note": "9/9 原始数据集齐；189 条靶值，Fig3B/S33B/S36B/S37B 四张图逐格人工复核一致",
        "extra_sources": ["data/functions/cci/baseline/gb2026_cci_values.csv"],
    },
    "deconvolution": {
        "confirmed": "2026-09-22",
        "note": ("换用 SpatialBenchmarking(QuKunLab) 32 个模拟数据集：真值随数据发布于 "
                 "uns['density']，32/32 逐个核验（整数计数/非负/无空行/归一化行和=1）；"
                 "基线 22,984 条来自仓库原始结果 CSV，等级 raw_result_csv。"
                 "旧 seqFISH+/MERFISH 真值三处查证均未发布，已标 benchmark_unavailable。"),
        "extra_sources": [
            "data/functions/deconv/baseline/SpatialBenchmarking_Figure4/JS.csv",
            "data/functions/deconv/baseline/SpatialBenchmarking_Figure4/RMSE.csv",
            "data/functions/deconv/baseline/SpatialBenchmarking_Figure4/PCC.csv",
            "data/functions/deconv/baseline/SpatialBenchmarking_Figure4/SSIM.csv",
        ],
    },
    "sdd": {
        "confirmed": "2026-09-22",
        "note": ("123 个基线数据集逐条对上本地文件，120 在盘（清单 data/targets/sdd_dataset_manifest.csv）；"
                 "真缺 1 个 mouse_VISp（SDMBench 2.5% 基线）；NAR2025 的 151670/151672 缺矩阵但另有三份完整副本。"
                 "DLPFC-12 主对比所需数据全在，K 与文献一致。靶值逐条对注册表：NAR2025 GraphST 0.545000 完全一致，"
                 "BenchmarkST 0.557217 vs 0.557226（舍入差 9e-6）。"),
        "extra_sources": ["data/targets/sdd_dataset_manifest.csv"],
    },
    "svg": {
        "confirmed": "2026-09-22",
        "note": ("50/50 数据集逐个打开验过（真值 var['spatial_var']）；1362 条靶值对补充表 MOESM2 逐格核对："
                 "逐方法逐数据集 1334/1334 一致，方法均值 28/28 一致，源表 66 格缺值原样剔除。"),
        "extra_sources": ["data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx"],
    },
    "cell_type_annotation": {
        "confirmed": "2026-09-22",
        "note": ("只用 MERFISH 下丘脑：STAMapper 86.3% / scANVI 72.6% / RCTD 67.3%，Fig 4a 图上印的精确值，"
                 "对原图复核一致。视网膜靶值（Fig 3a 箱线图目测 ~0.90）标为 excluded_estimate_only，"
                 "不参与对比——用户 2026-09-22 决定。"),
        "extra_sources": ["data/functions/celltype/baseline/CellType_Annotation_Metrics.xlsx"],
    },
}
# 领域内无竞赛基准，不冻结
NOT_YET = ["gene_regulatory_network", "pathway_enrichment", "quality_control"]


def sha(p: Path, buf: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(buf):
            h.update(chunk)
    return h.hexdigest()


def collect() -> dict:
    snap: dict = {"generated": "2026-09-22", "functions": {}, "sources": {}, "registry": {}}

    for f in sorted(glob.glob(str(ROOT / "data/targets/*/*_target_to_beat.csv"))):
        fn = Path(f).parent.name
        if fn not in FROZEN:
            continue
        d = pd.read_csv(f)
        rel = Path(f).relative_to(ROOT).as_posix()
        snap["functions"][fn] = {
            "targets_file": rel,
            "targets_sha256": sha(Path(f)),
            "n_targets": int(len(d)),
            "n_with_value": int(d.target_value.notna().sum()),
            "status": {k: int(v) for k, v in d.comparison_status.value_counts().items()},
            "provenance": sorted(d.source_file.dropna().unique().tolist()),
            "confirmed": FROZEN[fn]["confirmed"],
            "note": FROZEN[fn]["note"],
        }
    snap["not_yet_frozen"] = {k: "原始数据集未收集完，待收齐并核对后再冻结" for k in NOT_YET}

    seen: set[str] = set()
    for fn in snap["functions"].values():
        seen.update(fn["provenance"])
    for fn in FROZEN.values():
        seen.update(fn.get("extra_sources", []))
    for rel in sorted(seen):
        p = ROOT / rel
        snap["sources"][rel] = {"sha256": sha(p), "bytes": p.stat().st_size} if p.is_file() \
            else {"sha256": None, "bytes": None, "MISSING": True}
    regp = ROOT / "outputs/baseline_registry.csv"
    if regp.is_file():
        r = pd.read_csv(regp)
        r = r[r.benchmark.isin(["GB2026_CCI", "SpatialBenchmarking", "SVG_Li2025",
                                "SDMBench", "iSTBench", "NAR2025", "BenchmarkST"])]   # 只冻结已确认部分
        snap["registry"] = {"scope": "已冻结功能对应的全部来源", "n_rows": int(len(r)),
                            "per_tier": {k: int(v) for k, v in r.evidence_tier.value_counts().items()}}
    return snap


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="写入/更新快照（默认只复查）")
    a = ap.parse_args()
    now = collect()

    if a.write:
        SNAP.write_text(json.dumps(now, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已钉死 -> {SNAP.relative_to(ROOT)}")
        print(f"  已冻结功能: {list(now['functions'])}")
        print(f"  靶值 {sum(v['n_targets'] for v in now['functions'].values())} 条，"
              f"出处文件 {len(now['sources'])} 个，注册表({now['registry'].get('scope')}) {now['registry'].get('n_rows')} 条")
        print(f"  未冻结（数据集未收完）: {NOT_YET}")
        return 0

    if not SNAP.is_file():
        print(f"无快照，先跑 --write");  return 2
    old = json.loads(SNAP.read_text(encoding="utf-8"))
    bad = []
    for rel, v in old["sources"].items():
        n = now["sources"].get(rel)
        if n is None:                      bad.append(f"出处不在清单内: {rel}")
        elif n.get("MISSING"):             bad.append(f"出处文件丢失:   {rel}")
        elif n["sha256"] != v["sha256"]:   bad.append(f"出处文件被改动: {rel}")
    for fn, v in old["functions"].items():
        n = now["functions"].get(fn)
        if n is None:                              bad.append(f"功能靶值表丢失: {fn}")
        elif n["targets_sha256"] != v["targets_sha256"]:
            bad.append(f"靶值表被改动: {fn} ({v['n_targets']} -> {n['n_targets']} 条)")
    if old.get("registry") and now.get("registry"):
        if now["registry"]["n_rows"] != old["registry"]["n_rows"]:
            bad.append(f"注册表条数变化: {old['registry']['n_rows']} -> {now['registry']['n_rows']}")
    if bad:
        print("基线冻结校验 FAIL:")
        for b in bad: print("   ", b)
        return 1
    print(f"基线冻结校验 PASS：已冻结 {list(old['functions'])}，"
          f"{len(old['sources'])} 个出处文件、注册表 {old['registry'].get('n_rows')} 条，全部未变。")
    print(f"  未冻结（数据集未收完）: {list(old.get('not_yet_frozen', {}))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
