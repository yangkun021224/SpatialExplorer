#!/usr/bin/env python3
"""What the merged gates change about what the system is willing to claim.

Two gates were added to the spatial-domain confidence path: the rank veto, which
can drop a level when the chosen partition fails controls built from itself, and
the calibration-domain check, which stops the frozen PAS threshold from firing
on sections it was never fitted on. Both only ever lower a level.

This recomputes the label for every retained run19 section under the old rules
and the new ones and prints the difference, so the accounting is a measurement
rather than a claim. Nothing here re-runs a tool or touches a benchmark metric;
ARI, accuracy and JSD are untouched by construction, because selection happens
before either gate is consulted.

Run: PYTHONPATH=src python scripts/trace_st_confidence_delta.py
"""

from __future__ import annotations

import argparse
import csv
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import anndata  # noqa: E402
import numpy as np  # noqa: E402

from spatial_explorer.agent_runtime.calibration_domain import (  # noqa: E402
    applicability, findings_token as calibration_token)
from spatial_explorer.agent_runtime.core8_report import (  # noqa: E402
    _SDD_PAS_CAP_MEDIUM_ABOVE, score_function_confidence)
from spatial_explorer.agent_runtime.rank_veto import (  # noqa: E402
    evaluate_chosen_partition, findings_token as veto_token)

ap = argparse.ArgumentParser()
ap.add_argument("--root", default="outputs/final_19_benchmark")
ap.add_argument("--out", default="outputs/trace_st_veto/confidence_delta.csv")
args = ap.parse_args()


def chosen_column(run: Path) -> str | None:
    """The column the blind selection actually picked, read from the run log."""
    log = run.parent / f"{run.name}.log"
    if not log.is_file():
        return None
    import re
    hits = re.findall(r"Best domain col: '([^']+)'", log.read_text(errors="ignore"))
    return hits[-1] if hits else None


def blind_pas(adata, column: str) -> float | None:
    from spatial_explorer.ground_truth import compute_pas
    value = compute_pas(adata.obs[column].astype(str).values,
                        np.asarray(adata.obsm["spatial"]))
    return float(value["pas"]) if isinstance(value, dict) and value.get("pas") is not None else None


def step(*fragments: str) -> dict:
    return {"skill_category": "spatial_domain_detection", "status": "completed",
            "validation": {"validated": True, "evidence_grounded": True},
            "findings": "".join(f for f in fragments if f)}


rows = []
for run in sorted(p for p in (ROOT / args.root).iterdir() if p.is_dir()):
    cache = run / "data" / "adata_cache.h5ad"
    column = chosen_column(run)
    if not cache.is_file() or not column:
        continue
    start = time.time()
    adata = anndata.read_h5ad(cache)
    if column not in adata.obs.columns:
        del adata
        continue

    try:
        pas = blind_pas(adata, column)
    except Exception:
        pas = None
    pas_token = f"\nSDD_BLIND_PAS={pas:.4f}\n" if pas is not None else ""

    verdict = evaluate_chosen_partition(adata, column)
    domain = applicability(run.name)

    before = score_function_confidence(step(pas_token))
    after = score_function_confidence(
        step(pas_token, calibration_token(domain), veto_token(verdict)))

    rows.append({
        "run": run.name,
        "chosen_column": column,
        "n_spots": int(adata.n_obs),
        "blind_pas": round(pas, 4) if pas is not None else None,
        "pas_above_tau": (pas > _SDD_PAS_CAP_MEDIUM_ABOVE) if pas is not None else None,
        "calibration_state": domain["state"],
        "veto_state": ("indeterminate" if verdict and verdict.get("indeterminate")
                       else "pass" if verdict and verdict["passed"]
                       else "fail" if verdict else "cannot_judge"),
        "veto_repeats": (f"{verdict['repeat_passes']}/{verdict['repeats']}"
                         if verdict else None),
        "supported_domains": (f"{verdict['n_supported_domains']}/{verdict['n_domains']}"
                              if verdict else None),
        "level_before": before["level"],
        "level_after": after["level"],
        "changed": before["level"] != after["level"],
        "seconds": round(time.time() - start, 1),
    })
    print(f"{run.name:<32}{column:<17}{rows[-1]['calibration_state']:<20}"
          f"{rows[-1]['veto_state']:<14}{before['level']:>7} -> {after['level']:<7}"
          f"{rows[-1]['seconds']:>6.0f}s", flush=True)
    del adata

if rows:
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    order = {"failed": 0, "low": 1, "medium": 2, "high": 3}
    moved = [r for r in rows if r["changed"]]
    raised = [r for r in moved if order[r["level_after"]] > order[r["level_before"]]]
    print(f"\n{len(rows)} sections; {len(moved)} labels moved, {len(raised)} of them upward")
    if raised:
        # Both gates are drop-only by construction, so this must be empty. If it
        # is not, the accounting has caught a bug rather than reporting a result.
        print("!! a gate raised a level, which neither gate is allowed to do:")
        for r in raised:
            print(f"   {r['run']}: {r['level_before']} -> {r['level_after']}")
    print(f"wrote {out}")
