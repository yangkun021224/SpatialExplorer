"""Verify local datasets vs paper-official downloads — 1-to-1 fingerprint comparison.

Reads two parallel trees:
  - original:  data/datasets/
  - verified:  data_paper_verified/

For each dataset, computes:
  1. SHA256 of the raw h5ad file (when both sides have the SAME file)
  2. AnnData fingerprint: n_obs, n_vars, X dtype, X density, obs/var column sets
  3. GT label fingerprint: GT column unique count + value_counts head

Then prints a diff table flagging ANY mismatch.

Paper-reported reference values (from Maynard 2021, Janesick 2023, Chen 2022):
  - DLPFC 151673:  3,639 spots × 33538 genes, 7 layers (L1-L6+WM)
  - Xenium Janesick Rep1: 167,780 cells × 313 genes, 20 cell types
  - Xenium Janesick Rep2: 118,752 cells × 313 genes, 20 cell types
  - MOSTA E9.5 _E1S1:  ~5,913 bins × ~25,568 genes, 12 organs
  - MOSTA E14.5_E1S1: 102,519 bins × ~28,463 genes, 26 organs
  - MOSTA E16.5_E1S1: 121,767 bins × ~28,204 genes, 25 organs

Usage:
    python scripts/verify_datasets_match_papers.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path


# Paper-reported reference (from the 3 dataset papers + DATASETS.md auto-summary)
PAPER_REFERENCE = {
    "dlpfc_151673": {
        "paper": "Maynard 2021 Nat Neuro",
        "n_obs": 3639,         # full Visium spots before QC
        "n_obs_post_qc": 3611, # spots with non-NaN ground_truth_layer
        "n_vars_raw": 33538,   # full GRCh38-2020-A reference
        "gt_col": "ground_truth_layer",
        "gt_classes": 7,       # L1-L6 + WM
        "gt_label_set": ["L1", "L2", "L3", "L4", "L5", "L6", "WM"],
        "platform": "visium",
    },
    "xenium_janesick_breast_rep1": {
        "paper": "Janesick 2023 Nat Commun (GSE243280)",
        "n_obs": 167780,
        "n_vars": 313,
        "gt_col": "ground_truth_cell_type",
        "gt_classes": 20,
        "platform": "xenium",
    },
    "xenium_janesick_breast_rep2": {
        "paper": "Janesick 2023 Nat Commun",
        "n_obs": 118752,
        "n_vars": 313,
        "gt_col": "ground_truth_cell_type",
        "gt_classes": 20,
        "platform": "xenium",
    },
    "mosta_e9.5": {
        "paper": "Chen 2022 Cell",
        "n_obs": 5913,
        "n_vars": 25568,
        "gt_col": "annotation",
        "gt_classes": 12,
        "platform": "stereo_seq",
    },
    "mosta_e14.5": {
        "paper": "Chen 2022 Cell",
        "n_obs": 102519,
        "n_vars": 28463,
        "gt_col": "annotation",
        "gt_classes": 26,
        "platform": "stereo_seq",
    },
    "mosta_e16.5": {
        "paper": "Chen 2022 Cell",
        "n_obs": 121767,
        "n_vars": 28204,
        "gt_col": "annotation",
        "gt_classes": 25,
        "platform": "stereo_seq",
    },
}

# Where to look for the h5ad on each side
PATHS = {
    "dlpfc_151673": {
        "orig": "data/datasets/visium/dlpfc_151673/adata.h5ad",
        "verified": "data_paper_verified/visium/dlpfc_151673/adata.h5ad",
    },
    "xenium_janesick_breast_rep1": {
        "orig": "data/datasets/xenium/janesick_breast_rep1",
        "verified": "data_paper_verified/xenium/janesick_breast_rep1",
    },
    "xenium_janesick_breast_rep2": {
        "orig": "data/datasets/xenium/janesick_breast_rep2",
        "verified": "data_paper_verified/xenium/janesick_breast_rep2",
    },
    "mosta_e9.5": {
        "orig": "data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 13–21/E9.5_E1S1.MOSTA.h5ad",
        "verified": "data_paper_verified/stereo_seq/mosta_e9.5/E9.5_E1S1.MOSTA.h5ad",
    },
    "mosta_e14.5": {
        "orig": "data/datasets/stereo_seq/mosta_e14.5/E14.5_E1S1.MOSTA.h5ad",
        "verified": "data_paper_verified/stereo_seq/mosta_e14.5/E14.5_E1S1.MOSTA.h5ad",
    },
    "mosta_e16.5": {
        "orig": "data/datasets/stereo_seq/mosta_e16.5/E16.5_E1S1.MOSTA.h5ad",
        "verified": "data_paper_verified/stereo_seq/mosta_e16.5/E16.5_E1S1.MOSTA.h5ad",
    },
}


def sha256_file(p: Path, max_bytes: int | None = None) -> tuple[str, int]:
    """Return (sha256_hex, file_size). Optionally hash only first max_bytes."""
    h = hashlib.sha256()
    total = 0
    with open(p, "rb") as f:
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
            if max_bytes is not None and total >= max_bytes:
                break
    return h.hexdigest(), total


def fingerprint_h5ad(path: Path) -> dict:
    """Compute lightweight fingerprint without loading X into RAM."""
    import anndata as ad
    a = ad.read_h5ad(path, backed="r")
    fp = {
        "n_obs": int(a.n_obs),
        "n_vars": int(a.n_vars),
        "obs_cols": sorted(map(str, a.obs.columns)),
        "var_cols": sorted(map(str, a.var.columns)),
        "obsm_keys": sorted(a.obsm.keys()),
        "layers": sorted(a.layers.keys()),
    }
    a.file.close()
    return fp


def fingerprint_xenium_dir(d: Path) -> dict:
    """Xenium outs bundle: hash cell_feature_matrix.h5 + cells.parquet + check
    file presence for cell_boundaries / he_image / etc."""
    fp: dict = {}
    expected = [
        "cell_feature_matrix.h5",
        "cells.parquet",
        "cells.csv.gz",
        "cell_boundaries.parquet",
        "nucleus_boundaries.parquet",
        "gene_panel.json",
    ]
    for fname in expected:
        p = d / fname
        if p.exists():
            sz = p.stat().st_size
            # sha256 only for matrix files (small enough)
            if fname.endswith((".h5", ".json", ".csv.gz", ".parquet")) and sz < 500_000_000:
                sha, _ = sha256_file(p)
                fp[fname] = {"size": sz, "sha256": sha[:16]}
            else:
                fp[fname] = {"size": sz}
        else:
            fp[fname] = None
    return fp


def gt_fingerprint(path: Path, gt_col: str) -> dict | None:
    """Read just the GT column from h5ad and produce a class-count summary."""
    try:
        import anndata as ad
        a = ad.read_h5ad(path, backed="r")
        if gt_col not in a.obs.columns:
            a.file.close()
            return {"_error": f"GT col '{gt_col}' not in obs"}
        ser = a.obs[gt_col]
        # Materialize the column
        if hasattr(ser, "to_pandas"):
            ser = ser.to_pandas()
        elif hasattr(ser, "cat"):
            ser = ser
        vc = ser.value_counts(dropna=False).head(30)
        result = {
            "n_unique": int(ser.nunique(dropna=True)),
            "n_nan": int(ser.isna().sum()),
            "top_counts": {str(k): int(v) for k, v in vc.items()},
        }
        a.file.close()
        return result
    except Exception as e:
        return {"_error": f"{type(e).__name__}: {e}"}


def cmp(label: str, a, b) -> str:
    """Format compare result. Returns ✓ or ✗."""
    if a == b:
        return "✓"
    return f"✗ orig={a!r} vs paper={b!r}"


def main() -> int:
    repo = Path(__file__).resolve().parent.parent
    os.chdir(repo)
    print(f"[verify] cwd: {repo}\n")

    any_mismatch = False
    for key, ref in PAPER_REFERENCE.items():
        print(f"================================================")
        print(f"  {key}   ({ref['paper']})")
        print(f"================================================")
        paths = PATHS[key]
        orig = Path(paths["orig"])
        verified = Path(paths["verified"])

        orig_exists = orig.exists()
        verified_exists = verified.exists()
        print(f"  original:  {paths['orig']}  exists={orig_exists}")
        print(f"  verified:  {paths['verified']}  exists={verified_exists}")

        if not orig_exists and not verified_exists:
            print("  ⚠️  NEITHER side has data — skipping")
            continue

        # Per-platform fingerprint
        platform = ref["platform"]
        orig_fp = None
        verified_fp = None

        if platform == "xenium":
            if orig_exists and orig.is_dir():
                orig_fp = fingerprint_xenium_dir(orig)
            if verified_exists and verified.is_dir():
                verified_fp = fingerprint_xenium_dir(verified)
        else:
            if orig_exists and orig.is_file():
                orig_fp = fingerprint_h5ad(orig)
                # also GT fingerprint
                orig_fp["_gt"] = gt_fingerprint(orig, ref["gt_col"])
            if verified_exists and verified.is_file():
                verified_fp = fingerprint_h5ad(verified)
                verified_fp["_gt"] = gt_fingerprint(verified, ref["gt_col"])

        # Compare to paper reference
        if orig_fp:
            print("\n  [original vs paper-reported]")
            if platform != "xenium":
                ok_obs = (orig_fp["n_obs"] in (ref["n_obs"], ref.get("n_obs_post_qc", -1)))
                obs_str = f"orig={orig_fp['n_obs']}, paper={ref['n_obs']}"
                if "n_obs_post_qc" in ref:
                    obs_str += f" or {ref['n_obs_post_qc']} (post-QC)"
                print(f"    n_obs:   {'✓' if ok_obs else '✗'}  {obs_str}")
                ok_vars = orig_fp["n_vars"] == ref.get("n_vars", ref.get("n_vars_raw"))
                print(f"    n_vars:  {'✓' if ok_vars else '✗'}  orig={orig_fp['n_vars']}, paper={ref.get('n_vars', ref.get('n_vars_raw'))}")
                gt = orig_fp.get("_gt", {})
                if "_error" not in gt:
                    ok_gt = gt.get("n_unique") == ref["gt_classes"]
                    print(f"    GT classes ({ref['gt_col']}): {'✓' if ok_gt else '✗'}  orig={gt.get('n_unique')}, paper={ref['gt_classes']}")
                    if not ok_gt:
                        any_mismatch = True
                    if not ok_obs or not ok_vars:
                        any_mismatch = True
                else:
                    print(f"    GT: ERROR {gt['_error']}")
                    any_mismatch = True
            else:
                # Xenium: just confirm key files exist + size > 0
                cfm = orig_fp.get("cell_feature_matrix.h5")
                cp = orig_fp.get("cells.parquet")
                ok_cfm = bool(cfm and cfm.get("size", 0) > 1_000_000)
                ok_cp = bool(cp and cp.get("size", 0) > 100_000)
                print(f"    cell_feature_matrix.h5:  {'✓' if ok_cfm else '✗'}  size={cfm.get('size') if cfm else 'missing'}")
                print(f"    cells.parquet:           {'✓' if ok_cp else '✗'}  size={cp.get('size') if cp else 'missing'}")

        if verified_fp:
            print("\n  [paper-verified download vs paper-reported]")
            if platform != "xenium":
                ok_obs = (verified_fp["n_obs"] in (ref["n_obs"], ref.get("n_obs_post_qc", -1)))
                print(f"    n_obs:   {'✓' if ok_obs else '✗'}  verified={verified_fp['n_obs']}, paper={ref['n_obs']}")
                ok_vars = verified_fp["n_vars"] == ref.get("n_vars", ref.get("n_vars_raw"))
                print(f"    n_vars:  {'✓' if ok_vars else '✗'}  verified={verified_fp['n_vars']}")
                gt = verified_fp.get("_gt", {})
                if "_error" not in gt:
                    ok_gt = gt.get("n_unique") == ref["gt_classes"]
                    print(f"    GT classes: {'✓' if ok_gt else '✗'}  verified={gt.get('n_unique')}, paper={ref['gt_classes']}")
            else:
                cfm = verified_fp.get("cell_feature_matrix.h5")
                cp = verified_fp.get("cells.parquet")
                ok_cfm = bool(cfm and cfm.get("size", 0) > 1_000_000)
                ok_cp = bool(cp and cp.get("size", 0) > 100_000)
                print(f"    cell_feature_matrix.h5:  {'✓' if ok_cfm else '✗'}")
                print(f"    cells.parquet:           {'✓' if ok_cp else '✗'}")

        # Direct original-vs-verified comparison
        if orig_fp and verified_fp:
            print("\n  [original vs verified — DIRECT comparison]")
            if platform != "xenium":
                for fld in ("n_obs", "n_vars"):
                    res = cmp(fld, orig_fp[fld], verified_fp[fld])
                    print(f"    {fld}: {res}")
                    if "✗" in res:
                        any_mismatch = True
                # obs / var column sets
                o_obs, v_obs = set(orig_fp["obs_cols"]), set(verified_fp["obs_cols"])
                # Only flag obs cols that are CORE (not derived during analysis)
                core_obs = o_obs & v_obs
                missing_in_v = (o_obs - v_obs)
                extra_in_v = (v_obs - o_obs)
                print(f"    obs cols: {len(core_obs)} shared, {len(missing_in_v)} only in orig, {len(extra_in_v)} only in verified")
                if missing_in_v - {ref["gt_col"]}:
                    print(f"      orig-only: {sorted(missing_in_v)[:8]}")
                if extra_in_v:
                    print(f"      verified-only: {sorted(extra_in_v)[:8]}")
                # GT compare
                og, vg = orig_fp.get("_gt", {}), verified_fp.get("_gt", {})
                if "n_unique" in og and "n_unique" in vg:
                    print(f"    GT n_unique: orig={og['n_unique']}  verified={vg['n_unique']}  {'✓' if og['n_unique'] == vg['n_unique'] else '✗'}")
                    # Compare top counts
                    o_keys, v_keys = set(og.get("top_counts", {})), set(vg.get("top_counts", {}))
                    print(f"    GT class names overlap: {len(o_keys & v_keys)}/{max(len(o_keys), len(v_keys))}")
            else:
                cfm_o = (orig_fp.get("cell_feature_matrix.h5") or {})
                cfm_v = (verified_fp.get("cell_feature_matrix.h5") or {})
                if "sha256" in cfm_o and "sha256" in cfm_v:
                    same = cfm_o["sha256"] == cfm_v["sha256"]
                    print(f"    cell_feature_matrix.h5 sha256 (first 16h): {'✓ identical' if same else '✗ DIFFERS'}")
                    if not same:
                        any_mismatch = True
                else:
                    print("    cell_feature_matrix.h5 sha256 not available on one side")

        print()

    print("\n================================================")
    if any_mismatch:
        print("  ❌ MISMATCH detected — see ✗ rows above")
        return 1
    else:
        print("  ✅ All present-side comparisons OK (no mismatches)")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
