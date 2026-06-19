"""Phase B-2 — biology weak supervision as a selection signal.

The generic GT-free signals don't track ARI. Test whether EXTERNAL knowledge helps:
build a marker-based pseudo-labeling from known DLPFC cortical-layer markers (literature,
NOT the ground-truth labels), then score each candidate clustering by its agreement
(ARI) with that biology pseudo-label. If a clustering matches known layer biology, it is
likely correct. This is legitimate weak supervision (a real analyst uses marker genes).
"""
import json, glob
from pathlib import Path
import numpy as np
import scanpy as sc
from scipy.stats import spearmanr
from sklearn.metrics import adjusted_rand_score as ARI

REPO = Path(__file__).resolve().parent.parent
D = json.loads((REPO / "docs/tier2/objective_study.json").read_text())
SOTA = {"151507": 0.508, "151510": 0.496, "151669": 0.541, "151676": 0.586}

# High-confidence DLPFC cortical-layer / WM marker sets (Maynard 2021 & cortical literature)
LAYER_MARKERS = {
    "L1":  ["AQP4", "RELN", "GFAP"],
    "L2_3": ["CUX2", "CALB1", "CCK", "HPCAL1"],
    "L4":  ["RORB"],
    "L5":  ["PCP4", "FEZF2", "BCL11B"],
    "L6":  ["TLE4", "FOXP2", "NR4A2", "SEMA3E"],
    "WM":  ["MOBP", "MBP", "PLP1"],
}


def pseudo_labels(adata_log):
    cells = adata_log.n_obs
    layers = list(LAYER_MARKERS)
    score = np.full((cells, len(layers)), -np.inf)
    used = {}
    for li, lay in enumerate(layers):
        genes = [g for g in LAYER_MARKERS[lay] if g in adata_log.var_names]
        used[lay] = genes
        if not genes:
            continue
        X = adata_log[:, genes].X
        X = np.asarray(X.todense()) if hasattr(X, "todense") else np.asarray(X)
        # z-score each marker, average -> layer score
        Z = (X - X.mean(0)) / (X.std(0) + 1e-9)
        score[:, li] = Z.mean(1)
    return np.array(layers)[np.argmax(score, axis=1)], used


def main():
    rows_out = []
    for sid, blk in D.items():
        SRC = glob.glob(str(REPO / f"data/datasets/SDD/iSTBench/**/{sid}.h5ad"), recursive=True)[0]
        a = sc.read_h5ad(SRC); a.var_names_make_unique()
        sc.pp.filter_genes(a, min_cells=50)  # match the study preprocessing (cell order preserved)
        log = a.copy(); sc.pp.normalize_total(log, target_sum=1e4); sc.pp.log1p(log)
        pl, used = pseudo_labels(log)
        assert log.n_obs == len(blk["rows"][0]["labels"]), f"{sid} cell mismatch"
        # score each saved clustering by agreement with the biology pseudo-label
        mbio, true = [], []
        for r in blk["rows"]:
            r["mbio"] = round(float(ARI(r["labels"], pl)), 4)
            mbio.append(r["mbio"]); true.append(r["ari"])
        rho = spearmanr(mbio, true)[0]
        sel = blk["rows"][int(np.argmax(mbio))]["ari"]    # biology-selected clustering's true ARI
        paswin = blk["rows"][int(np.argmin([r["pas"] for r in blk["rows"]]))]["ari"]
        n_used = sum(len(v) for v in used.values())
        rows_out.append((sid, sel, paswin, max(true), rho, n_used))
        print(f"{sid}: biology-select ARI={sel:.4f} | pas-select={paswin:.4f} | oracle={max(true):.4f} | "
              f"SOTA={SOTA[sid]:.3f} | rho(mbio,ari)={rho:+.2f} | markers_used={n_used}")
    bm = np.mean([r[1] for r in rows_out]); pm = np.mean([r[2] for r in rows_out])
    print(f"\nMEAN: biology-select={bm:.4f}  pas-select={pm:.4f}  "
          f"| biology beat-SOTA {sum(r[1]>SOTA[r[0]] for r in rows_out)}/4, pas {sum(r[2]>SOTA[r[0]] for r in rows_out)}/4")

    # ---- HYBRID criteria: biology rejects traps, sharp signal refines ----
    def zsc(vals):
        v = np.array(vals, float); s = v.std(); return (v - v.mean()) / (s if s > 1e-9 else 1.0)

    def select(blk, fn):
        return blk["rows"][int(np.argmax([fn(blk, i) for i in range(len(blk["rows"]))]))]["ari"]

    HYB = {
        "biology_then_minPAS": lambda b, i: (
            (b["rows"][i]["mbio"] >= np.median([x["mbio"] for x in b["rows"]])) * 100 - b["rows"][i]["pas"]),
        "biology_then_maxEmbSil": lambda b, i: (
            (b["rows"][i]["mbio"] >= np.median([x["mbio"] for x in b["rows"]])) * 100 + b["rows"][i]["emb_sil"]),
        "z(mbio)-z(pas)": lambda b, i: zsc([x["mbio"] for x in b["rows"]])[i] - zsc([x["pas"] for x in b["rows"]])[i],
        "z(mbio)+z(embsil)": lambda b, i: zsc([x["mbio"] for x in b["rows"]])[i] + zsc([x["emb_sil"] for x in b["rows"]])[i],
        "z(mbio)+z(embsil)-z(pas)": lambda b, i: (
            zsc([x["mbio"] for x in b["rows"]])[i] + zsc([x["emb_sil"] for x in b["rows"]])[i] - zsc([x["pas"] for x in b["rows"]])[i]),
    }
    print("\n=== HYBRID criteria (biology + sharp) selection ARI ===")
    print(f"{'criterion':26s}" + "".join(f"{s:>9s}" for s in D) + f"{'mean':>9s}{'#beat':>7s}")
    for name, fn in HYB.items():
        aris = {sid: select(blk, fn) for sid, blk in D.items()}
        print(f"{name:26s}" + "".join(f"{aris[s]:>9.4f}" for s in D) +
              f"{np.mean(list(aris.values())):>9.4f}{sum(aris[s]>SOTA[s] for s in D):>5d}/4")


if __name__ == "__main__":
    main()
