"""验证 demo 数据集可用（主路径或 fallback 均可）。"""
import anndata as ad
import pytest

# dataset_helper 在 scripts/ 下，需要动态添加路径
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from dataset_helper import get_demo_dataset_path


def test_demo_dataset_exists():
    """demo 数据集文件存在（covid19 或 PBMC fallback）。"""
    path, is_fallback = get_demo_dataset_path()
    assert path.exists(), f"Dataset not found at {path}"
    assert path.stat().st_size > 0, f"Dataset file is empty: {path}"
    if is_fallback:
        print(f"⚠️  Using FALLBACK dataset: {path}")
    else:
        size_mb = path.stat().st_size / (1024 * 1024)
        assert size_mb > 100, f"covid19.h5ad too small: {size_mb:.1f}MB (expected >100MB)"
        print(f"Using PRIMARY dataset: {path} ({size_mb:.1f}MB)")


def test_demo_dataset_loadable():
    """demo 数据集可以用 anndata 读取且非空。"""
    path, is_fallback = get_demo_dataset_path()
    adata = ad.read_h5ad(path)
    assert adata.shape[0] > 0, f"Dataset has 0 cells: {path}"
    assert adata.shape[1] > 0, f"Dataset has 0 genes: {path}"
    print(f"Dataset loaded: {adata.shape[0]} cells x {adata.shape[1]} genes")
