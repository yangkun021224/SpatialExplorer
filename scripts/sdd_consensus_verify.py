#!/usr/bin/env python3
"""Does a GraphST multi-seed consensus partition beat a single draw on DLPFC-12?

The pre-registration is docs/tier2/prereg/sdd_consensus_seeds.md and its
criteria were fixed before this ran: the consensus mean over all twelve
sections must exceed the current 0.5813, and consensus must be at least the
member mean on every one of the twelve, the same uniformity gate ct_consensus
used.

Why seeds rather than more tools: blind selection is already at oracle on 11 of
12 sections, so choosing better inside the pool is worth at most +0.003. A
consensus is not bounded by its best member, and GraphST's random_seed reaches
both the GNN and the mclust call, so N seeds give N genuinely different
partitions -- the STAMapper x5 and DSTG x N pattern this project has already
accepted twice.

best-of-N is never reported as a result. The member maximum appears only to show
the spread being collapsed, exactly as ct_consensus_verify does. Ground truth
scores and never decides: it is not consulted until every partition exists.

Usage: PYTHONPATH=src python scripts/sdd_consensus_verify.py [--n-seeds 5]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

import anndata as ad  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import adjusted_rand_score  # noqa: E402

OUT = REPO / "outputs/sdd_consensus"

# The frozen run19 per-slice blind ARI, for the before/after column only. Not
# used in any decision inside this script.
RUN19_BLIND = {
    "dlpfc151507_visium": 0.492, "dlpfc151508_visium": 0.497,
    "dlpfc151509_visium": 0.510, "dlpfc151510_visium": 0.481,
    "dlpfc151669_visium": 0.683, "dlpfc151670_visium": 0.591,
    "dlpfc151671_visium": 0.643, "dlpfc151672_visium": 0.671,
    "dlpfc151673_visium": 0.633, "dlpfc151674_visium": 0.602,
    "dlpfc151675_visium": 0.600, "dlpfc151676_visium": 0.573,
}

ap = argparse.ArgumentParser()
ap.add_argument("--n-seeds", type=int, default=5)
ap.add_argument("--only", default="")
ap.add_argument("--gt-col", default="")
args = ap.parse_args()
WANT = {n.strip() for n in args.only.split(",") if n.strip()}


def ground_truth_column(adata) -> str | None:
    """The annotated layer column, by the names run19 uses. Read only to score."""
    if args.gt_col and args.gt_col in adata.obs.columns:
        return args.gt_col
    for name in ("original_domain", "layer_guess_reordered", "layer_guess", "ground_truth",
                 "Region", "region", "annotation", "celltype", "spatialLIBD"):
        if name in adata.obs.columns:
            return name
    return None


def align_to(reference: np.ndarray, other: np.ndarray) -> np.ndarray:
    """Relabel ``other`` onto ``reference``'s label space by maximum overlap.

    Cluster ids are arbitrary names, so a vote across members is meaningless
    until the names are matched. Hungarian assignment on the contingency table
    is the standard way and does not look at truth.
    """
    from scipy.optimize import linear_sum_assignment
    ref_ids = sorted(set(reference))
    oth_ids = sorted(set(other))
    table = np.zeros((len(oth_ids), len(ref_ids)), dtype=float)
    for i, o in enumerate(oth_ids):
        mask = other == o
        for j, r in enumerate(ref_ids):
            table[i, j] = np.sum(reference[mask] == r)
    rows, cols = linear_sum_assignment(-table)
    mapping = {oth_ids[i]: ref_ids[j] for i, j in zip(rows, cols)}
    fallback = ref_ids[0]
    return np.array([mapping.get(o, fallback) for o in other])


def consensus_vote(members: list[np.ndarray]) -> np.ndarray:
    """Majority label per spot after aligning every member to the first."""
    reference = members[0]
    aligned = [reference] + [align_to(reference, m) for m in members[1:]]
    stacked = np.vstack(aligned)
    out = []
    for column in range(stacked.shape[1]):
        values, counts = np.unique(stacked[:, column], return_counts=True)
        out.append(values[int(np.argmax(counts))])
    return np.array(out)


OUT.mkdir(parents=True, exist_ok=True)
rows = []
for section in sorted(RUN19_BLIND):
    if WANT and section not in WANT:
        continue
    cache = REPO / "outputs/final_19_benchmark" / section / "data/adata_cache.h5ad"
    if not cache.is_file():
        print(f"{section}: no cache, skipped", flush=True)
        continue

    member_path = OUT / f"{section}_members.csv"
    adata = ad.read_h5ad(cache)
    gt_col = ground_truth_column(adata)
    if gt_col is None:
        print(f"{section}: no annotation column found -> cannot score, skipped", flush=True)
        del adata
        continue
    truth = adata.obs[gt_col].astype(str).to_numpy()
    keep = truth != "nan"
    n_clusters = int(pd.Series(truth[keep]).nunique())

    if member_path.is_file():
        members_df = pd.read_csv(member_path, index_col=0)
        print(f"{section}: reusing {members_df.shape[1]} cached members", flush=True)
    else:
        from run_baseline import run_graphst  # noqa: E402
        members = {}
        for seed in range(args.n_seeds):
            start = time.time()
            work = adata.copy()
            try:
                col, _tag = run_graphst(work, n_clusters=n_clusters, seed=seed)
                members[f"seed{seed}"] = work.obs[col].astype(str).to_numpy()
                print(f"  {section} seed{seed}: {time.time()-start:.0f}s", flush=True)
            except Exception as exc:
                print(f"  {section} seed{seed}: FAILED {type(exc).__name__}: {exc}", flush=True)
            del work
        if len(members) < 2:
            print(f"{section}: fewer than two members, skipped", flush=True)
            del adata
            continue
        members_df = pd.DataFrame(members, index=adata.obs_names)
        members_df.to_csv(member_path)

    member_arrays = [members_df[c].astype(str).to_numpy() for c in members_df.columns]
    consensus = consensus_vote(member_arrays)
    pd.Series(consensus, index=members_df.index).to_csv(OUT / f"{section}_consensus.csv")

    member_ari = [adjusted_rand_score(truth[keep], m[keep]) for m in member_arrays]
    consensus_ari = adjusted_rand_score(truth[keep], consensus[keep])
    rows.append({
        "section": section,
        "n_members": len(member_arrays),
        "n_clusters": n_clusters,
        "run19_blind_ari": RUN19_BLIND[section],
        "member_mean": round(statistics.mean(member_ari), 4),
        "member_median": round(statistics.median(member_ari), 4),
        "member_sd": round(statistics.pstdev(member_ari), 4) if len(member_ari) > 1 else 0.0,
        "member_min": round(min(member_ari), 4),
        # Shown to expose the spread being collapsed. NEVER a reported result.
        "member_max_do_not_report": round(max(member_ari), 4),
        "consensus": round(consensus_ari, 4),
        "consensus_minus_member_mean": round(consensus_ari - statistics.mean(member_ari), 4),
    })
    print(f"{section:<22} members {statistics.mean(member_ari):.4f}"
          f" (sd {rows[-1]['member_sd']:.4f})   consensus {consensus_ari:.4f}"
          f"   run19 {RUN19_BLIND[section]:.3f}", flush=True)
    del adata

if rows:
    frame = pd.DataFrame(rows)
    frame.to_csv(OUT / "sdd_consensus_dlpfc12.csv", index=False)
    print("\n" + frame[["section", "run19_blind_ari", "member_mean", "member_sd",
                        "consensus", "consensus_minus_member_mean"]].to_string(index=False))
    complete = len(frame) == len(RUN19_BLIND)
    mean_consensus = frame["consensus"].mean()
    baseline = float(np.mean(list(RUN19_BLIND.values())))
    gate = bool((frame["consensus_minus_member_mean"] >= 0).all())
    print(f"\nsections scored: {len(frame)}/{len(RUN19_BLIND)}")
    print(f"consensus mean  = {mean_consensus:.4f}")
    print(f"run19 blind mean= {baseline:.4f}   delta = {mean_consensus - baseline:+.4f}")
    print(f"member mean     = {frame['member_mean'].mean():.4f}"
          f"   member sd across seeds, averaged = {frame['member_sd'].mean():.4f}")
    print(f"uniformity gate (consensus >= member_mean on every section): "
          f"{gate} ({int((frame['consensus_minus_member_mean'] >= 0).sum())}/{len(frame)})")
    if not complete:
        print("\nVERDICT WITHHELD: the pre-registered unit is all twelve sections.")
    else:
        supported = mean_consensus > baseline and gate
        print(f"\npre-registered criterion: mean > {baseline:.4f} AND gate on 12/12"
              f"  ->  {'SUPPORTED' if supported else 'NOT SUPPORTED'}")
    (OUT / "summary.json").write_text(json.dumps({
        "n_sections": len(frame), "consensus_mean": round(mean_consensus, 4),
        "run19_blind_mean": round(baseline, 4),
        "uniformity_gate": gate, "complete": complete,
    }, indent=2))
