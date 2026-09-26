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
from spatial_explorer.core5.svg_metrics import compute_svg_kendall_from_scores
from spatial_explorer.core5.svg_ensemble import rank_average as _rank_average, tool_scores   # shared with the agent
with contextlib.redirect_stdout(io.StringIO()):
    import run_agent
from sklearn.metrics import average_precision_score


def compute_svg_aupr_from_scores(df, scores):
    """Same rule as svg_metrics.compute_svg_aupr (paper: spatial_var > 0), on any score series."""
    return float(average_precision_score(pd.to_numeric(df["spatial_var"], errors="coerce").fillna(0.0) > 0, scores))

TOOLS = ["sparkx", "moran_i", "spanve", "spatialde2", "somde", "scgco", "nnsvg"]   # prereg 22:4x pool + nnSVG (09-24 05:47)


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
        scores[tool] = tool_scores(tool, df.reset_index())   # unscored genes count as least spatial
    return truth, scores


def evaluate(truth, s):
    df = truth.loc[s.index].copy()
    df["gene"] = df["gene"].astype(str)
    k = compute_svg_kendall_from_scores(df, s)
    a = compute_svg_aupr_from_scores(df, s)
    return float(k), float(a)


def rank_average(scores, tools):
    return _rank_average({t: scores[t] for t in tools})


datasets = sorted(p.name for p in (ROOT / "outputs/full_20260923/spatial_variable_genes").iterdir() if p.is_dir())
per = {}
for ds in datasets:
    truth, scores = load(ds)
    if "sparkx" not in scores:
        continue
    single = {t: evaluate(truth, s) for t, s in scores.items()}
    per[ds] = {"truth": truth, "scores": scores, "single": single}

tools_avail = [t for t in TOOLS if sum(t in v["scores"] for v in per.values()) == len(per)]


def _arg(flag):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else None


# --pool a,b,c: fix the pool explicitly (each must have all datasets); --tag x: write *_x.json, leaving the headline files
POOL = _arg("--pool")
TAG = _arg("--tag")
if POOL:
    wanted = POOL.split(",")
    missing = [t for t in wanted if t not in tools_avail]
    if missing:
        sys.exit(f"--pool: {missing} lack output on some datasets (complete: {tools_avail})")
    tools_avail = [t for t in tools_avail if t in wanted]
SUFFIX = f"_{TAG}" if TAG else ""
print(f"datasets: {len(per)}; tools with output on every dataset: {tools_avail}")
# --dump-singles PATH: every tool's own (Kendall, auPRC) per dataset, as the reproduction check computes them
# (per-tool numbers only; used by blind_selection_audit.py)
if _arg("--dump-singles"):
    Path(_arg("--dump-singles")).write_text(json.dumps(
        {"complete_tools": tools_avail, "single": {ds: {t: list(v) for t, v in per[ds]["single"].items()} for ds in per}},
        indent=1))
PAPER_NAME = {"sparkx": "SPARK-X", "moran_i": "Moran's I", "spanve": "Spanve", "spatialde2": "SpatialDE2",
              "somde": "SOMDE", "scgco": "scGCO", "nnsvg": "nnSVG"}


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

if "--final" not in sys.argv:   # per-tool checks while lanes still run compute no R score at all
    print("per-tool checks only; R0-R3 need --final (run once the pool's lanes are done)")
    sys.exit(0)

# R0 / R1
r0 = {ds: v["single"]["sparkx"] for ds, v in per.items()}
r1 = {ds: evaluate(v["truth"], rank_average(v["scores"], [t for t in tools_avail if t in v["scores"]])) for ds, v in per.items()}

_cache = {}


def merged_score(d, tools):
    key = (d, tuple(tools))
    if key not in _cache:
        _cache[key] = per[d]["single"][tools[0]] if len(tools) == 1 else evaluate(per[d]["truth"], rank_average(per[d]["scores"], tools))
    return _cache[key]


def select_on(train):
    """Order tools by training-mean Kendall, pick k by training-mean Kendall of the top-k merge (ties -> smaller k)."""
    order = sorted(tools_avail, key=lambda t: -statistics.mean(per[d]["single"][t][0] for d in train))
    best_k, best_val = 1, -1.0
    for k in range(1, len(order) + 1):
        m = statistics.mean(merged_score(d, order[:k])[0] for d in train)
        if m > best_val:
            best_k, best_val = k, m
    return order[:best_k]


def select_and_score(held, train):
    sel = select_on(train)
    return sel, merged_score(held, sel)


PLATFORMS = ["10x_visium", "10x_xenium", "slide_seqv2", "slide_tag", "dbit_seq", "merfish", "seqfish", "stereo_seq", "starmap"]
platform = lambda ds: next((p for p in PLATFORMS if p in ds.lower()), "other")

# R2: leave-one-dataset-out, global training set
r2, chosen = {}, {}
for held in per:
    chosen[held], r2[held] = select_and_score(held, [d for d in per if d != held])

# R3 (headline, prereg 03:1x): same-platform training datasets when there are at least 3, else R2's global choice
r3, chosen3, basis3 = {}, {}, {}
for held in per:
    others = [d for d in per if d != held]
    same = [d for d in others if platform(d) == platform(held)]
    train = same if len(same) >= 3 else others
    basis3[held] = f"{platform(held)}:{len(same)}" if len(same) >= 3 else "global"
    chosen3[held], r3[held] = select_and_score(held, train)

for name, res in (("R0 SPARK-X", r0), ("R1 all tools", r1), ("R2 LODO top-k", r2), ("R3 platform LODO", r3)):
    print(f"{name:16s} Kendall {statistics.mean(v[0] for v in res.values()):.4f} | auPRC {statistics.mean(v[1] for v in res.values()):.4f}")
from collections import Counter
print("R2 selections:", Counter(tuple(v) for v in chosen.values()).most_common(3))
print("R3 selections:", Counter((basis3[d].split(":")[0], tuple(v)) for d, v in chosen3.items()).most_common(8))
# deployment (prereg 03:1x): the same rule on all benchmark datasets; a platform with >= 3 datasets gets its own list.
# Keys are the registry's canonical platforms, which the agent reads from adata.uns['spatial_metadata']['platform'].
plan = {"global": select_on(list(per)), "by_platform": {}, "rule": "O2 R3 on all 50 benchmark datasets"}
for p in sorted({platform(d) for d in per}):
    members = [d for d in per if platform(d) == p]
    canon = {run_agent.DATASETS[d].get("platform") for d in members}
    if len(members) >= 3 and len(canon) == 1:
        plan["by_platform"][canon.pop()] = select_on(members)
print("deployment plan (used only if R3 is adopted):", plan)
(ROOT / f"outputs/full_20260923_o2_svg_plan{SUFFIX}.json").write_text(json.dumps(plan, indent=1))
(ROOT / f"outputs/full_20260923_o2_svg_ensemble{SUFFIX}.json").write_text(json.dumps(
    {"r0": r0, "r1": r1, "r2": r2, "r2_selection": chosen, "r3": r3, "r3_selection": chosen3, "r3_basis": basis3}, indent=1))
