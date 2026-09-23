#!/usr/bin/env python3
"""Per-column spread across seeds, and what it does to the claims made from them.

Prereg five fixed the rule before any of these numbers existed: a difference
larger than its column's seed spread stays on the table; one smaller or comparable
is marked as not established, including the positive results I reported myself.

Two seeds give a RANGE, not a standard deviation, and one section is one section.
The table says so rather than implying an error bar it cannot support.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("sbr", ROOT / "scripts/score_blind_run.py")
_sbr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sbr)

SRC = str(ROOT / "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3"
                 "/original_data/151673.h5ad")

# Differences reported this session, with where each came from. They are checked
# against the spread below, not re-derived from it.
CLAIMS = [
    ("consensus over its best member (k=7 known)", 0.0073, "consensus_domains"),
    ("consensus over the PAS-selected tool (blind)", 0.0197, "consensus_domains"),
    ("four-tool pool against two (blind)", -0.1316, "consensus_domains"),
]


def main() -> int:
    runs = {}
    for d in sorted((ROOT / "outputs/seed_variance_20260913").glob("seed*")):
        sec = d / "dlpfc151673_visium"
        if not (sec / "data/adata_cache.h5ad").exists():
            continue
        try:
            rows = _sbr.score(sec, SRC)["rows"]
        except SystemExit as exc:
            print(f"  {d.name}: {exc}")
            continue
        runs[d.name] = {r["column"]: r["ari"] for r in rows}
    if len(runs) < 2:
        raise SystemExit(f"need at least two scored runs, have {sorted(runs)}")

    names = sorted(runs)
    cols = sorted(set().union(*(set(v) for v in runs.values())))
    print(f"seeds compared: {', '.join(names)}   (section: dlpfc151673, 7 annotated layers)\n")
    header = f"{'column':<20}" + "".join(f"{n:>12}" for n in names) + f"{'spread':>10}"
    print(header)
    print("-" * len(header))
    spread = {}
    for c in cols:
        vals = [runs[n].get(c) for n in names]
        if any(v is None for v in vals):
            print(f"{c:<20}" + "".join(f"{(f'{v:.4f}' if v is not None else '-'):>12}"
                                       for v in vals) + f"{'n/a':>10}")
            continue
        spread[c] = max(vals) - min(vals)
        print(f"{c:<20}" + "".join(f"{v:>12.4f}" for v in vals) + f"{spread[c]:>10.4f}")

    print("\nclaims checked against the spread of the column they were measured on:")
    for label, diff, col in CLAIMS:
        s = spread.get(col)
        if s is None:
            print(f"  {label}: {diff:+.4f} — column {col} not scored, undecided")
            continue
        verdict = ("STANDS (larger than the spread)" if abs(diff) > s
                   else "NOT ESTABLISHED (inside the spread)")
        print(f"  {label}:\n    {diff:+.4f} vs spread {s:.4f} on {col} -> {verdict}")

    out = ROOT / "outputs/seed_variance_20260913/spread.json"
    out.write_text(json.dumps({"runs": runs, "spread": spread}, indent=2))
    print(f"\nwritten: {out}")
    print("\nTwo seeds give a range, not a standard deviation, and this is one section. "
          "The spread above is not a global error bar.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
