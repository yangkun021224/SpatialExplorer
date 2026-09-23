#!/usr/bin/env python3
"""把项目里已有的 scRNA 参考与配受体库定位成一份索引。

存在的理由：这两类资源决定 cell_type / deconvolution 能否脱离 blocked、
cell_communication 能否脱离 proxy。它们一直在 `data/datasets/` 里，
但分散在按功能重组过的深层目录和工具 zip 内部，两次都被误判成"项目里没有"。
把位置固化下来，下次直接读索引，不再靠现场搜索。

输出 outputs/resource_index.json，同时打印人可读的表。

    python scripts/build_resource_index.py
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# 配受体库：(工具 zip, zip 内路径, 物种, 格式)
LR_IN_ZIP = [
    ("Cell_Communication/tools/COMMOT-main.zip",
     "COMMOT-main/commot/preprocessing/_data/LRdatabase/CellChat/CellChatDB.ligrec.human.csv",
     "human", "csv"),
    ("Cell_Communication/tools/COMMOT-main.zip",
     "COMMOT-main/commot/preprocessing/_data/LRdatabase/CellChat/CellChatDB.ligrec.mouse.csv",
     "mouse", "csv"),
    ("Cell_Communication/tools/COMMOT-main.zip",
     "COMMOT-main/commot/preprocessing/_data/LRdatabase/CellChat/CellChatDB.ligrec.zebrafish.csv",
     "zebrafish", "csv"),
    ("Cell_Communication/tools/COMMOT-main.zip",
     "COMMOT-main/commot/preprocessing/_data/LRdatabase/CellPhoneDB_v4.0/CellPhoneDBv4.0.human.csv",
     "human", "csv"),
    ("Cell_Communication/tools/COMMOT-main.zip",
     "COMMOT-main/commot/preprocessing/_data/LRdatabase/CellPhoneDB_v4.0/CellPhoneDBv4.0.mouse.csv",
     "mouse", "csv"),
    ("Cell_Communication/tools/CellphoneDB-master.zip",
     "CellphoneDB-master/NatureProtocols2024_case_studies/v5.0.0/interaction_input.csv",
     "human", "csv (v5.0.0, 需配 gene/protein/complex_input)"),
    ("Cell_Communication/tools/CellChat-main.zip",
     "CellChat-main/data/CellChatDB.human.rda", "human", "rda (需 R 读取)"),
    ("Cell_Communication/tools/CellChat-main.zip",
     "CellChat-main/data/CellChatDB.mouse.rda", "mouse", "rda (需 R 读取)"),
]

# scRNA 参考：路径里带 scRNA/ reference 等标志，且不在 __MACOSX 等垃圾目录下
REF_HINTS = ("/scrna/", "reference", "_sc.h5ad", "_scrna")
REF_EXCLUDE = ("__macosx", "/._", "/derived/")


def find_references() -> list[dict]:
    out = []
    for p in sorted(DATA.rglob("*.h5ad")):
        s = str(p).lower()
        if any(x in s for x in REF_EXCLUDE):
            continue
        if not any(h in s for h in REF_HINTS):
            continue
        try:
            size = p.stat().st_size
        except OSError:
            continue
        out.append({"path": str(p.relative_to(ROOT)), "size_mb": round(size / 2**20, 1)})
    return out


def find_lr() -> list[dict]:
    out = []
    for rel, inner, species, fmt in LR_IN_ZIP:
        z = DATA / "datasets" / rel
        present = False
        if z.is_file():
            try:
                with zipfile.ZipFile(z) as zf:
                    present = inner in zf.namelist()
            except zipfile.BadZipFile:
                present = False
        out.append({"archive": str(z.relative_to(ROOT)), "member": inner,
                    "species": species, "format": fmt, "present": present})
    return out


def main() -> int:
    refs, lrs = find_references(), find_lr()

    print(f"## scRNA 参考图谱  ({len(refs)} 个)\n")
    print(f"{'大小(MB)':>10}  路径")
    print("-" * 92)
    for r in sorted(refs, key=lambda r: -r["size_mb"]):
        print(f"{r['size_mb']:>10}  {r['path']}")

    print(f"\n\n## 配受体库  ({sum(l['present'] for l in lrs)}/{len(lrs)} 可用)\n")
    print(f"{'物种':<11}{'格式':<34}{'在位':<6}zip 内路径")
    print("-" * 110)
    for l in lrs:
        print(f"{l['species']:<11}{l['format']:<34}{'✓' if l['present'] else '✗':<6}"
              f"{l['member'][-66:]}")

    print("\n提示：COMMOT 包里的 CSV 最直接——CellChat 与 CellPhoneDB v4.0 都已转成"
          "现成的两列表，人/鼠/斑马鱼齐全，不需要在 R 里解 .rda。")

    out = ROOT / "outputs/resource_index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"scrna_references": refs, "ligand_receptor": lrs},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
