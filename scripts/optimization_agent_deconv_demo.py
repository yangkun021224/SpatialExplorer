"""Cross-function calibration data point — deconv self-acceptance test (offline, no LLM).

Tests whether a GT-free signal can blindly pick the better deconvolution config. DSTG on the
seqFISH+ blind benchmark, fidelity axis = EPOCHS only (smoke=2 vs paper=200; everything else equal).
Blind signal = RECONSTRUCTION RESIDUAL (the plan's designated deconv signal): does
predicted_proportions @ reference_signatures reconstruct the observed spatial expression? Lower =
better. True metric = mean per-spot JSD(pred, GT proportions) (GT only scores).

Honest: single-dataset calibration probe. Reports VALIDATED or NOT either way (cf. retina, where the
cell_type js_align signal failed) -- the point is to learn which blind signals are trustworthy.
Checkpointed per config.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon

REPO = Path(__file__).resolve().parent.parent
BLIND = REPO / "data/datasets/Deconvolution/seqfish_blind"
SPATIAL = BLIND / "seqfish_spatial.h5ad"
REF = BLIND / "seqfish_reference.h5ad"
GT = BLIND / "seqfish_gt_proportions.csv"
OUTBASE = REPO / "outputs/opt_agent_deconv_seqfish"
REPORT = REPO / "docs/tier2/optimization_agent_deconv_demo.md"
CONFIGS = {"smoke": 2, "paper": 200}          # epochs; only the fidelity knob differs
NAME_MAP = {"astrocytes": "astrocyte"}          # ref 'astrocytes' -> GT 'astrocyte'


def _norm_types(cols):
    return [NAME_MAP.get(str(c).strip(), str(c).strip()) for c in cols]


def run_config(name: str, epochs: int) -> Path:
    from spatial_explorer.core5.deconvolution_adapters import run_dstg_deconvolution_adapter
    out_dir = OUTBASE / name
    out_dir.mkdir(parents=True, exist_ok=True)
    # the adapter writes the spot-by-celltype proportions matrix here (rows sum to 1)
    marker = out_dir / "deconvolution_result.v1.csv"
    if marker.exists() and marker.stat().st_size > 0:
        print(f"[{name}] checkpoint hit -> {marker}")
        return marker
    os.environ["SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS"] = str(epochs)
    print(f"[{name}] running DSTG epochs={epochs}")
    run_dstg_deconvolution_adapter(
        spatial_h5ad=SPATIAL, reference_h5ad=REF, out_dir=out_dir,
        max_spots=100, max_reference_cells=1691, max_genes=2000,
        label_column="celltype", epochs=epochs,
    )
    return marker


def _row_l1(M):
    s = M.sum(axis=1, keepdims=True)
    s[s == 0] = 1.0
    return M / s


def analyze() -> dict:
    gt = pd.read_csv(GT, index_col=0)
    gt.columns = _norm_types(gt.columns)
    gt_types = list(gt.columns)
    sp = ad.read_h5ad(SPATIAL)
    rf = ad.read_h5ad(REF)
    shared = [g for g in sp.var_names.astype(str) if g in set(rf.var_names.astype(str))]
    Xsp = sp[:, shared].X
    Xsp = np.asarray(Xsp.todense()) if hasattr(Xsp, "todense") else np.asarray(Xsp)
    Xsp_l1 = _row_l1(Xsp.astype(float))
    sp_index = sp.obs_names.astype(str)
    # reference signatures: mean expr per celltype on shared genes
    rf_ct = rf.obs["celltype"].astype(str).map(lambda x: NAME_MAP.get(x, x))
    Xrf = rf[:, shared].X
    Xrf = np.asarray(Xrf.todense()) if hasattr(Xrf, "todense") else np.asarray(Xrf)
    ref_types = sorted(rf_ct.unique())
    sig = np.vstack([Xrf[(rf_ct == t).to_numpy()].mean(axis=0) for t in ref_types])  # (n_ref_types, genes)

    results = {}
    for name in CONFIGS:
        pp = pd.read_csv(OUTBASE / name / "deconvolution_result.v1.csv", index_col=0)
        pp.columns = _norm_types(pp.columns)
        pp = pp.reindex(index=sp_index).fillna(0.0)
        # JSD vs GT over the GT type space
        common = [c for c in gt_types if c in pp.columns]
        pj = _row_l1(pp.reindex(columns=gt_types).fillna(0.0).to_numpy().astype(float))
        gj = _row_l1(gt.reindex(index=sp_index).fillna(0.0).to_numpy().astype(float))
        jsd = float(np.mean([jensenshannon(pj[i], gj[i], base=2.0) for i in range(len(pj))
                             if np.isfinite(jensenshannon(pj[i], gj[i], base=2.0))]))
        # BLIND reconstruction residual: pred(ref_types) @ sig -> reconstruct spatial
        pr = _row_l1(pp.reindex(columns=ref_types).fillna(0.0).to_numpy().astype(float))
        recon = _row_l1(pr @ sig)
        cos = [float(1.0 - np.dot(Xsp_l1[i], recon[i]) /
                     ((np.linalg.norm(Xsp_l1[i]) * np.linalg.norm(recon[i])) or 1.0))
               for i in range(len(recon))]
        residual = float(np.mean(cos))
        results[name] = {"true_jsd": round(jsd, 4), "recon_residual": round(residual, 4),
                         "n_common_types": len(common)}
    return {"gt_types": gt_types, "ref_types": ref_types, "configs": results}


def decide(results: dict) -> dict:
    from spatial_explorer.agent_runtime.optimization_agent import (
        Candidate, ObjectiveSpec, select_optimized_candidate)
    cands = [Candidate(id=n, config={"epochs": CONFIGS[n]},
                       signals={"recon_residual": r["recon_residual"]},
                       meta={"k": 6, "true_jsd": r["true_jsd"]})
             for n, r in results["configs"].items()]
    obj = ObjectiveSpec(weights={"recon_residual": 1.0}, directions={"recon_residual": -1})
    d = select_optimized_candidate(cands, default_id="smoke", objective=obj, margin=0.01)
    return {"accepted_id": d.accepted_id, "reverted": d.reverted, "basis": d.basis, "scores": d.scores}


def main() -> None:
    OUTBASE.mkdir(parents=True, exist_ok=True)
    for name, ep in CONFIGS.items():
        run_config(name, ep)
    res = analyze()
    dec = decide(res)
    (OUTBASE / "deconv_demo_result.json").write_text(json.dumps({"analysis": res, "decision": dec}, indent=2))
    c = res["configs"]
    j_s, j_p = c["smoke"]["true_jsd"], c["paper"]["true_jsd"]
    blind_paper = dec["accepted_id"] == "paper"
    truth_paper = j_p < j_s  # lower JSD = better
    ok = blind_paper and truth_paper
    lines = [
        "# Optimization Agent — cross-function calibration probe (deconv / seqFISH+ DSTG)",
        "",
        "> DSTG smoke(epochs=2) vs paper(epochs=200); blind signal = reconstruction residual "
        "(pred_props @ ref_signatures vs observed, GT-free). True metric = per-spot JSD vs GT (lower better).",
        "",
        "| config (epochs) | true JSD ↓ | blind recon_residual ↓ |",
        "|---|--:|--:|",
        f"| smoke (2) | {c['smoke']['true_jsd']:.4f} | {c['smoke']['recon_residual']:.4f} |",
        f"| paper (200) | {c['paper']['true_jsd']:.4f} | {c['paper']['recon_residual']:.4f} |",
        "",
        f"**Agent:** accepted **{dec['accepted_id']}** (`{dec['basis']}`); scores={dec['scores']}.",
        f"- blind (recon_residual) prefers paper: {blind_paper} · true (JSD) better for paper: {truth_paper} "
        f"(paper {j_p:.4f} vs smoke {j_s:.4f}).",
        f"- **Self-acceptance {'VALIDATED' if ok else 'NOT validated'}** for the reconstruction-residual "
        "signal on deconv (single-dataset probe).",
    ]
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n[written] {REPORT}")


if __name__ == "__main__":
    main()
