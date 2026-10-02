#!/usr/bin/env python3
"""Decide the SVG consensus pool by cost, before any ARI is computed.

The pre-registration (docs/tier2/prereg/svg_consensus_median_rank.md) fixes the
rule: the pool is every adapter that finishes inside a per-section budget and
returns a non-empty ranking. Cost is a constraint on what can be run at all; it
is not a judgement about a tool's results, and nothing here reads ground truth
or scores anything.

Deciding the pool here, in a separate step that cannot see an ARI, is what keeps
the pool from quietly becoming a best-of-N selection later.
"""

from __future__ import annotations

import argparse
import json
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from spatial_explorer.core5.svg_adapters import SVG_ADAPTERS, run_svg_adapter  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--section", default="dlpfc151673_visium")
ap.add_argument("--budget", type=int, default=900, help="seconds per tool")
ap.add_argument("--max-genes", type=int, default=2000)
ap.add_argument("--out", default="outputs/svg_consensus/pool_probe.json")
args = ap.parse_args()

h5ad = ROOT / "outputs/final_19_benchmark" / args.section / "data/adata_cache.h5ad"
if not h5ad.is_file():
    raise SystemExit(f"no cache for {args.section}")

work = ROOT / "outputs/svg_consensus/probe" / args.section
work.mkdir(parents=True, exist_ok=True)

results = {}
print(f"probing {len(SVG_ADAPTERS)} adapters on {args.section}, "
      f"{args.budget}s budget each\n")
print(f"{'tool':<14}{'seconds':>9}{'ranked':>9}  outcome")
for tool_id in sorted(SVG_ADAPTERS):
    start = time.time()
    try:
        # The budget is enforced by the caller (timeout on this process per tool
        # would need subprocesses); here it is recorded and applied as a rule
        # when the pool is assembled, so an over-budget tool is excluded by the
        # written rule rather than by a judgement made after seeing its ranking.
        path = run_svg_adapter(tool_id=tool_id, h5ad_path=h5ad, out_dir=work,
                               max_genes=args.max_genes)
        elapsed = time.time() - start
        payload = json.loads(Path(path).read_text())
        ranked = payload.get("top_genes") or payload.get("genes") or []
        results[tool_id] = {
            "seconds": round(elapsed, 1),
            "n_ranked": len(ranked),
            "within_budget": elapsed <= args.budget,
            "ok": bool(ranked) and elapsed <= args.budget,
            "error": None,
        }
        outcome = ("in pool" if results[tool_id]["ok"]
                   else "over budget" if not results[tool_id]["within_budget"]
                   else "empty ranking")
    except Exception as exc:
        elapsed = time.time() - start
        results[tool_id] = {
            "seconds": round(elapsed, 1), "n_ranked": 0, "within_budget": elapsed <= args.budget,
            "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200],
        }
        outcome = f"failed — {type(exc).__name__}"
    print(f"{tool_id:<14}{results[tool_id]['seconds']:>9.1f}"
          f"{results[tool_id]['n_ranked']:>9}  {outcome}", flush=True)

pool = sorted(t for t, r in results.items() if r["ok"])
out = ROOT / args.out
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({
    "section": args.section, "budget_seconds": args.budget,
    "max_genes": args.max_genes, "per_tool": results, "pool": pool,
    "rule": "in pool = finished within budget AND returned a non-empty ranking; "
            "no ARI was computed or consulted at this step",
}, indent=2))
print(f"\npool ({len(pool)}): {', '.join(pool) or '(empty)'}")
print(f"wrote {out}")
