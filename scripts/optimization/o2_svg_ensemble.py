"""O2 (prereg svg_ensemble_20260923): per-tool reproduction, R0 / R1 / R2 (leave-one-dataset-out)."""
import contextlib
import io
import json
import re
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT))
from spatial_explorer.agent_runtime.core8_figures import _SVG_BENCHMARK_METHOD, _read_backed_var_uns
from spatial_explorer.core5.svg_metrics import (compute_svg_kendall_from_scores, score_for_method)
with contextlib.redirect_stdout(io.StringIO()):
    import run_agent
from sklearn.metrics import average_precision_score


def compute_svg_aupr_from_scores(df, scores):
    """Same rule as svg_metrics.compute_svg_aupr (paper: spatial_var > 0), on any score series."""
    return float(average_precision_score(pd.to_numeric(df["spatial_var"], errors="coerce").fillna(0.0) > 0, scores))

TOOLS = ["sparkx", "moran_i", "spanve", "spatialde2", "somde", "scgco"]   # prereg 22:4x: compute-budget pool


def tool_root(tool):
    return ROOT / f"outputs/full_20260923_svg_{tool}"   # SPARK-X rerun with the aligned benchmark env


def load(ds):
    """truth frame + per-tool normalized scores (higher = more SVG) aligned on feature_name."""
    var, _, _ = _read_backed_var_uns(ROOT / run_agent.DATASETS[ds]["h5ad_path"])
    truth = var[[c for c in ("gene", "spatial_var") if c in var.columns]].copy()
    truth.index = truth.index.astype(str)
    scores = {}
    for tool in TOOLS:
        csv = tool_root(tool) / "spatial_variable_genes" / ds / "csv/svg_adapter_bridge" / tool / f"{tool}.csv"
        if not csv.exists():
            continue
        t = pd.read_csv(csv)
        if "feature_name" not in t.columns:
            continue
        t = t.drop(columns=[c for c in ("gene", "spatial_var") if c in t.columns])
        t["feature_name"] = t["feature_name"].astype(str)
        df = t.merge(truth, left_on="feature_name", right_index=True, how="inner").set_index("feature_name")
        if len(df) < 10:
            continue
        sc = pd.Series(np.asarray(score_for_method(df.reset_index(), _SVG_BENCHMARK_METHOD[tool]), dtype=float),
                       index=df.index)
        scores[tool] = sc.fillna(sc.min() - 1.0)   # an unscored gene counts as least spatial
    return truth, scores


def evaluate(truth, s):
    df = truth.loc[s.index].copy()
    df["gene"] = df["gene"].astype(str)
    k = compute_svg_kendall_from_scores(df, s)
    a = compute_svg_aupr_from_scores(df, s)
    return float(k), float(a)


def rank_average(scores, tools):
    common = sorted(set.intersection(*(set(scores[t].index) for t in tools)))
    ranks = [scores[t].loc[common].rank(pct=True) for t in tools]
    return sum(ranks) / len(ranks)


datasets = sorted(p.name for p in (ROOT / "outputs/full_20260923/spatial_variable_genes").iterdir() if p.is_dir())
per = {}
for ds in datasets:
    truth, scores = load(ds)
    if "sparkx" not in scores:
        continue
    single = {t: evaluate(truth, s) for t, s in scores.items()}
    per[ds] = {"truth": truth, "scores": scores, "single": single}

tools_avail = [t for t in TOOLS if sum(t in v["scores"] for v in per.values()) == len(per)]
print(f"datasets: {len(per)}; tools with output on every dataset: {tools_avail}")
PAPER_NAME = {"sparkx": "SPARK-X", "moran_i": "Moran's I", "spanve": "Spanve", "spatialde2": "SpatialDE2",
              "somde": "SOMDE", "scgco": "scGCO"}


def paper_table(sheet):
    t = pd.read_excel(ROOT / "data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx", sheet_name=sheet, header=None)
    cols = [re.sub(r"[.]", "_", str(c).lower()) for c in t.iloc[1, 1:]]
    rows = t.iloc[2:, :].dropna(subset=[0])
    return pd.DataFrame({str(r[0]).strip(): pd.to_numeric(r[1:], errors="coerce").to_numpy() for _, r in rows.iterrows()},
                        index=cols)


paper = {"Kendall": paper_table("Table S1"), "auPRC": paper_table("Table S2")}
key = lambda ds: re.sub(r"[.]", "_", re.sub(r"^svg_", "", ds).lower())
print("per-tool reproduction vs the paper's same method (prereg: |Kendall gap| > 0.02 -> audit config first)")
for t in TOOLS:
    for mi, metric in enumerate(("Kendall", "auPRC")):
        pairs = [(v["single"][t][mi], paper[metric].loc[key(ds), PAPER_NAME[t]]) for ds, v in per.items()
                 if t in v["single"] and key(ds) in paper[metric].index and pd.notna(paper[metric].loc[key(ds), PAPER_NAME[t]])]
        if pairs:
            ours, theirs = statistics.mean(p[0] for p in pairs), statistics.mean(p[1] for p in pairs)
            flag = "  <-- AUDIT" if metric == "Kendall" and abs(ours - theirs) > 0.02 else ""
            print(f"  {t:11s} {metric:7s} n={len(pairs):2d} ours {ours:.4f} paper {theirs:.4f} gap {ours - theirs:+.4f}{flag}")

# R0 / R1
r0 = {ds: v["single"]["sparkx"] for ds, v in per.items()}
r1 = {ds: evaluate(v["truth"], rank_average(v["scores"], [t for t in tools_avail if t in v["scores"]])) for ds, v in per.items()}

# R2: leave-one-dataset-out selection of top-k tools by training-mean Kendall; k chosen on training datasets
r2, chosen = {}, {}
for held in per:
    train = [d for d in per if d != held]
    order = sorted(tools_avail, key=lambda t: -statistics.mean(per[d]["single"][t][0] for d in train))
    best_k, best_val = 1, -1.0
    for k in range(1, len(order) + 1):
        vals = [evaluate(per[d]["truth"], rank_average(per[d]["scores"], order[:k]))[0] for d in train] if k > 1 \
            else [per[d]["single"][order[0]][0] for d in train]
        m = statistics.mean(vals)
        if m > best_val:
            best_k, best_val = k, m
    sel = order[:best_k]
    chosen[held] = sel
    r2[held] = per[held]["single"][sel[0]] if best_k == 1 else evaluate(per[held]["truth"], rank_average(per[held]["scores"], sel))

for name, res in (("R0 SPARK-X", r0), ("R1 all tools", r1), ("R2 LODO top-k", r2)):
    print(f"{name:14s} Kendall {statistics.mean(v[0] for v in res.values()):.4f} | auPRC {statistics.mean(v[1] for v in res.values()):.4f}")
from collections import Counter
print("R2 selections:", Counter(tuple(v) for v in chosen.values()).most_common(3))
(ROOT / "outputs/full_20260923_o2_svg_ensemble.json").write_text(json.dumps(
    {"r0": r0, "r1": r1, "r2": r2, "r2_selection": chosen}, indent=1))
