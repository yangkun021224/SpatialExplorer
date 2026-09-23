#!/usr/bin/env python3
"""Adjudicate docs/tier2/prereg/member_agreement_gating.md against a finished run.

Written BEFORE the run produced a single score, so the rule cannot be shaped by
what the numbers turn out to be. The three conditions below are transcribed from
the prereg; changing one means amending that document, not editing this file
quietly.

  1. rank recovery   median Spearman rho(blind_rank, true_rank) >= 0.5 over
                     slices with >= 3 members, with at most one slice at rho < 0.
  2. anti-family     among slices where exactly ONE of the GNN pair {graphst,
                     stagate} is in the true top two, the blind statistic must
                     not lift both of them into its own top two on more than
                     2/3 of them. graphst and stagate agree 0.6428 on
                     dlpfc151673, far above any other pair; if the statistic is
                     really measuring family resemblance it will keep them
                     together exactly when it should not.
  3. counterfactual  (PROXY -- see prereg section 7) an equal-weight vs an
                     agreement-weighted consensus built from the member columns
                     that were persisted. The 48 partitions the live consensus
                     actually pooled were not saved, so this is a 4-partition
                     stand-in and is labelled as one everywhere it appears.

The blind statistic reads only the partitions. Truth is opened afterwards, to
score the question, and feeds nothing.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from scipy.stats import spearmanr
from sklearn.metrics import adjusted_rand_score as ari

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

GNN_FAMILY = ("graphst_domains", "stagate_domains")
MIN_MEMBERS = 3
RHO_MEDIAN_FLOOR = 0.5
MAX_NEGATIVE_SLICES = 1
FAMILY_REJECT_FRACTION = 2 / 3
MAX_SINGLE_SLICE_DROP = 0.05
# A verdict on one slice is not a verdict. The dry run on a single section came
# back ACCEPT with n=1, which says nothing about anything; the queue is expected
# to yield ~14 four-member slices, so a floor of 8 cannot change the outcome --
# it only stops the adjudicator from announcing one it has not earned.
MIN_SLICES_FOR_A_VERDICT = 8


def _mean_agreement(labels: dict[str, np.ndarray]) -> dict[str, float]:
    """Each member's mean ARI against the others. Reads no truth."""
    names = list(labels)
    return {
        a: float(np.mean([ari(labels[a], labels[b]) for b in names if b != a]))
        for a in names
    }


def _consensus(parts: list[np.ndarray], k: int,
               weights: list[float] | None = None) -> np.ndarray:
    """Co-association consensus, optionally weighted. Same shape as the live one."""
    n = len(parts[0])
    w = [1.0] * len(parts) if weights is None else list(weights)
    total = float(sum(w)) or 1.0
    C = np.zeros((n, n), dtype=np.float32)
    for p, wi in zip(parts, w):
        codes = pd.Categorical(p).codes
        C += (codes[:, None] == codes[None, :]).astype(np.float32) * (wi / total)
    np.fill_diagonal(C, 1.0)
    d = np.clip(1.0 - C, 0.0, None)
    np.fill_diagonal(d, 0.0)
    return fcluster(linkage(squareform(d, checks=False), "average"), k, "maxclust")


def adjudicate(run_dir: Path, truth_map: dict[str, str]) -> dict:
    from score_blind_run import score as score_run  # reuse the blind scorer

    slices = []
    for done in sorted(run_dir.glob("*.DONE")):
        key = done.stem
        d = run_dir / key
        if not (d / "data" / "adata_cache.h5ad").exists():
            slices.append({"dataset": key, "skipped": "no cache"})
            continue
        try:
            r = score_run(d, truth_map.get(key))
        except SystemExit as e:
            slices.append({"dataset": key, "skipped": str(e)})
            continue
        true_ari = {row["column"]: row["ari"] for row in r["rows"]}
        members = [c for c in true_ari if c != "consensus_domains"]
        if len(members) < MIN_MEMBERS:
            slices.append({"dataset": key, "n_members": len(members),
                           "skipped": f"only {len(members)} members"})
            continue

        import anndata as ad
        a = ad.read_h5ad(d / "data" / "adata_cache.h5ad")
        labels = {c: a.obs[c].astype(str).values for c in members}
        blind = _mean_agreement(labels)

        names = sorted(members)
        rho, p = spearmanr([blind[c] for c in names], [true_ari[c] for c in names])

        true_top2 = sorted(true_ari, key=lambda c: -true_ari[c])
        true_top2 = [c for c in true_top2 if c != "consensus_domains"][:2]
        blind_top2 = sorted(blind, key=lambda c: -blind[c])[:2]
        fam_in_true = sum(1 for c in GNN_FAMILY if c in true_top2)
        fam_in_blind = sum(1 for c in GNN_FAMILY if c in blind_top2)

        # condition 3, proxy: 4-partition ensemble from the persisted columns
        # The live consensus cut at its own k; the proxy must cut at the same one,
        # or the comparison is between two different granularities rather than two
        # weightings. members[0] was an arbitrary member column -- a tool that
        # returned a different count would have silently changed the question.
        _kcol = ("consensus_domains" if "consensus_domains" in a.obs.columns
                 else sorted(members)[0])
        k = int(pd.Series(a.obs[_kcol].astype(str)).nunique())
        parts = [labels[c] for c in names]
        truth = r.get("truth_values")
        mask = r.get("scored_mask")
        proxy = {}
        if truth is not None and mask is not None:
            eq = _consensus(parts, k)
            wt = _consensus(parts, k, [blind[c] for c in names])
            # Same mask score_blind_run used, so these numbers sit on the same
            # footing as the per-column ARIs printed beside them.
            m = np.asarray(mask, dtype=bool)
            proxy = {"equal_weight_ari": round(float(ari(truth[m], eq[m])), 4),
                     "agreement_weighted_ari": round(float(ari(truth[m], wt[m])), 4)}
            proxy["delta"] = round(proxy["agreement_weighted_ari"]
                                   - proxy["equal_weight_ari"], 4)
        del a

        slices.append({
            "dataset": key, "n_members": len(members),
            "blind_mean_agreement": {c: round(blind[c], 4) for c in names},
            "true_ari": {c: round(true_ari[c], 4) for c in names},
            "consensus_ari": round(true_ari.get("consensus_domains", float("nan")), 4),
            "member_mean_ari": round(float(np.mean([true_ari[c] for c in names])), 4),
            "best_member_ari": round(float(max(true_ari[c] for c in names)), 4),
            "rho": None if np.isnan(rho) else round(float(rho), 4),
            "rho_p": None if np.isnan(p) else round(float(p), 4),
            "true_top2": true_top2, "blind_top2": blind_top2,
            "gnn_family_in_true_top2": fam_in_true,
            "gnn_family_in_blind_top2": fam_in_blind,
            "proxy_counterfactual": proxy,
        })

    scored = [s for s in slices if s.get("rho") is not None]
    rhos = [s["rho"] for s in scored]
    c1 = {
        "n_slices": len(scored),
        "median_rho": round(float(np.median(rhos)), 4) if rhos else None,
        "n_negative": sum(1 for x in rhos if x < 0),
        "min_slices_required": MIN_SLICES_FOR_A_VERDICT,
        "passed": (None if len(rhos) < MIN_SLICES_FOR_A_VERDICT
                   else (float(np.median(rhos)) >= RHO_MEDIAN_FLOOR
                         and sum(1 for x in rhos if x < 0) <= MAX_NEGATIVE_SLICES)),
    }
    # condition 2 looks only where the family SPLITS in truth
    split = [s for s in scored if s["gnn_family_in_true_top2"] == 1]
    kept_together = [s for s in split if s["gnn_family_in_blind_top2"] == 2]
    c2 = {
        "n_slices_where_family_splits_in_truth": len(split),
        "n_of_those_where_blind_keeps_both": len(kept_together),
        "fraction": round(len(kept_together) / len(split), 4) if split else None,
        # No splitting slice is no evidence of innocence: the condition cannot
        # clear the statistic it was written to test, so it abstains.
        "passed": None if not split
                  else (len(kept_together) / len(split)) <= FAMILY_REJECT_FRACTION,
    }
    deltas = [s["proxy_counterfactual"]["delta"] for s in scored
              if s.get("proxy_counterfactual")]
    c3 = {
        "PROXY": "4 persisted member columns, NOT the 48 partitions the live "
                 "consensus pooled -- see prereg section 7",
        "n_slices": len(deltas),
        "median_delta": round(float(np.median(deltas)), 4) if deltas else None,
        "worst_drop": round(float(min(deltas)), 4) if deltas else None,
        "passed": (None if len(deltas) < MIN_SLICES_FOR_A_VERDICT
                   else (float(np.median(deltas)) >= 0.0
                         and float(min(deltas)) >= -MAX_SINGLE_SLICE_DROP)),
    }
    # Condition 2 abstains when no slice splits the GNN pair in truth. Letting
    # ACCEPT through on that abstention would clear the statistic on conditions 1
    # and 3 alone -- and condition 2 exists precisely because 1 and 3 cannot tell
    # "ranks members correctly" from "rewards family resemblance". An untested
    # confound is not an absent one, so the verdict says so instead of passing.
    if c1["passed"] is None or c3["passed"] is None:
        verdict = "INCONCLUSIVE (too few qualifying slices)"
    elif c2["passed"] is False:
        verdict = "REJECT"
    elif not (c1["passed"] and c3["passed"]):
        verdict = "REJECT"
    elif c2["passed"] is None:
        verdict = ("ACCEPT-WITH-CONFOUND-UNTESTED (no slice splits the GNN pair "
                   "in truth, so the family-resemblance explanation was never "
                   "put at risk -- do not deploy weighting on this alone)")
    else:
        verdict = "ACCEPT"
    return {"run_dir": str(run_dir), "slices": slices,
            "condition_1_rank_recovery": c1,
            "condition_2_anti_family": c2,
            "condition_3_counterfactual_proxy": c3,
            "verdict": verdict,
            "prereg": "docs/tier2/prereg/member_agreement_gating.md"}


def _truth_map() -> dict[str, str]:
    from run_agent import DATASETS
    return {k: v.get("h5ad_path") for k, v in DATASETS.items()}


if __name__ == "__main__":
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        os.environ.get("RUN19_OUT") or (ROOT / "outputs/run20_trace_st_20260913"))
    res = adjudicate(run, _truth_map())
    dest = run / "member_agreement_adjudication.json"
    dest.write_text(json.dumps(res, indent=2))
    for s in res["slices"]:
        if s.get("skipped"):
            print(f"{s['dataset']:<32} skipped: {s['skipped']}")
            continue
        print(f"{s['dataset']:<32} rho={s['rho']:>7} "
              f"consensus={s['consensus_ari']:>7} best={s['best_member_ari']:>7} "
              f"mean={s['member_mean_ari']:>7}")
    print()
    for key in ("condition_1_rank_recovery", "condition_2_anti_family",
                "condition_3_counterfactual_proxy"):
        print(f"{key}: {json.dumps(res[key])}")
    print(f"\nVERDICT: {res['verdict']}   (rule: {res['prereg']})")
    print(f"written: {dest}")
