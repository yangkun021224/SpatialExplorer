"""Regression: quick_validate must not false-positive on string-object obs.

A unique-per-cell ``barcode`` column is object dtype (pandas stores plain
strings as object) but anndata serialises it fine. Flagging every object
column as a blocking OBJECT_DTYPE issue ("will fail h5ad write") triggered an
unnecessary DataAnalyst LLM fix loop on real MERFISH runs. Only genuinely
non-serialisable (mixed / real python-object) columns should block.
"""

from __future__ import annotations

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.data_io.quick_validate import quick_validate


def _adata(obs: pd.DataFrame) -> ad.AnnData:
    n = len(obs)
    X = np.abs(np.random.RandomState(0).randn(n, 60)).astype("float32")
    a = ad.AnnData(X=X, obs=obs.reset_index(drop=True))
    a.obsm["spatial"] = np.random.RandomState(1).rand(n, 2) * 100.0
    return a


def test_string_object_barcode_not_flagged():
    a = _adata(pd.DataFrame({"barcode": [f"cell_{i}" for i in range(200)]}))
    r = quick_validate(a)
    assert r.passed
    assert not any("OBJECT_DTYPE" in i for i in r.issues)


def test_mixed_object_column_flagged():
    a = _adata(pd.DataFrame({"mixed": [1 if i % 2 else "x" for i in range(200)]}))
    r = quick_validate(a)
    assert any("OBJECT_DTYPE" in i for i in r.issues)


def test_string_with_nan_object_is_safe():
    vals = [f"r{i}" if i % 3 else np.nan for i in range(200)]
    a = _adata(pd.DataFrame({"region": pd.Series(vals, dtype=object)}))
    r = quick_validate(a)
    assert not any("OBJECT_DTYPE" in i for i in r.issues)


def test_genuine_python_objects_flagged():
    a = _adata(pd.DataFrame({"payload": pd.Series([{"k": i} for i in range(200)], dtype=object)}))
    r = quick_validate(a)
    assert any("OBJECT_DTYPE" in i for i in r.issues)
