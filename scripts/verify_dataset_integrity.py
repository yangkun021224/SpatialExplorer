#!/usr/bin/env python
"""数据集完整性校验：每个文件真的打开一遍，记录形状与关键字段。

只报事实，不修不改。用法：
    python scripts/verify_dataset_integrity.py <目录或文件> [更多...] --out <csv>
"""
from __future__ import annotations
import argparse, sys, traceback
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

SPATIAL_KEYS = ("spatial", "X_spatial", "coord", "spatial_coord")
LABEL_HINTS  = ("layer", "label", "celltype", "cell_type", "domain", "region",
                "ground_truth", "annotation", "cluster", "Region", "Layer", "classification")
# 基因级真值（SVG 的真值在 var 上，不是 obs）
VAR_TRUTH_HINTS = ("spatial_var", "is_svg", "svg", "truth", "label")


def probe_h5ad(p: Path) -> dict:
    import anndata as ad
    a = ad.read_h5ad(p, backed="r")
    try:
        obsm = list(a.obsm.keys())
        obs = list(a.obs.columns)
        spatial = [k for k in obsm if any(s.lower() in k.lower() for s in SPATIAL_KEYS)]
        if not spatial:
            low = {c.lower(): c for c in obs}
            for a_, b_ in (("x", "y"), ("x_array", "y_array"), ("array_row", "array_col"),
                           ("x4", "x5"), ("imagerow", "imagecol"), ("row", "col")):
                if a_ in low and b_ in low:
                    spatial = [f"obs:{low[a_]}/{low[b_]}"]
                    break
        _n = lambda c: c.lower().replace(" ", "_")
        labels = [c for c in obs if any(_n(h) in _n(c) for h in LABEL_HINTS)]
        n_lab = None
        if labels:
            try:
                n_lab = int(a.obs[labels[0]].nunique(dropna=True))
            except Exception:
                pass
        var_truth = [c for c in a.var.columns
                     if any(h.lower() == c.lower() for h in VAR_TRUTH_HINTS)]
        n_pos = None
        if var_truth:
            try:
                n_pos = int(pd.to_numeric(a.var[var_truth[0]], errors="coerce").fillna(0).astype(bool).sum())
            except Exception:
                pass
        truth = labels[0] if labels else (f"var:{var_truth[0]}" if var_truth else "")
        # 无空间坐标 + 有细胞类型标注 + 基因数很大 => scRNA 参考文件，不是空间数据集
        if not spatial:
            st = "参考_scRNA" if (labels and a.n_vars > 5000) else "✗无空间坐标"
        elif not truth:
            st = "✗无真值列"
        else:
            st = "OK"
        return {"n_obs": int(a.n_obs), "n_vars": int(a.n_vars),
                "spatial_key": spatial[0] if spatial else "",
                "truth_col": truth,
                "n_classes": n_lab if labels else n_pos,
                "obsm": ";".join(obsm)[:80], "status": st}
    finally:
        try: a.file.close()
        except Exception: pass


def probe_csv(p: Path) -> dict:
    d = pd.read_csv(p, nrows=5)
    n = sum(1 for _ in p.open("rb")) - 1
    return {"n_obs": n, "n_vars": int(d.shape[1]), "spatial_key": "", "truth_col": "",
            "n_classes": None, "obsm": ";".join(map(str, d.columns[:4])), "status": "OK_csv"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out", default="")
    ap.add_argument("--label", default="")
    a = ap.parse_args()

    files: list[Path] = []
    for s in a.paths:
        p = Path(s)
        if p.is_dir():
            files += sorted([q for q in p.rglob("*") if q.suffix in {".h5ad", ".csv"} and q.is_file()])
        elif p.is_file():
            files.append(p)
        else:
            print(f"  ✗ 路径不存在: {s}")

    OUTPUT_DIRS = ("IntergrationRe", "IntegrationRe", "Result", "results", "Results")
    skipped_outputs = [p for p in files if any(d in p.parts for d in OUTPUT_DIRS)]
    files = [p for p in files if p not in skipped_outputs]
    if skipped_outputs:
        print(f"  （跳过 {len(skipped_outputs)} 个方法输出文件，不属原始数据）")
    rows = []
    for p in files:
        try:
            rel = p.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            rel = p.as_posix()
        rec = {"function": a.label, "file": rel, "bytes": p.stat().st_size}
        try:
            rec |= (probe_h5ad(p) if p.suffix == ".h5ad" else probe_csv(p))
        except Exception as e:
            rec |= {"status": f"✗失败: {type(e).__name__}: {str(e)[:90]}",
                    "n_obs": None, "n_vars": None, "spatial_key": "", "truth_col": "",
                    "n_classes": None, "obsm": ""}
        rows.append(rec)
        mark = "✗ " if rec["status"].startswith("✗") else "  "
        print(f"{mark}{p.name:<50} {str(rec['n_obs']):>8} × {str(rec['n_vars']):<7}"
              f" {str(rec['truth_col'])[:22]:<22} {str(rec['n_classes'] or ''):>6}  {rec['status'][:34]}")

    df = pd.DataFrame(rows)
    bad = df[df.status.str.startswith("✗")]
    ok = int(df.status.str.startswith("OK").sum())
    ref = int((df.status == "参考_scRNA").sum())
    print(f"\n  共 {len(df)} 个：空间数据集 OK {ok} / scRNA 参考 {ref} / 失败 {len(bad)}")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(a.out, index=False, encoding="utf-8-sig")
        print(f"  写入 {a.out}")
    return 1 if len(bad) else 0


if __name__ == "__main__":
    raise SystemExit(main())
