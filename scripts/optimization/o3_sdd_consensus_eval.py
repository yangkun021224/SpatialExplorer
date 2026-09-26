"""O3b evaluation (prereg sdd_v2_consensus_20260923, O3b): S3+ leave-one-slice-out top-k consensus, S2+ all-tool."""
import contextlib
import io
import json
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from sklearn.metrics import adjusted_rand_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT))
with contextlib.redirect_stdout(io.StringIO()):
    import run_agent

SLICES = ["151507", "151508", "151509", "151510", "151669", "151670", "151671", "151672",
          "151673", "151674", "151675", "151676"]
M = ROOT / "outputs/matrix"
DONOR = {sl: ("Br5292" if sl < "151600" else "Br5595" if sl < "151673" else "Br8100") for sl in SLICES}
FOLDS = {"slice": {h: [s for s in SLICES if s != h] for h in SLICES},          # leave-one-slice-out (reference)
         "donor": {h: [s for s in SLICES if DONOR[s] != DONOR[h]] for h in SLICES}}  # leave-one-donor-out (headline)


def cell_path(sl, tool):
    return M / f"dlpfc{sl}_visium" / tool / "rep0"


# candidate tools: complete (labels + >=3 ok restarts) on all 12 slices
all_tools = sorted({p.name for sl in SLICES for p in (M / f"dlpfc{sl}_visium").iterdir() if p.is_dir()})
def complete(tool):
    for sl in SLICES:
        d = cell_path(sl, tool)
        if not (d / "labels.npz").exists():
            return False
        c = json.loads((d / "cell.json").read_text())
        if (c.get("n_restarts_ok") or 0) < 3:
            return False
    return True
TOOLS = [t for t in all_tools if complete(t)]
print("complete tools:", TOOLS, "| incomplete:", [t for t in all_tools if t not in TOOLS])


def _arg(flag):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else None


# --pool a,b,c: fix the pool explicitly (each must be complete on all 12 slices); --tag x: write *_x.json.
# Without --pool every complete tool is pooled, so v2 is reproduced only with its own pool:
#   --pool banksy,deepst,graphst,novae,sedr,spagcn,stagate   (prereg sdd_v2_consensus, 09-24 13:10)
POOL, TAG = _arg("--pool"), _arg("--tag")
# --max-k N caps how many top tools a rule may merge (v4, user-authorised post hoc: --max-k 1 = the best single
# tool by training ARI, its restarts' consensus, smoothed). Unset = every k, as in v2 / v3.
MAX_K = int(_arg("--max-k") or 0) or None
kmax = lambda n: min(n, MAX_K) if MAX_K else n
if POOL:
    missing = [t for t in POOL.split(",") if t not in TOOLS]
    if missing:
        sys.exit(f"--pool: {missing} are not complete on all 12 slices (complete: {TOOLS})")
    TOOLS = [t for t in TOOLS if t in POOL.split(",")]
    print("pool fixed by --pool:", TOOLS)
SUFFIX = f"_{TAG}" if TAG else ""

# per-tool per-slice mean single-restart ARI (from the recorded restarts; scored after all decisions in v1)
restart_ari = {t: {sl: statistics.mean(r["ari"] for r in json.loads((cell_path(sl, t) / "cell.json").read_text())["restarts"]
                                     if r.get("ari") is not None) for sl in SLICES} for t in TOOLS}

if "--final" not in sys.argv:   # while the pool's lanes still run: per-tool numbers only, no consensus score
    print("single-restart means:", {t: round(statistics.mean(restart_ari[t].values()), 4) for t in TOOLS})
    print("per-tool only; the consensus scores need --final (run once the pool's lanes are done)")
    sys.exit(0)

orders, needed = {}, {sl: set() for sl in SLICES}
for scheme, folds in FOLDS.items():
    for h, train in folds.items():
        order = sorted(TOOLS, key=lambda t: -statistics.mean(restart_ari[t][s] for s in train))
        orders[(scheme, h)] = order
        for k in range(1, kmax(len(order)) + 1):
            pref = tuple(sorted(order[:k]))
            for s in SLICES:
                needed[s].add(pref)
for s in SLICES:
    needed[s].add(tuple(sorted(TOOLS)))   # S2+
# deployment plan: the same S4+ rule trained on all 12 slices (used only if the prereg adopts it)
order_all = sorted(TOOLS, key=lambda t: -statistics.mean(restart_ari[t][s] for s in SLICES))
for k in range(1, kmax(len(order_all)) + 1):
    for s in SLICES:
        needed[s].add(tuple(sorted(order_all[:k])))

def refine(lab, nbr):
    """GraphST refine_label: each spot takes the most common label among its 50 nearest other spots
    (ties -> the label met first in nearest-first order, as max(list, key=list.count) does)."""
    codes, uniq = pd.factorize(pd.Series(lab).astype(str))
    out = np.empty(len(codes), dtype=np.int64)
    for i, row in enumerate(nbr):
        nc = codes[row]
        cnt = np.bincount(nc, minlength=len(uniq))
        best = np.flatnonzero(cnt == cnt.max())
        out[i] = best[0] if len(best) == 1 else nc[np.isin(nc, best)][0]
    return uniq[out]


ari, ari_ref = {}, {}
for sl in SLICES:
    with contextlib.redirect_stdout(io.StringIO()):
        _, _, adata, gt = run_agent._load_data(f"dlpfc{sl}_visium")
    truth = adata.obs["original_domain"] if "original_domain" in adata.obs else adata.obs[gt]
    truth.index = adata.obs_names.astype(str)
    labels, k_target = {}, None
    for t in TOOLS:
        z = np.load(cell_path(sl, t) / "labels.npz", allow_pickle=True)
        names = z["obs_names"].astype(str)
        labels[t] = [pd.Series(z[f], index=names) for f in z.files if f.startswith("restart_")]
        k_target = json.loads((cell_path(sl, t) / "cell.json").read_text()).get("n_clusters_target") or k_target
    common = sorted(set(truth.dropna().index).intersection(*[set(s.index) for ls in labels.values() for s in ls]))
    y = truth.loc[common].astype(str).to_numpy()
    n = len(common)
    xy = pd.DataFrame(np.asarray(adata.obsm["spatial"], dtype=float), index=adata.obs_names.astype(str)).loc[common].to_numpy()
    d2 = ((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1)
    nbr = np.argsort(d2, axis=1)[:, 1:51]   # GraphST: argsort of the distance row, positions 1..50
    del d2
    co_sum, n_parts = {}, {}
    for t in TOOLS:
        acc = np.zeros((n, n), dtype=np.float32)
        for s in labels[t]:
            code = pd.factorize(s.loc[common].fillna("unassigned").astype(str))[0]
            acc += (code[:, None] == code[None, :]).astype(np.float32)
        co_sum[t], n_parts[t] = acc, len(labels[t])
    for subset in needed[sl]:
        co = sum(co_sum[t] for t in subset) / float(sum(n_parts[t] for t in subset))
        dist = np.clip(1.0 - co, 0.0, 1.0); np.fill_diagonal(dist, 0.0)
        lab = fcluster(linkage(squareform(dist, checks=False), method="average"), int(k_target), criterion="maxclust")
        ari[(sl, subset)] = adjusted_rand_score(y, lab.astype(str))
        ari_ref[(sl, subset)] = adjusted_rand_score(y, refine(lab, nbr))
    del co_sum
    print(f"{sl}: n={n} K={k_target} computed {len(needed[sl])} consensus runs", flush=True)

s3, picks = {"slice": {}, "donor": {}}, {"slice": {}, "donor": {}}
for scheme, folds in FOLDS.items():
    for h, train in folds.items():
        order = orders[(scheme, h)]
        # ties -> smaller k (max returns the first maximum)
        best_k = max(range(1, kmax(len(order)) + 1), key=lambda k: statistics.mean(ari[(s, tuple(sorted(order[:k])))] for s in train))
        picks[scheme][h] = order[:best_k]
        s3[scheme][h] = ari[(h, tuple(sorted(order[:best_k])))]
s4 = {}
for h, train in FOLDS["donor"].items():   # S4+: refined consensus, k chosen on refined training ARI, leave-one-donor-out
    order = orders[("donor", h)]
    best_k = max(range(1, kmax(len(order)) + 1), key=lambda k: statistics.mean(ari_ref[(s, tuple(sorted(order[:k])))] for s in train))
    picks.setdefault("s4_donor", {})[h] = order[:best_k]
    s4[h] = ari_ref[(h, tuple(sorted(order[:best_k])))]
s2 = {sl: ari[(sl, tuple(sorted(TOOLS)))] for sl in SLICES}
mean = lambda d: statistics.mean(d.values())
print(f"\nS3+ leave-one-DONOR-out: {mean(s3['donor']):.4f} | S3+ leave-one-slice-out: {mean(s3['slice']):.4f} "
      f"| S2+ all-tool consensus: {mean(s2):.4f}")
print(f"S4+ refined, leave-one-DONOR-out (headline v2, prereg 22:4x item 3): {mean(s4):.4f}")
print(f"S4+ picks:", {DONOR[h]: p for h, p in picks["s4_donor"].items()})
print("single-restart means:", {t: round(statistics.mean(restart_ari[t].values()), 4) for t in TOOLS})
print("S3+ donor picks:", {DONOR[h]: p for h, p in picks["donor"].items()})
print("S3+ slice picks:", picks["slice"])
k_all = max(range(1, kmax(len(order_all)) + 1),
            key=lambda k: statistics.mean(ari_ref[(s, tuple(sorted(order_all[:k])))] for s in SLICES))
plan = {"tools": order_all[:k_all], "refine": "GraphST refine_label, 50 nearest spots", "pool": TOOLS,
        "rule": "S4+ trained on all 12 DLPFC slices (tool order by mean single-restart ARI, k by refined consensus ARI)"}
print("deployment plan (used only if adopted):", plan["tools"])
(ROOT / f"outputs/o3_sdd_plan{SUFFIX}.json").write_text(json.dumps(plan, indent=1))
(ROOT / f"outputs/o3b_sdd_consensus{SUFFIX}.json").write_text(json.dumps(
    {"tools": TOOLS, "s4plus_donor": s4, "s3plus_donor": s3["donor"], "s3plus_slice": s3["slice"], "s2plus": s2, "picks": picks,
     "restart_ari": restart_ari}, indent=1))
