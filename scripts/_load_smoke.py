"""Load-only smoke: verify _load_data succeeds for one dataset, print shape + GT coverage.

Usage: python scripts/_load_smoke.py <dataset_name>
Exits 0 on success, 1 on failure. Does NOT invoke the LLM agent.
"""
import os
import sys
import traceback

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _REPO_ROOT)
sys.path.insert(0, os.path.join(_REPO_ROOT, "src"))
sys.path.insert(0, os.path.join(_REPO_ROOT, "vendored"))

from run_agent import _load_data, DATASETS  # noqa: E402


def main() -> int:
    ds_name = sys.argv[1]
    print(f"[smoke] loading dataset={ds_name}")
    try:
        result = _load_data(ds_name, clean_obs=True)
    except Exception:
        print(f"[smoke] FAIL: _load_data raised for {ds_name}")
        traceback.print_exc()
        return 1

    # _load_data returns a tuple; unpack defensively (signature: path, summary, gt_col[, ...])
    h5ad_path = result[0] if isinstance(result, tuple) else result
    print(f"[smoke] _load_data returned: {type(result)}; first={h5ad_path}")

    import scanpy as sc

    gt_col = DATASETS[ds_name].get("ground_truth_col")
    try:
        adata = sc.read_h5ad(str(h5ad_path))
    except Exception:
        print(f"[smoke] WARN: could not re-read {h5ad_path}; relying on _load_data success only")
        print(f"[smoke] PASS (load returned without error) dataset={ds_name}")
        return 0

    print(f"[smoke] adata shape: {adata.shape} (n_obs x n_vars)")
    print(f"[smoke] obs columns: {list(adata.obs.columns)[:25]}")
    if gt_col:
        if gt_col in adata.obs.columns:
            n_valid = adata.obs[gt_col].notna().sum()
            n_classes = adata.obs[gt_col].dropna().nunique()
            print(f"[smoke] GT col '{gt_col}': {n_valid}/{len(adata)} labeled, "
                  f"{n_classes} classes")
        else:
            print(f"[smoke] WARN: configured GT col '{gt_col}' NOT in obs")
    print(f"[smoke] PASS dataset={ds_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
