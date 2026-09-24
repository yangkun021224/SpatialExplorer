"""O1 (prereg deconv_ensemble_20260923): per-tool scores, equal-weight ensemble, GT-free medoid pick,
and the leave-one-dataset-out version L1 (addendum 22:0x) that the headline table reports."""
import contextlib, io, itertools, json, statistics, sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT))
from spatial_explorer.agent_runtime.core8_figures import _read_backed_var_uns
from spatial_explorer.core5.deconvolution_metrics import score_spatialbenchmarking_prediction, spatialbenchmarking_label
from spatial_explorer.core5.deconvolution_ensemble import equal_weight_ensemble   # the same rule the agent runs
with contextlib.redirect_stdout(io.StringIO()):
    import run_agent

TOOLS = {"spatialdwls": ROOT / "outputs/full_20260923_deconv_spatialdwls_sb",   # prereg 02:5x: runDWLSDeconv pipeline
         "stride": ROOT / "outputs/full_20260923_deconv_stride_sb2",   # prereg 02:4x: STRIDE_pipeline.sh-faithful rerun
         "rctd": ROOT / "outputs/full_20260923_deconv_rctd_sb", "cell2location": ROOT / "outputs/full_20260923_deconv_c2l_sb",
         # prereg 03:43 / 03:54: pool completed under the same inclusion rule (Tangram; not SPOTlight)
         "tangram": ROOT / "outputs/full_20260923_deconv_tangram_sb"}   # SPOTlight not pooled (prereg 03:54)
METRICS = ("PCC", "SSIM", "RMSE", "JSD")


def load_pred(tool, ds):
    run = TOOLS[tool] / "deconvolution" / ds
    sc = run / "score.json"
    if not run.exists() or not sc.exists() or json.loads(sc.read_text()).get("score_status") != "SCORED":
        return None
    p = pd.read_csv(run / "csv/deconvolution_adapter_bridge" / tool / "deconvolution_result.v1.csv", index_col=0)
    p.index = p.index.astype(str)
    p = p.drop(columns=[c for c in p.columns if str(c).lower() == "unassigned"])
    p.columns = [spatialbenchmarking_label(c) for c in p.columns]
    p = p.T.groupby(level=0).sum().T
    s = p.sum(axis=1).replace(0, np.nan)
    p = p.div(s, axis=0).fillna(0.0)
    # prereg addendum: degenerate output (no spatial signal) is excluded -- looks at the prediction only
    if float(p.std(axis=0).mean()) < 0.01:
        return None
    return p


def jsd_rows(a, b):
    a = a.to_numpy() + 1e-12; b = b.to_numpy() + 1e-12
    a = a / a.sum(1, keepdims=True); b = b / b.sum(1, keepdims=True); m = (a + b) / 2
    kl = lambda x, y: (x * np.log(x / y)).sum(1)
    return float(np.mean(0.5 * kl(a, m) + 0.5 * kl(b, m)))


def ensemble(aligned, tools):
    ens = sum(aligned[t] for t in tools) / len(tools)
    return ens.div(ens.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)


def pick(d, *keys):
    return {m: (float(d[m]) if isinstance(d.get(m), (int, float)) else None) for m in keys}


FINAL = "--final" in sys.argv
out = {}
datasets = sorted({p.name for t in TOOLS.values() if (t / "deconvolution").is_dir()
                  for p in (t / "deconvolution").glob("deconv_sb_*") if p.is_dir()},
                  key=lambda n: (n.endswith("_r"), int(n.split("dataset")[1].split("_")[0])))
for ds in datasets:
    preds = {t: p for t in TOOLS if (p := load_pred(t, ds)) is not None}
    if not preds:
        continue
    _, uns, obs_names = _read_backed_var_uns(ROOT / run_agent.DATASETS[ds]["h5ad_path"])
    density = uns["density"].copy(); density.index = obs_names
    spots = sorted(set.intersection(*(set(p.index) for p in preds.values())), key=lambda x: int(x) if x.isdigit() else x)
    cols = sorted(set().union(*(p.columns for p in preds.values())))
    aligned = {t: p.reindex(index=spots, columns=cols, fill_value=0.0) for t, p in preds.items()}
    if not FINAL:   # per-tool scores only while lanes still run: no ensemble score is computed
        out[ds] = {"tools": sorted(aligned),
                   "scores": {t: pick(score_spatialbenchmarking_prediction(density, equal_weight_ensemble({t: preds[t]})[0]),
                                      *METRICS) for t in aligned}}   # a single tool, scored exactly as under --final
        continue
    # every subset of the pool -> the ensemble of its members that produced output here (cached by that member set)
    by_members, subsets = {}, {}
    for r in range(1, len(TOOLS) + 1):
        for combo in itertools.combinations(sorted(TOOLS), r):
            members = tuple(t for t in combo if t in aligned)
            if not members:
                continue
            if members not in by_members:
                ens, _ = equal_weight_ensemble({t: preds[t] for t in members})
                by_members[members] = pick(score_spatialbenchmarking_prediction(density, ens), *METRICS)
            subsets["+".join(combo)] = dict(by_members[members], members=list(members))
    scores = {t: by_members[(t,)] for t in aligned}
    scores["ensemble"] = by_members[tuple(sorted(aligned))]
    if len(aligned) >= 2:
        others = {t: jsd_rows(aligned[t], sum(v for k, v in aligned.items() if k != t) / (len(aligned) - 1)) for t in aligned}
        medoid = min(others, key=others.get)
        scores["medoid_pick"] = dict(scores[medoid], tool=medoid)
    tg = run_agent._benchmark_targets_for_dataset(ds) or {}
    out[ds] = {"tools": sorted(aligned), "scores": scores, "subsets": subsets,
               "target": {m: tg.get(m) for m in ("PCC", "JSD")}}
    print(f"{ds}: tools {sorted(aligned)}", flush=True)

rows = list(out)
if not FINAL:
    for t in TOOLS:
        vals = [out[d]["scores"][t] for d in rows if t in out[d]["scores"]]
        if vals:
            print(f"{t:16s} n={len(vals):2d} mean PCC {statistics.mean(v['PCC'] for v in vals):.4f} "
                  f"JSD {statistics.mean(v['JSD'] for v in vals):.4f}")
    print("per-tool scores only; the ensembles and L1 need --final (run once the pool's lanes are done)")
    sys.exit(0)
# L1: leave-one-dataset-out top-k (addendum 22:0x)
tool_pcc = {t: {d: out[d]["scores"][t]["PCC"] for d in rows if t in out[d]["scores"]} for t in TOOLS}


def select_on(train):
    """Order tools by training-mean PCC; k = the top-k ensemble with the best training-mean PCC (ties -> smaller k)."""
    tmean = lambda t: statistics.mean(v for d, v in tool_pcc[t].items() if d in train) \
        if any(d in train for d in tool_pcc[t]) else float("-inf")
    order = sorted(TOOLS, key=lambda t: (-tmean(t), t))
    best_k, best_val = None, float("-inf")
    for k in range(1, len(order) + 1):
        key = "+".join(sorted(order[:k]))
        vals = [out[d]["subsets"][key]["PCC"] for d in train if key in out[d]["subsets"]]
        if vals and statistics.mean(vals) > best_val + 1e-12:
            best_k, best_val = k, statistics.mean(vals)
    return "+".join(sorted(order[:best_k]))


l1, l1_sel = {}, {}
for held in rows:
    sel = select_on([d for d in rows if d != held])
    l1_sel[held] = sel
    if sel in out[held]["subsets"]:
        l1[held] = out[held]["subsets"][sel]
for d in rows:
    out[d]["l1"] = dict(l1[d], selection=l1_sel[d]) if d in l1 else {"selection": l1_sel[d], "missing": True}

# L2 (addendum 09-24 18:0x): the same leave-one-dataset-out frame, selecting by mean PCC - mean JSD
tool_pj = {t: {d: (out[d]["scores"][t]["PCC"], out[d]["scores"][t]["JSD"]) for d in rows if t in out[d]["scores"]}
           for t in TOOLS}


def pcc_minus_jsd(pairs):
    return statistics.mean(p for p, _ in pairs) - statistics.mean(j for _, j in pairs)


def select_on_combined(train):
    """Order tools by training mean PCC - mean JSD; k = the top-k ensemble with the best training value (ties -> smaller k)."""
    def tscore(t):
        pairs = [v for d, v in tool_pj[t].items() if d in train]
        return pcc_minus_jsd(pairs) if pairs else float("-inf")
    order = sorted(TOOLS, key=lambda t: (-tscore(t), t))
    best_k, best_val = None, float("-inf")
    for k in range(1, len(order) + 1):
        key = "+".join(sorted(order[:k]))
        pairs = [(out[d]["subsets"][key]["PCC"], out[d]["subsets"][key]["JSD"]) for d in train if key in out[d]["subsets"]]
        if pairs and pcc_minus_jsd(pairs) > best_val + 1e-12:
            best_k, best_val = k, pcc_minus_jsd(pairs)
    return "+".join(sorted(order[:best_k]))


l2, l2_sel = {}, {}
for held in rows:
    sel = select_on_combined([d for d in rows if d != held])
    l2_sel[held] = sel
    if sel in out[held]["subsets"]:
        l2[held] = out[held]["subsets"][sel]
for d in rows:
    out[d]["l2"] = dict(l2[d], selection=l2_sel[d]) if d in l2 else {"selection": l2_sel[d], "missing": True}


def gaps(vals, metric, higher):
    g = []
    for ds, s in vals.items():
        t = out[ds]["target"].get(metric)
        if s and t and isinstance(s.get(metric), float):
            g.append((s[metric] - t[0]) if higher else (t[0] - s[metric]))
    return g


print(f"\ndatasets with >=1 tool: {len(rows)}")
report = {k: {d: out[d]["scores"].get(k) for d in rows if out[d]["scores"].get(k)}
          for k in list(TOOLS) + ["ensemble", "medoid_pick"]}
report["L1 (LODO top-k)"] = l1
report["L2 (PCC - JSD)"] = l2
for key, vals in report.items():
    gp, gj = gaps(vals, "PCC", True), gaps(vals, "JSD", False)
    if gp:
        print(f"{key:16s} n={len(vals):2d} mean PCC {statistics.mean(v['PCC'] for v in vals.values()):.4f} "
              f"JSD {statistics.mean(v['JSD'] for v in vals.values()):.4f} | vs per-dataset best: PCC gap median "
              f"{statistics.median(gp):+.3f} reach {sum(x >= 0 for x in gp)}/{len(gp)}, JSD gap median {statistics.median(gj):+.3f}")
from collections import Counter
print("L1 selections:", Counter(l1_sel.values()).most_common())
print("L2 selections:", Counter(l2_sel.values()).most_common())
# deployment (prereg 02:0x): the same rule on all benchmark datasets -> SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS
deploy = select_on(rows).split("+")
print("deployment tools (used only if L1 is adopted):", deploy)
(ROOT / "outputs/full_20260923_o1_deploy.json").write_text(json.dumps(
    {"SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS": ",".join(deploy), "rule": "O1 L1 on all benchmark datasets"}, indent=1))
deploy2 = select_on_combined(rows).split("+")
print("L2 deployment tools (used only if L2 is adopted):", deploy2)
(ROOT / "outputs/full_20260923_o1_deploy_l2.json").write_text(json.dumps(
    {"SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS": ",".join(deploy2), "rule": "O1 L2 (mean PCC - mean JSD) on all benchmark datasets"},
    indent=1))
(ROOT / "outputs/full_20260923_o1_ensemble.json").write_text(json.dumps(out, indent=1, default=str))
