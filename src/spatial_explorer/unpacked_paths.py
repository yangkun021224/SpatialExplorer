"""解包目录的路径解析。

`data/derived/unpacked_benchmarks/` 下的一级目录名形如

    013_BenchmarkST_HER2_Positive_Breast_Tumors_<hash>

末尾 `<hash>` 由**源档案的路径**算出。归档目录在一次按功能重组时从
`data/datasets/<Benchmark>/` 移到了 `data/datasets/SDD/<Benchmark>/`，
路径一变 hash 就变，于是各注册表里写死的旧 hash 全部对不上——尽管
解出来的文件逐字节相同。

二级目录（`X__extracted_<hash>`）的 hash 由内层档案自身的名字算出，
不随外层路径变化，所以只需在一级目录上放宽。

`resolve_unpacked()` 按"序号_基准_档案名"前缀匹配，忽略末尾 hash，
且只在前缀唯一命中时接受——命中 0 个或多个就原样返回，不猜。

2026-09-22 起档案改为解在 `data/benchmarks/<基准>/` 下与压缩包同名的目录里
（`X.zip → X/`），旧的 `unpacked_benchmarks/` 已不存在。`_relocated()` 把旧路径
映射过去：一级目录去掉序号与 hash 后按名字匹配新目录，内层 `X__extracted_<hash>`
对应 `X`；同样只接受唯一命中。包名本身有歧义的（SPACEL 的 `data.zip`）在
`_RELOCATED_OVERRIDES` 里写明。

注册表与 `scripts/registry_availability.py` 必须共用本函数：
可用性检查若走另一套解析，就会报告流水线其实打不开的数据集。
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UNPACKED_ROOT = PROJECT_ROOT / "data" / "derived" / "unpacked_benchmarks"
BENCHMARKS_ROOT = PROJECT_ROOT / "data" / "benchmarks"

# 一级目录名 -> 新位置（相对 BENCHMARKS_ROOT）。只放按名字无法唯一确定的。
_RELOCATED_OVERRIDES = {
    ("BenchmarkST", "021_BenchmarkST_data"): (
        "benchmarkst/data/BenchmarkST_dataset/Scripts and data for paper titled SPACEL "
        "characterizing spatial transcriptome architectures by deep-learning/data"
    ),
}


def _slug(name: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "_", name).strip("_")


@lru_cache(maxsize=None)
def _dirs_by_slug(bench_dir: str) -> dict[str, tuple[Path, ...]]:
    """新位置下各目录按 slug 分组（只看目录，深度 ≤ 5，结果缓存）。"""
    root = BENCHMARKS_ROOT / bench_dir
    groups: dict[str, list[Path]] = {}
    if not root.is_dir():
        return {}
    base_depth = len(root.parts)
    for dirpath, dirnames, _ in os.walk(root):
        depth = len(Path(dirpath).parts) - base_depth
        if depth >= 5:
            dirnames[:] = []
        for d in dirnames:
            groups.setdefault(_slug(d), []).append(Path(dirpath) / d)
    return {k: tuple(v) for k, v in groups.items()}


def _relocated(bench: str, stamped: str, rest: tuple[str, ...]) -> Path | None:
    """旧 unpacked_benchmarks 路径 -> 2026-09-22 重新解包后的位置；不唯一就返回 None。"""
    stem = stamped.rsplit("_", 1)[0]                      # 去掉末尾 hash
    override = _RELOCATED_OVERRIDES.get((bench, stem))
    if override:
        base = BENCHMARKS_ROOT / override
    else:
        m = re.match(r"^\d+_" + re.escape(bench) + r"_(.+)$", stem)
        if not m:
            return None
        hits = _dirs_by_slug(bench.lower()).get(m.group(1), ())
        if len(hits) != 1:
            return None
        base = hits[0]
    inner = [re.sub(r"__extracted_[0-9a-f]+$", "", part) for part in rest]
    candidate = base.joinpath(*inner)
    return candidate if candidate.exists() else None


def resolve_unpacked(path: str | Path) -> Path:
    """把 unpacked_benchmarks 下的路径解析到磁盘上真实存在的文件。

    路径已存在，或不在 unpacked_benchmarks 下，或前缀无法唯一命中时，
    原样返回 —— 调用方照常会拿到一个不存在的路径并据此报错。
    """
    p = Path(path)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    if p.exists():
        return p

    try:
        rel = p.relative_to(UNPACKED_ROOT)
    except ValueError:
        return p
    parts = rel.parts
    if len(parts) < 2:
        return p

    bench, stamped = parts[0], parts[1]
    stem = stamped.rsplit("_", 1)[0]  # 去掉末尾 hash
    base = UNPACKED_ROOT / bench
    if not base.is_dir():
        moved = _relocated(bench, stamped, parts[2:])
        return moved if moved is not None else p

    matches = [
        d for d in base.iterdir()
        if d.is_dir() and d.name.rsplit("_", 1)[0] == stem
    ]
    if len(matches) != 1:
        return p

    candidate = matches[0].joinpath(*parts[2:])
    return candidate if candidate.exists() else p


def resolve_unpacked_rel(path: str | Path) -> str:
    """同 `resolve_unpacked()`，但保持"相对仓库根"的字符串形式。

    多数注册表与 core5 常量的既有契约是相对路径（见各模块 docstring），
    换成绝对路径会改变调用方行为，所以这里解析完再折回相对。
    """
    resolved = resolve_unpacked(path)
    try:
        return str(resolved.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(resolved)
