#!/usr/bin/env python3
"""Score the tool x dataset matrix against the preregistered criteria.

Rules implemented here are fixed in
`docs/tier2/prereg/tool_dataset_matrix_and_robustness_metric.md` and this file
was written before any matrix cell past the two instrument checks existed, so
the analysis could not be shaped by the numbers it would produce.

  A(t, d)    ARI of tool t on dataset d, averaged over repetitions (not the
             best of them -- best-of-N is the cherry-pick the red lines forbid)
  MEDIAN(d)  median over tools: what a user who does not know which tool to
             use gets by picking one. This is the system's real counterfactual.
  FIXED*(d)  the single tool with the best mean over all datasets, chosen with
             hindsight. A tool that cannot run on d scores 0 there, because a
             user committed to it gets no answer; the "ran only" column is
             printed beside it every time, never instead of it.
  ORACLE(d)  max over tools -- an upper bound, not a reachable policy.

C1/C2/C3 are the claim's acceptance criteria; see the prereg. Both the
unweighted and the study-grouped aggregation are always reported.

Truth enters only here, to score decisions the matrix already made.

    python scripts/matrix_report.py            # tables + outputs/.../REPORT.json
    python scripts/matrix_report.py --no-consensus   # skip the O(n^2) simulation
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
OUT_ROOT = ROOT / "outputs/tool_dataset_matrix"
PLAN_PATH = OUT_ROOT / "PLAN.json"
RUN_DIR = ROOT / "outputs/run20_trace_st_20260913"


# ───────────────────────── loading ─────────────────────────

def tools_for(plan: dict, pool: str = "all") -> list[str]:
    """The tool list a report should use.

    `base` is the four tools the original 180-cell matrix was built from, and
    every verdict already published refers to that pool. `all` adds the tools
    accepted by prereg/pool_expansion.md stage 1. Both must stay reachable:
    criterion X2 compares the expanded pool against the base pool, so a report
    that could only see one of them could not evaluate it.
    """
    base = list(plan["tools"])
    if pool == "base":
        return base
    exp_path = OUT_ROOT / "PLAN_EXPANSION.json"
    if not exp_path.is_file():
        return base
    extra = [t for t in json.loads(exp_path.read_text())["tools"] if t not in base]
    return base + extra


def all_cells(plan: dict) -> list[dict]:
    """Base manifest plus the expansion manifest, if one has been frozen."""
    cells = list(plan["cells"])
    exp_path = OUT_ROOT / "PLAN_EXPANSION.json"
    if exp_path.is_file():
        cells += json.loads(exp_path.read_text())["cells"]
    return cells


def load_cells(plan: dict) -> dict:
    """(dataset, tool, rep) -> cell dict, for cells that finished."""
    cells = {}
    for c in all_cells(plan):
        f = OUT_ROOT / c["dataset"] / c["tool"] / f"rep{c['rep']}" / "cell.json"
        if not f.is_file():
            continue
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        cells[(c["dataset"], c["tool"], c["rep"])] = d
    return cells


def tool_scores(cells: dict, datasets: list[str], tools: list[str]) -> tuple[dict, dict, dict]:
    """A(t,d) as the mean over reps, its SD, and how many reps contributed."""
    A, SD, N = {}, {}, {}
    for d in datasets:
        for t in tools:
            vals = [
                c["delivered"]["ari"]
                for (dd, tt, _), c in cells.items()
                if dd == d and tt == t and c.get("status") == "ok"
                and isinstance(c.get("delivered"), dict)
            ]
            N[(t, d)] = len(vals)
            if vals:
                A[(t, d)] = float(np.mean(vals))
                SD[(t, d)] = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
    return A, SD, N


# ───────────────────── policies, from labels ─────────────────────

def consensus_from_labels(dataset: str, rep: int, tools: list[str]):
    """Co-association consensus over every restart partition of every tool.

    Same construction as the pipeline's emitted consensus (analyst_agent
    `_consensus_lines`): co-association over the pooled partitions, average
    linkage on 1 - C, cut at k with maxclust. ONE DIFFERENCE, recorded rather
    than hidden: the pipeline pools its granularity-ladder rungs (k-1, k, k+1)
    as well, and this matrix stores only the restarts at k. So this reproduces
    the pooling of restarts across tools, not the ladder. The report prints
    run20's own consensus beside it so the ladder's contribution is visible
    instead of assumed.
    """
    parts, k, obs, present = [], None, None, set()
    for t in tools:
        f = OUT_ROOT / dataset / t / f"rep{rep}"
        cj, lz = f / "cell.json", f / "labels.npz"
        if not (cj.is_file() and lz.is_file()):
            continue
        meta = json.loads(cj.read_text())
        if meta.get("status") != "ok":
            continue
        k = k or meta.get("n_clusters_target")
        z = np.load(lz, allow_pickle=True)
        names = np.asarray(z["obs_names"], dtype=object)
        # Two tools' label vectors are only poolable if row i means the same
        # spot in both. They do come from copies of one cached adata, so they
        # agree -- but "they should agree" is how a silent misalignment gets
        # into a consensus, and a misaligned co-association still returns a
        # number. Check it instead.
        if obs is None:
            obs = names
        elif not np.array_equal(obs, names):
            return None, f"{t} obs_names differ from the earlier tools' -- not poolable"
        present.add(t)
        for key in z.files:
            if key.startswith("restart_"):
                parts.append(np.asarray(z[key], dtype=object))
    # A pool missing a tool is a different pool. While the matrix is filling, a
    # rep where only graphst finished would otherwise be scored as a four-tool
    # consensus and averaged in beside the complete ones.
    if present != set(tools):
        return None, f"missing {sorted(set(tools) - present)} in this repetition"
    if len(parts) < 3 or k is None or obs is None:
        return None, f"only {len(parts)} partitions (the pipeline needs 3)"

    n = len(parts[0])
    need = (n * n * 4) * 3
    free = None
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                free = int(line.split()[1]) * 1024
                break
    except OSError:
        pass
    if free is not None and need > free:
        return None, (f"co-association needs ~{need/1e9:.1f} GB for {n} obs, "
                      f"{free/1e9:.1f} GB available")

    import pandas as pd
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform

    co = np.zeros((n, n), dtype=np.float32)
    for p in parts:
        code = pd.factorize(pd.Series(p).fillna("unassigned").astype(str))[0]
        co += (code[:, None] == code[None, :]).astype(np.float32)
    co /= float(len(parts))
    dist = np.clip(1.0 - co, 0.0, 1.0)
    np.fill_diagonal(dist, 0.0)
    lab = fcluster(linkage(squareform(dist, checks=False), method="average"),
                   int(k), criterion="maxclust").astype(str)
    return pd.Series(lab, index=obs), f"{len(parts)} partitions, k={k}"


def truth_of(dataset: str, truth_col: str):
    """Truth as a Series indexed by obs_names, so callers must align, not assume."""
    import anndata as ad
    a = ad.read_h5ad(str(RUN_DIR / dataset / "data" / "adata_cache.h5ad"), backed="r")
    return a.obs[truth_col].astype(str)


def ari(pred, truth) -> float:
    """pred and truth are both Series keyed by obs_name; aligned here explicitly."""
    from sklearn.metrics import adjusted_rand_score
    pred = pred.reindex(truth.index)
    ok = truth.isin(("nan", "NaN", "None", "")) | pred.isna()
    keep = ~ok
    return float(adjusted_rand_score(truth[keep].to_numpy(), pred[keep].to_numpy()))


# ───────────────────────── aggregation ─────────────────────────

def aggregate(values: dict, datasets: list[str], groups: dict) -> tuple[float, float]:
    """(unweighted mean over datasets, mean over study groups)."""
    vals = [values[d] for d in datasets if d in values]
    by_group = defaultdict(list)
    for d in datasets:
        if d in values:
            by_group[groups[d]].append(values[d])
    grouped = [float(np.mean(v)) for v in by_group.values()]
    return (float(np.mean(vals)) if vals else float("nan"),
            float(np.mean(grouped)) if grouped else float("nan"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-consensus", action="store_true")
    ap.add_argument("--pool", default="all", choices=["base", "all"],
                    help="base = 原 4 工具池；all = 含扩池工具")
    args = ap.parse_args()

    if not PLAN_PATH.is_file():
        print("no PLAN.json -- run scripts/matrix_driver.py --plan first")
        return 1
    plan = json.loads(PLAN_PATH.read_text())
    tools = tools_for(plan, args.pool)
    print(f"工具池 ({args.pool}): {tools}")
    ds_meta = {d["dataset"]: d for d in plan["datasets"]}
    datasets = list(ds_meta)
    groups = {d: ds_meta[d]["group"] for d in datasets}
    cells = load_cells(plan)

    A, SD, N = tool_scores(cells, datasets, tools)
    complete = [d for d in datasets if all(N.get((t, d), 0) > 0 for t in tools)]
    print(f"cells finished: {len(cells)}/{len(plan['cells'])}   "
          f"datasets with all {len(tools)} tools measured: {len(complete)}/{len(datasets)}\n")

    # A partial table is for watching the run, not for deciding anything. Say so
    # where it cannot be missed -- a criterion evaluated on 3 of 15 datasets
    # reads exactly like one evaluated on all 15 unless the page says otherwise.
    partial = len(complete) < len(datasets) or len(cells) < len(plan["cells"])
    if partial:
        print("*" * 78)
        print("*** NOT A VERDICT: the matrix is incomplete "
              f"({len(cells)}/{len(plan['cells'])} cells, "
              f"{len(complete)}/{len(datasets)} datasets ready).")
        print("*** Numbers below are for checking that the script works. The "
              "preregistered")
        print("*** criteria are adjudicated only on the finished matrix.")
        print("*" * 78 + "\n")

    # ── the matrix ──
    hdr = f"{'dataset':<30}" + "".join(f"{t:>10}" for t in tools) + f"{'MEDIAN':>9}{'ORACLE':>9}"
    print(hdr); print("-" * len(hdr))
    for d in datasets:
        row = f"{d[:28]:<30}"
        vals = []
        for t in tools:
            if (t, d) in A:
                row += f"{A[(t,d)]:>10.3f}"; vals.append(A[(t, d)])
            else:
                row += f"{'--':>10}"
        row += (f"{np.median(vals):>9.3f}{max(vals):>9.3f}" if vals
                else f"{'--':>9}{'--':>9}")
        print(row)

    # ── noise model: how far apart are two runs of the same cell ──
    print("\nnoise model (SD of ARI over repetitions, per tool):")
    for t in tools:
        sds = [SD[(t, d)] for d in datasets if N.get((t, d), 0) > 1]
        reps = [N[(t, d)] for d in datasets if (t, d) in N]
        if sds:
            print(f"  {t:<10} mean SD {np.mean(sds):.4f}   max SD {max(sds):.4f}   "
                  f"min detectable difference ~{2*np.mean(sds):.4f}   "
                  f"(n={len(sds)} datasets with >1 rep)")
        else:
            print(f"  {t:<10} not enough repetitions yet "
                  f"(max reps on any dataset: {max(reps) if reps else 0})")

    if not complete:
        print("\nno dataset has every tool measured yet -- baselines not computable")
        return 0

    # ── the three baselines, per the prereg ──
    median_d = {d: float(np.median([A[(t, d)] for t in tools if (t, d) in A]))
                for d in complete}
    oracle_d = {d: float(max(A[(t, d)] for t in tools if (t, d) in A)) for d in complete}
    tool_mean = {t: float(np.mean([A.get((t, d), 0.0) for d in complete])) for t in tools}
    t_star = max(tool_mean, key=lambda t: tool_mean[t])
    fixed_d = {d: A.get((t_star, d), 0.0) for d in complete}

    print(f"\nFIXED* = {t_star} (best mean over datasets, chosen with hindsight)")
    for t in tools:
        ran = [A[(t, d)] for d in complete if (t, d) in A]
        print(f"  {t:<10} all-datasets {tool_mean[t]:.4f}   "
              f"ran-only {np.mean(ran) if ran else float('nan'):.4f} on {len(ran)}/{len(complete)}")

    # ── policies ──
    policies: dict[str, dict] = {}
    policies["MEDIAN (pick one at random)"] = median_d
    policies[f"FIXED* ({t_star})"] = fixed_d

    if not args.no_consensus:
        print("\nsimulating the consensus from saved labels ...")
        cons_d: dict[str, float] = {}
        for d in complete:
            per_rep, whys = [], []
            truth = truth_of(d, ds_meta[d]["truth_col"])
            for r in range(plan["n_reps"]):
                lab, why = consensus_from_labels(d, r, tools)
                whys.append(why)
                if lab is None:
                    continue
                per_rep.append(ari(lab, truth))
            if per_rep:
                cons_d[d] = float(np.mean(per_rep))
                print(f"  {d:<30}{cons_d[d]:.4f}  over {len(per_rep)} rep(s)")
            else:
                print(f"  {d:<30}not computed: {whys[0] if whys else 'no reps'}")
        if cons_d:
            policies["CONSENSUS (co-association)"] = cons_d

    # The deduplicated consensus, once its own prereg (D1/D2/D3) has accepted
    # the rule. Loaded from that adjudication's output rather than recomputed,
    # so the two reports cannot silently disagree about what "deduped" means.
    dd = OUT_ROOT / "DEDUPE_REPORT.json"
    if dd.is_file():
        d_j = json.loads(dd.read_text())
        if d_j.get("D1_pass") and d_j.get("D2_pass") and d_j.get("D3_pass"):
            ded = {r["dataset"]: r["after"] for r in d_j["rows"]
                   if r["dataset"] in complete}
            if ded:
                policies["CONSENSUS + dedupe (accepted rule)"] = ded
        else:
            print(f"\n(dedupe rule not accepted by its own criteria "
                  f"D1={d_j.get('D1_pass')} D2={d_j.get('D2_pass')} "
                  f"D3={d_j.get('D3_pass')} -- not scored here)")

    # run20's own delivered numbers, for reference, from its summary
    s = RUN_DIR / "summary.json"
    if s.is_file():
        rows = {r["dataset"]: r for r in json.loads(s.read_text())["rows"]}
        r20c = {d: rows[d]["consensus"] for d in complete
                if d in rows and rows[d].get("consensus") is not None}
        if r20c:
            policies["run20 consensus (ladder included)"] = r20c

    # ── the scorecard ──
    print(f"\n{'policy':<38}{'unweighted':>12}{'grouped':>10}"
          f"{'regret':>9}{'worst':>8}{'>=MEDIAN':>10}")
    print("-" * 87)
    scorecard = {}
    for name, vals in policies.items():
        ds = [d for d in complete if d in vals]
        uw, gw = aggregate(vals, ds, groups)
        reg = {d: oracle_d[d] - vals[d] for d in ds}
        ruw, _ = aggregate(reg, ds, groups)
        worst = max(reg.values()) if reg else float("nan")
        ge = sum(1 for d in ds if vals[d] >= median_d[d] - 1e-12)
        print(f"{name:<38}{uw:>12.4f}{gw:>10.4f}{ruw:>9.4f}{worst:>8.4f}"
              f"{ge:>7}/{len(ds)}")
        scorecard[name] = {"unweighted": uw, "grouped": gw, "mean_regret": ruw,
                           "worst_regret": worst, "ge_median": f"{ge}/{len(ds)}",
                           "n_datasets": len(ds)}
    uw, gw = aggregate(oracle_d, complete, groups)
    print(f"{'ORACLE (upper bound, not a policy)':<38}{uw:>12.4f}{gw:>10.4f}"
          f"{0.0:>9.4f}{0.0:>8.4f}{len(complete):>7}/{len(complete)}")

    # ── C1 / C2 / C3 ──
    # celltype_merfish_retina is the DISCOVERY dataset for the dedupe rule: the
    # mechanism was found there and its numbers were seen before the rule was
    # written. Judging a dedupe-dependent policy on it is not independent
    # evidence, so every criterion is reported twice -- on all datasets, and
    # with retina held out. Neither version is hidden.
    DISCOVERY = {"celltype_merfish_retina"}

    def criteria(name: str):
        vals = policies.get(name)
        if not vals:
            return
        f = scorecard[f"FIXED* ({t_star})"]
        for scope, ds in (("all datasets", complete),
                          ("retina held out", [d for d in complete
                                               if d not in DISCOVERY])):
            ds = [d for d in ds if d in vals]
            if not ds:
                continue
            uw, gw = aggregate(vals, ds, groups)
            reg = {d: oracle_d[d] - vals[d] for d in ds}
            worst = max(reg.values())
            ge = sum(1 for d in ds if vals[d] >= median_d[d] - 1e-12)
            f_ds = [d for d in ds if d in fixed_d]
            _, f_gw = aggregate(fixed_d, f_ds, groups)
            f_worst = max(oracle_d[d] - fixed_d[d] for d in f_ds)
            print(f"\n  {name}  ({scope}, n={len(ds)}):")
            for label, ok, detail in [
                ("C1  >= MEDIAN on >=90%", ge >= 0.9 * len(ds),
                 f"{ge}/{len(ds)} = {ge/len(ds):.0%}"),
                ("C2  mean >= FIXED*", gw >= f_gw,
                 f"grouped {gw:.4f} vs {f_gw:.4f}"),
                ("C3  worst regret <= FIXED*", worst <= f_worst,
                 f"{worst:.4f} vs {f_worst:.4f}"),
            ]:
                print(f"    [{'PASS' if ok else 'FAIL'}]  {label:<28}{detail}")

    print("\npreregistered criteria (docs/tier2/prereg/"
          "tool_dataset_matrix_and_robustness_metric.md):")
    criteria("CONSENSUS (co-association)")
    criteria("CONSENSUS + dedupe (accepted rule)")
    print("\n  C1 alone  -> may claim only 'better than picking at random'.")
    print("  C1+C2+C3  -> may claim 'no fixed choice of tool does better'.")

    # ── self-check: does this report reproduce run20's own per-tool numbers? ──
    print("\nself-check vs run20 summary.json (same tool, same dataset):")
    if s.is_file():
        rows = {r["dataset"]: r for r in json.loads(s.read_text())["rows"]}
        diffs = []
        for d in complete:
            for t in tools:
                got, want = A.get((t, d)), (rows.get(d, {}).get("members") or {}).get(f"{t}_domains")
                if got is not None and want is not None:
                    diffs.append(abs(got - want))
        if diffs:
            print(f"  {len(diffs)} overlapping cells | mean |diff| {np.mean(diffs):.4f} "
                  f"| max {max(diffs):.4f}")
            print("  (a large max is expected where run20 ran one repetition and this "
                  "averages three; a large MEAN would mean the two measure different things)")
        else:
            print("  no overlapping cells to check")

    out = OUT_ROOT / "REPORT.json"
    out.write_text(json.dumps({
        "fixed_star": t_star, "tool_mean_all_datasets": tool_mean,
        "n_cells_done": len(cells), "n_cells_planned": len(plan["cells"]),
        "datasets_complete": complete, "scorecard": scorecard,
        "A": {f"{t}|{d}": v for (t, d), v in A.items()},
        "SD": {f"{t}|{d}": v for (t, d), v in SD.items()},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
