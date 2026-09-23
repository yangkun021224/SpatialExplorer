#!/usr/bin/env python3
"""What is this benchmark's own noise floor?

A control run turned up something larger than the question it was asked. Running
`stagate` twice with the SAME code and the SAME seed produced 2089 of 3611 labels
different, ARI 0.6845 between the two runs; `banksy` 2128 different, ARI 0.6778.
The tools are not deterministic at a fixed seed.

Every comparison this project has made -- including tonight's diagnosis that the
four-tool pool costs 0.026 against the run19 baseline -- is a difference between
numbers whose own repeat-to-repeat spread was never measured. A 0.026 gap means
nothing until the spread is known.

So: fix the seed, run each tool N times, and report the spread of ARI against
truth. Then state what difference in a 12-slice mean is distinguishable from
noise. Truth is opened only to score; it decides nothing.
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
for p in ("src", ".", "baselines/runners", "scripts"):
    sys.path.insert(0, str(ROOT / p))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import adjusted_rand_score  # noqa: E402

SLICES = ["dlpfc151507_visium", "dlpfc151669_visium", "dlpfc151673_visium"]
TOOLS = ["graphst", "stagate", "banksy", "novae"]
N_REPEATS = 5
FIXED_SEED = 0
RUN = ROOT / "outputs/run20_trace_st_20260913"


def main() -> int:
    import anndata as ad
    from baselines.runners._common import set_seed
    from score_blind_run import TRUTH_COLS

    cells = []
    for key in SLICES:
        cache = RUN / key / "data" / "adata_cache.h5ad"
        if not cache.exists():
            continue
        a = ad.read_h5ad(cache)
        tcol = next((c for c in TRUTH_COLS if c in a.obs.columns), None)
        if tcol is None:
            continue
        truth = a.obs[tcol].astype(str).values
        k = int(pd.Series(truth).nunique())
        base = a.copy()
        del a
        for tool in TOOLS:
            mod = __import__(f"baselines.runners.{tool}_runner", fromlist=["run"])
            aris, pair, labs, t0 = [], [], [], time.time()
            for _ in range(N_REPEATS):
                try:
                    set_seed(FIXED_SEED)          # identical every repeat
                    a2 = base.copy()
                    col, _ = mod.run(a2, n_clusters=k, seed=FIXED_SEED)
                    lab = a2.obs[col].astype(str).values
                    labs.append(lab)
                    aris.append(float(adjusted_rand_score(truth, lab)))
                    del a2
                except Exception as e:
                    print(f"  {key} {tool}: FAILED {type(e).__name__}: {str(e)[:70]}")
            if len(labs) < 2:
                continue
            for i in range(len(labs)):
                for j in range(i + 1, len(labs)):
                    pair.append(float(adjusted_rand_score(labs[i], labs[j])))
            cell = dict(slice=key, tool=tool, n=len(aris),
                        ari_mean=round(float(np.mean(aris)), 4),
                        ari_sd=round(float(np.std(aris, ddof=1)), 4),
                        ari_min=round(float(min(aris)), 4),
                        ari_max=round(float(max(aris)), 4),
                        ari_range=round(float(max(aris) - min(aris)), 4),
                        pairwise_ari_between_repeats=round(float(np.mean(pair)), 4),
                        seconds=round(time.time() - t0, 1))
            cells.append(cell)
            print(f"  {key:<22}{tool:<9} ARI {cell['ari_mean']:.4f} "
                  f"±{cell['ari_sd']:.4f}  range={cell['ari_range']:.4f}  "
                  f"重复间ARI={cell['pairwise_ari_between_repeats']:.4f}  "
                  f"({cell['seconds']}s)")
        del base

    print(f"\n{'slice':<22}{'tool':<9}{'ARI均值':>9}{'SD':>8}{'极差':>8}{'重复间ARI':>11}")
    for c in cells:
        print(f"{c['slice'][:22]:<22}{c['tool']:<9}{c['ari_mean']:>9.4f}"
              f"{c['ari_sd']:>8.4f}{c['ari_range']:>8.4f}"
              f"{c['pairwise_ari_between_repeats']:>11.4f}")

    summary = {}
    if cells:
        sds = [c["ari_sd"] for c in cells]
        summary["per_cell_sd_median"] = round(float(np.median(sds)), 4)
        summary["per_cell_sd_max"] = round(float(max(sds)), 4)
        # A 12-slice mean averages 12 independent per-slice draws.
        summary["se_of_a_12_slice_mean_median_sd"] = round(
            float(np.median(sds) / np.sqrt(12)), 4)
        summary["min_detectable_diff_2se"] = round(
            float(2 * np.median(sds) / np.sqrt(12)), 4)
        summary["note"] = (
            "A difference between two 12-slice means smaller than "
            "min_detectable_diff_2se is not distinguishable from this noise.")
    print()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    dest = ROOT / "outputs/noise_floor_probe.json"
    dest.write_text(json.dumps({"cells": cells, "summary": summary}, indent=2))
    print(f"written: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
