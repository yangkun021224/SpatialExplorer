"""14.4 — net in-product effect of the SHIPPED gated biology selector on the REPORTED SDD metric.

Mirrors core8_figures.compute_sdd_metric_and_figures exactly, over the REAL stored GraphST
candidates (objective_study.json), GPU-free:
  - baseline  = strict argmin-PAS column  (the old 'blind_pas' report)
  - product   = max marker-agreement column when biology_gate_ok (DLPFC panel, expected_k=7),
                else argmin-PAS  (the new 'blind_biology' / 'blind_pas' report)
The gate uses the REAL DLPFC_CORTEX_PANEL (expected_k=7), so K=5 sample-2 slices auto-fall-back
to PAS — exactly the product behaviour. True ARI is EVALUATION-only.
"""
import json, glob, sys
from pathlib import Path
import numpy as np
import scanpy as sc

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from spatial_explorer.agent_runtime.biology_markers import (  # noqa: E402
    DLPFC_CORTEX_PANEL, marker_agreement_for_columns, pas_biology_select,
)

D = json.loads((REPO / "docs/tier2/objective_study.json").read_text())
SOTA = {"151507": 0.508, "151508": 0.571, "151510": 0.496, "151669": 0.541,
        "151673": 0.638, "151676": 0.586}  # anchored 6/12 (gate_decision.md)


def main():
    rows = []
    for sid in sorted(D):
        blk = D[sid]; K = int(blk["K"])
        src = glob.glob(str(REPO / f"data/benchmarks/istbench/data/**/{sid}.h5ad"), recursive=True)[0]
        a = sc.read_h5ad(src); a.var_names_make_unique()
        sc.pp.filter_genes(a, min_cells=50)
        log = a.copy(); sc.pp.normalize_total(log, target_sum=1e4); sc.pp.log1p(log)

        cols = [f"s{r['seed']}" for r in blk["rows"]]
        labs = {c: np.asarray(r["labels"]) for c, r in zip(cols, blk["rows"])}
        ari = {c: float(r["ari"]) for c, r in zip(cols, blk["rows"])}
        pas = {c: float(r["pas"]) for c, r in zip(cols, blk["rows"])}

        pas_pick = min(pas, key=pas.get)                       # strict min-PAS baseline
        col_bio = marker_agreement_for_columns(
            labs, log.X, list(log.var_names), DLPFC_CORTEX_PANEL, candidate_k=K)
        # PAS-respecting tie-breaker: biology only breaks PAS ties (mirrors the shipped product)
        prod_pick, basis = pas_biology_select(cols, pas, col_bio)
        rows.append(dict(sid=sid, K=K, basis=basis,
                         pas=ari[pas_pick], prod=ari[prod_pick], oracle=max(ari.values())))

    print(f"{'slice':>7} {'K':>2} {'basis':>13} {'PAS-base':>8} {'product':>8} {'Δ':>7} "
          f"{'SOTA':>6} {'oracle':>7}")
    for r in rows:
        sota = f"{SOTA[r['sid']]:.3f}" if r["sid"] in SOTA else "  -- "
        print(f"{r['sid']:>7} {r['K']:>2} {r['basis']:>13} {r['pas']:>8.4f} {r['prod']:>8.4f} "
              f"{r['prod']-r['pas']:>+7.4f} {sota:>6} {r['oracle']:>7.4f}")

    def agg(rs):
        return np.mean([x["pas"] for x in rs]), np.mean([x["prod"] for x in rs])

    for name, rs in [("ALL 12", rows),
                     ("K=7 (gate ON)", [r for r in rows if r["basis"] == "blind_biology"]),
                     ("K=5 (gate OFF->PAS)", [r for r in rows if r["basis"] == "blind_pas"])]:
        if not rs:
            continue
        pb, pr = agg(rs)
        changed = sum(abs(r["prod"] - r["pas"]) > 1e-9 for r in rs)
        anc = [r for r in rs if r["sid"] in SOTA]
        bb = sum(r["pas"] > SOTA[r["sid"]] for r in anc)
        bp = sum(r["prod"] > SOTA[r["sid"]] for r in anc)
        print(f"\n[{name}] n={len(rs)}  PAS-base mean={pb:.4f}  product mean={pr:.4f}  "
              f"Δ={pr-pb:+.4f}  changed={changed}/{len(rs)}"
              + (f"  beat-SOTA: base {bb} -> product {bp} (anchored {len(anc)})" if anc else ""))


if __name__ == "__main__":
    main()
