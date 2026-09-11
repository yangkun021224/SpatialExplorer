#!/usr/bin/env python3
"""The pre-registered test in docs/tier2/prereg_veto_count_vs_ari.md.

Within one platform, does the number of genes that beat their own spatial null
track the section's blind ARI? Supported: rho > 0 and p < 0.05. Not supported:
anything else. No subsetting, no outlier removal, no alternative statistic --
the criteria were fixed before the twelve counts were complete, and the document
records that eight of them had already been seen when the hypothesis was written.

Ground truth enters only as the score on the x axis. Nothing here decides
anything, and nothing upstream read it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]

# Blind per-slice ARI, verbatim from Paper_Writing/00_shared/02_verified_numbers.md
# (the frozen run19 figures behind Fig 2b). Recorded here so the test cannot
# silently drift with a re-run.
BLIND_ARI = {
    "dlpfc151507_visium": 0.492, "dlpfc151508_visium": 0.497,
    "dlpfc151509_visium": 0.510, "dlpfc151510_visium": 0.481,
    "dlpfc151669_visium": 0.683, "dlpfc151670_visium": 0.591,
    "dlpfc151671_visium": 0.643, "dlpfc151672_visium": 0.671,
    "dlpfc151673_visium": 0.633, "dlpfc151674_visium": 0.602,
    "dlpfc151675_visium": 0.600, "dlpfc151676_visium": 0.573,
}

rows = []
for run, ari in sorted(BLIND_ARI.items()):
    sidecar = ROOT / "outputs/final_19_benchmark" / run / "trace_st_rank_veto.v1.json"
    if not sidecar.exists():
        print(f"missing: {run}")
        continue
    payload = json.loads(sidecar.read_text())
    svg = payload["svg"]
    rows.append({
        "run": run,
        "blind_ari": ari,
        "supported": int(svg["n_supported_genes"]),
        "examined": int(svg["n_genes_examined"]),
        "fraction": round(int(svg["n_supported_genes"]) / int(svg["n_genes_examined"]), 4),
        "n_spots": payload.get("n_spots_used") or payload.get("n_spots_total"),
    })

frame = pd.DataFrame(rows)
if len(frame) < len(BLIND_ARI):
    raise SystemExit(f"only {len(frame)} of {len(BLIND_ARI)} sections present; "
                     "the pre-registered unit is all twelve -- not running a partial test")

print(frame.to_string(index=False))
rho, p = spearmanr(frame["supported"], frame["blind_ari"])
verdict = "SUPPORTED" if (rho > 0 and p < 0.05) else "NOT SUPPORTED"
print(f"\npre-registered test: Spearman rho = {rho:.3f}, p = {p:.4f}, n = {len(frame)}")
print(f"criterion was rho > 0 and p < 0.05  ->  {verdict}")

# Reported alongside, NOT part of the criterion: the same correlation on the
# supported fraction, and on spot count, so a depth confound is visible rather
# than argued about. Declared as a known confound in the pre-registration.
rho_f, p_f = spearmanr(frame["fraction"], frame["blind_ari"])
rho_n, p_n = spearmanr(frame["n_spots"], frame["blind_ari"])
rho_sn, p_sn = spearmanr(frame["supported"], frame["n_spots"])
print(f"\nnot part of the criterion, reported for completeness:")
print(f"  fraction vs ARI      rho = {rho_f:+.3f}  p = {p_f:.4f}")
print(f"  n_spots  vs ARI      rho = {rho_n:+.3f}  p = {p_n:.4f}")
print(f"  supported vs n_spots rho = {rho_sn:+.3f}  p = {p_sn:.4f}")

out = ROOT / "outputs/trace_st_veto/prereg_count_vs_ari.csv"
out.parent.mkdir(parents=True, exist_ok=True)
frame.to_csv(out, index=False)
print(f"\nwrote {out}")
