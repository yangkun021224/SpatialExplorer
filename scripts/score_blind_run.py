#!/usr/bin/env python3
"""Score a --treat-unlabeled run offline, after every decision has been made.

The blind run nulls `ground_truth_col`, so the pipeline never reads a label:
K comes from the gap statistic, the pool from declared requirements, the
partition from the co-association consensus. The annotation still rides along
in `obs` because it is a column of the source data -- nothing read it.

This opens it afterwards and reports ARI/NMI for every domain column, so the
blind-condition number can be compared against the run19 baseline, which had
the annotated class count handed to it. Truth enters here and goes nowhere else.
"""
from __future__ import annotations
import json, sys
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

# A spatial-domain partition scored against a DOMAIN annotation answers the
# question the tool was asked. Scored against a CELL-TYPE annotation it answers a
# different one -- domains are regions of tissue, cell types are what the cells
# are, and the two agree only where a region happens to be dominated by one type.
# Six of the nineteen queued datasets carry only a cell-type column, so they are
# scoreable but not comparable with the DLPFC slices. Keeping them in one list
# would have averaged the two questions together in a single column of the final
# table; they are separated here and the kind travels with every score.
DOMAIN_TRUTH_COLS = ("original_domain", "layer_guess_reordered", "layer_guess",
                     "ground_truth", "Region", "region", "annotation",
                     "spatialLIBD", "label")
CELLTYPE_TRUTH_COLS = ("cell_type", "celltype", "majorclass", "subclass",
                       "Cell_class")
TRUTH_COLS = DOMAIN_TRUTH_COLS + CELLTYPE_TRUTH_COLS


def truth_kind(col: str | None) -> str | None:
    """Which question a score against *col* answers."""
    if col is None:
        return None
    base = col.split(" ")[0]
    if base in DOMAIN_TRUTH_COLS:
        return "domain"
    if base in CELLTYPE_TRUTH_COLS:
        return "cell_type"
    return "unknown"


def _read_obs_column(f: h5py.File, name: str) -> pd.Series:
    """anndata writes a categorical as a group (codes + categories), else a dataset."""
    node = f["obs"][name]
    if isinstance(node, h5py.Group):
        cats = node["categories"][:]
        codes = node["codes"][:]
        cats = np.array([c.decode() if isinstance(c, bytes) else str(c) for c in cats])
        out = np.where(codes >= 0, cats[np.clip(codes, 0, None)], "nan")
        return pd.Series(out)
    vals = node[:]
    if vals.dtype.kind in "SO":
        vals = np.array([v.decode() if isinstance(v, bytes) else str(v) for v in vals])
    return pd.Series(vals)


def _index(f: h5py.File) -> pd.Index:
    """anndata records the index column's real name in obs.attrs['_index'].

    Reading the literal key "_index" works for files whose index was unnamed and
    raises KeyError otherwise -- ipmn_hg1_cci names its index 'cell', so scoring
    it died with `object '_index' doesn't exist` after the run had already
    produced a perfectly good consensus. The attribute is the only reliable
    source; the literal key stays as the fallback for files that lack it.
    """
    obs = f["obs"]
    key = obs.attrs.get("_index", "_index")
    key = key.decode() if isinstance(key, bytes) else str(key)
    if key not in obs:
        key = "_index" if "_index" in obs else sorted(obs.keys())[0]
    node = obs[key]
    idx = node["categories"][:][node["codes"][:]] if isinstance(node, h5py.Group) \
        else node[:]
    return pd.Index([v.decode() if isinstance(v, bytes) else str(v) for v in idx])


def score(section_dir: Path, truth_h5ad: str | None = None,
          force_source: bool = False) -> dict:
    cache = section_dir / "data" / "adata_cache.h5ad"
    if not cache.exists():
        raise SystemExit(f"no cache under {section_dir} -- the run wrote no adata")
    with h5py.File(cache, "r") as f:
        cols = sorted(f["obs"].keys())
        obs_index = _index(f)
        truth_col = next((c for c in TRUTH_COLS if c in cols), None)
        if force_source:
            # Ignore the in-cache annotation and take the join branch, so the
            # join can be checked against a run whose numbers are already known.
            truth_col = None
        truth = _read_obs_column(f, truth_col) if truth_col else None
        domain_cols = [c for c in cols if c.endswith("_domains")]
        if not domain_cols:
            raise SystemExit(f"no *_domains column in {cols} -- the run produced no partition")
        preds = {c: _read_obs_column(f, c) for c in domain_cols}

    # A blind run drops the annotation from obs entirely, so there is nothing to
    # score against in its own artifacts -- which is the point. Join it back from
    # the source file, on the obs index, after every decision has been made.
    if truth is None:
        if not truth_h5ad:
            raise SystemExit(
                f"no truth column in {cols}. That is expected for a --treat-unlabeled "
                f"run: pass --truth-from <source h5ad> to join it back for scoring.")
        with h5py.File(truth_h5ad, "r") as g:
            gcols = sorted(g["obs"].keys())
            truth_col = next((c for c in TRUTH_COLS if c in gcols), None)
            if truth_col is None:
                raise SystemExit(f"no truth column in source {truth_h5ad}: {gcols}")
            src = pd.Series(_read_obs_column(g, truth_col).values, index=_index(g))
        missing = obs_index.difference(src.index)
        if len(missing):
            raise SystemExit(f"{len(missing)} of {len(obs_index)} run barcodes absent "
                             f"from {truth_h5ad} -- refusing to score a partial join")
        truth = pd.Series(src.reindex(obs_index).values)
        truth_col = f"{truth_col} (joined from source)"

    keep = truth.astype(str).str.lower().ne("nan")
    rows = []
    for name, pred in preds.items():
        m = keep & pred.astype(str).str.lower().ne("nan")
        t, p = truth[m].astype(str), pred[m].astype(str)
        rows.append(dict(column=name, n_scored=int(m.sum()),
                         k_pred=int(p.nunique()), k_truth=int(t.nunique()),
                         ari=round(float(adjusted_rand_score(t, p)), 4),
                         nmi=round(float(normalized_mutual_info_score(t, p)), 4)))
    rows.sort(key=lambda r: -r["ari"])

    # What the pipeline itself put forward, and where K came from -- read from the
    # run's own record, not inferred from the scores.
    selected, k_source, ladder = None, None, None
    res = section_dir / "result.json"
    if res.exists():
        blob = res.read_text()
        try:
            j = json.loads(blob)
            dc = json.dumps(j)
            for src in ("gap_statistic", "blind_silhouette", "ground_truth"):
                if f'"{src}"' in dc:
                    k_source = src
                    break
        except json.JSONDecodeError:
            pass
        if "consensus_domains" in blob:
            selected = "consensus_domains"
    log = section_dir / "run_log.txt"
    if log.exists():
        for line in log.read_text(errors="ignore").splitlines():
            if "gap statistic" in line and "ladder=" in line:
                ladder = line.strip()
    return dict(section=section_dir.name, truth_col=truth_col,
                truth_kind=truth_kind(truth_col), rows=rows,
                selected=selected, k_source=k_source, ladder_line=ladder,
                # The aligned truth and the scored mask, so a caller that wants to
                # score a partition this script did not compute (an offline
                # re-weighted consensus, say) masks it exactly the same way
                # instead of re-deriving the join and drifting from these numbers.
                truth_values=truth.astype(str).values,
                obs_index=list(obs_index),
                scored_mask=keep.to_numpy())


if __name__ == "__main__":
    args = sys.argv[1:]
    truth_from = None
    force_source = "--force-source" in args
    if force_source:
        args.remove("--force-source")
    if "--truth-from" in args:
        i = args.index("--truth-from")
        truth_from = args[i + 1]
        del args[i:i + 2]
    if not args:
        raise SystemExit("usage: score_blind_run.py [--truth-from <h5ad>] <section_dir> ...")
    out = []
    for arg in args:
        r = score(Path(arg), truth_from, force_source)
        out.append(r)
        print(f"\n=== {r['section']}  (truth: {r['truth_col']})")
        if r["ladder_line"]:
            print(f"    {r['ladder_line']}")
        print(f"    K source per the run's own record: {r['k_source']}")
        print(f"    {'column':<24}{'k_pred':>7}{'k_truth':>8}{'ARI':>9}{'NMI':>9}{'n':>8}")
        for row in r["rows"]:
            mark = "  <- blind-selected" if row["column"] == r["selected"] else ""
            print(f"    {row['column']:<24}{row['k_pred']:>7}{row['k_truth']:>8}"
                  f"{row['ari']:>9.4f}{row['nmi']:>9.4f}{row['n_scored']:>8}{mark}")
    dest = Path("outputs/blind_verify") / "scores.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2))
    print(f"\nwritten: {dest}")
