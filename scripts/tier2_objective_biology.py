"""Phase B-2 — biology weak supervision as a selection signal (12-slice validation).

The generic GT-free signals don't track ARI. Test whether EXTERNAL knowledge helps:
build a marker-based pseudo-labeling from known DLPFC cortical-layer markers (literature,
NOT the ground-truth labels), then score each candidate clustering by its agreement
(ARI) with that biology pseudo-label. If a clustering matches known layer biology, it is
likely correct. This is legitimate weak supervision (a real analyst uses marker genes).

Plan A (2026-06-19): expanded from 4 -> all 12 DLPFC slices to test whether biology-select
is a ROBUST net gain over pas-select (the current criterion), whether its direction
consistency holds, and whether it generalises OUT-OF-SAMPLE (original-4 vs new-8 holdout).
The marker set is a FIXED literature prior -- never tuned to these slices.
"""
import json, glob
from pathlib import Path
import numpy as np
import scanpy as sc
from scipy.stats import spearmanr
from sklearn.metrics import adjusted_rand_score as ARI

REPO = Path(__file__).resolve().parent.parent
D = json.loads((REPO / "docs/tier2/objective_study.json").read_text())

# SOTA = BenchmarkST per-slice best mean-ARI (same protocol/ARI impl; from gate_decision.md).
# Only 6 of 12 slices have a verified in-repo BST-best; the other 6 are left None rather
# than fabricated (fairness redline). #beat is reported only over the anchored slices.
SOTA = {
    "151507": 0.508, "151508": 0.571, "151509": None, "151510": 0.496,
    "151669": 0.541, "151670": None,  "151671": None, "151672": None,
    "151673": 0.638, "151674": None,  "151675": None, "151676": 0.586,
}
ORIGINAL = {"151507", "151510", "151669", "151676"}  # the 4 the criterion was developed on
# K=5 slices (sample 2) lack GT layers L1/L2; the fixed 6-layer marker set over-covers them.
K5 = {"151669", "151670", "151671", "151672"}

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


def fmt_sota(sid):
    return f"{SOTA[sid]:.3f}" if SOTA[sid] is not None else "  -- "


def main():
    rows_out = []
    for sid, blk in D.items():
        SRC = glob.glob(str(REPO / f"data/benchmarks/istbench/data/**/{sid}.h5ad"), recursive=True)[0]
        a = sc.read_h5ad(SRC); a.var_names_make_unique()
        sc.pp.filter_genes(a, min_cells=50)  # match the study preprocessing (cell order preserved)
        log = a.copy(); sc.pp.normalize_total(log, target_sum=1e4); sc.pp.log1p(log)
        pl, used = pseudo_labels(log)
        assert log.n_obs == len(blk["rows"][0]["labels"]), f"{sid} cell mismatch"
        mbio, true, pas = [], [], []
        for r in blk["rows"]:
            r["mbio"] = round(float(ARI(r["labels"], pl)), 4)
            mbio.append(r["mbio"]); true.append(r["ari"]); pas.append(r["pas"])
        rho_bio = spearmanr(mbio, true)[0]
        rho_pas = spearmanr(pas, true)[0]
        sel = blk["rows"][int(np.argmax(mbio))]["ari"]          # biology-selected true ARI
        paswin = blk["rows"][int(np.argmin(pas))]["ari"]        # pas-selected true ARI (current)
        rows_out.append(dict(sid=sid, K=blk["K"], bio=sel, pas=paswin, oracle=max(true),
                             rho_bio=rho_bio, rho_pas=rho_pas))

    # ---- per-slice table ----
    print(f"{'slice':>7s} {'K':>2s} {'bio-sel':>8s} {'pas-sel':>8s} {'oracle':>7s} {'SOTA':>6s} "
          f"{'rho_bio':>8s} {'rho_pas':>8s}  flag")
    for r in rows_out:
        d = r["bio"] - r["pas"]
        flag = "BIO RESCUES" if d > 0.03 else ("bio hurts" if d < -0.03 else "")
        tag = "(orig)" if r["sid"] in ORIGINAL else "(NEW) "
        print(f"{r['sid']:>7s} {r['K']:>2d} {r['bio']:>8.4f} {r['pas']:>8.4f} {r['oracle']:>7.4f} "
              f"{fmt_sota(r['sid']):>6s} {r['rho_bio']:>+8.2f} {r['rho_pas']:>+8.2f}  {tag} {flag}")

    def agg(rows, key):
        return np.mean([r[key] for r in rows]) if rows else float("nan")

    def report(name, rows):
        n = len(rows)
        if not n:
            return
        bm, pm = agg(rows, "bio"), agg(rows, "pas")
        win = sum(r["bio"] >= r["pas"] - 1e-9 for r in rows)
        dirb = sum(r["rho_bio"] > 0 for r in rows)
        dirp = sum(r["rho_pas"] > 0 for r in rows)
        beat_rows = [r for r in rows if SOTA[r["sid"]] is not None]
        bbeat = sum(r["bio"] > SOTA[r["sid"]] for r in beat_rows)
        pbeat = sum(r["pas"] > SOTA[r["sid"]] for r in beat_rows)
        print(f"\n[{name}]  n={n}")
        print(f"  mean ARI : biology-select={bm:.4f}   pas-select={pm:.4f}   delta={bm-pm:+.4f}")
        print(f"  biology >= pas on {win}/{n} slices")
        print(f"  direction (rho>0 vs ARI): biology {dirb}/{n}  |  pas {dirp}/{n}")
        if beat_rows:
            print(f"  beat-SOTA (anchored n={len(beat_rows)}): biology {bbeat}  |  pas {pbeat}")

    report("ALL 12", rows_out)
    report("ORIGINAL 4 (in-sample)", [r for r in rows_out if r["sid"] in ORIGINAL])
    report("NEW 8 (held-out)", [r for r in rows_out if r["sid"] not in ORIGINAL])
    report("K=7 (full cortex L1-L6+WM)", [r for r in rows_out if r["sid"] not in K5])
    report("K=5 (sample-2, no L1/L2)", [r for r in rows_out if r["sid"] in K5])

    # ---- HYBRID criteria: biology rejects traps, sharp signal refines ----
    def zsc(vals):
        v = np.array(vals, float); s = v.std(); return (v - v.mean()) / (s if s > 1e-9 else 1.0)

    def select(blk, fn):
        return blk["rows"][int(np.argmax([fn(blk, i) for i in range(len(blk["rows"]))]))]["ari"]

    HYB = {
        "biology_then_minPAS": lambda b, i: (
            (b["rows"][i]["mbio"] >= np.median([x["mbio"] for x in b["rows"]])) * 100 - b["rows"][i]["pas"]),
        "z(mbio)-z(pas)": lambda b, i: zsc([x["mbio"] for x in b["rows"]])[i] - zsc([x["pas"] for x in b["rows"]])[i],
        "z(mbio)+z(embsil)": lambda b, i: zsc([x["mbio"] for x in b["rows"]])[i] + zsc([x["emb_sil"] for x in b["rows"]])[i],
        "z(mbio)+z(embsil)-z(pas)": lambda b, i: (
            zsc([x["mbio"] for x in b["rows"]])[i] + zsc([x["emb_sil"] for x in b["rows"]])[i] - zsc([x["pas"] for x in b["rows"]])[i]),
    }
    print("\n=== HYBRID criteria (biology + sharp) mean selection ARI over 12 ===")
    for name, fn in HYB.items():
        aris = {sid: select(blk, fn) for sid, blk in D.items()}
        anchored = [s for s in D if SOTA[s] is not None]
        print(f"  {name:26s} mean={np.mean(list(aris.values())):.4f}  "
              f"beat-SOTA={sum(aris[s] > SOTA[s] for s in anchored)}/{len(anchored)}")


if __name__ == "__main__":
    main()
