#!/usr/bin/env python3
"""The run's headline table: what each slice produced, and which column is the answer.

Two columns in this table can each claim to be "the answer", and they disagree:

  pipeline_primary   what `_select_best_domain_col` picked by PAS -- the variable
                     `best`, the one `partition_verdicts` marks `is_primary`, and
                     the one downstream steps receive.
  consensus          the co-association pool of every partition the step made --
                     what the merge set out to hand downstream, and what
                     scripts/score_blind_run.py has been calling the answer.

`best` was never switched to the consensus, so both are reported side by side
rather than one being quietly chosen here. See
docs/tier2/what_the_consensus_actually_buys_20260913.md.

Truth is opened here, after every decision, and feeds nothing.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

DLPFC = tuple(f"dlpfc1515{n:02d}_visium" for n in (7, 8, 9, 10)) + \
        tuple(f"dlpfc1516{n:02d}_visium" for n in (69, 70, 71, 72, 73, 74, 75, 76))


def _primary(section: Path) -> str | None:
    res = section / "result.json"
    if not res.exists():
        return None
    try:
        v = (json.loads(res.read_text()).get("report") or {}).get("partition_verdicts") or {}
    except (json.JSONDecodeError, OSError):
        return None
    for col, rec in v.items():
        if isinstance(rec, dict) and rec.get("is_primary"):
            return col
    return None


def summarize(run_dir: Path) -> dict:
    from run_agent import DATASETS
    from score_blind_run import score as score_run

    rows = []
    for done in sorted(run_dir.glob("*.DONE")):
        key = done.stem
        d = run_dir / key
        row = {"dataset": key}
        try:
            r = score_run(d, (DATASETS.get(key) or {}).get("h5ad_path"))
        except SystemExit as e:
            row["note"] = str(e)[:120]
            rows.append(row)
            continue
        ari = {x["column"]: x["ari"] for x in r["rows"]}
        members = {c: v for c, v in ari.items() if c != "consensus_domains"}
        prim = _primary(d)
        row.update({
            "truth_col": r["truth_col"],
            # A domain score and a cell-type score are answers to different
            # questions; the aggregate below never mixes them.
            "truth_kind": r.get("truth_kind"),
            "k_source": r["k_source"],
            "n_members": len(members),
            "consensus": ari.get("consensus_domains"),
            "pipeline_primary_col": prim,
            "pipeline_primary": ari.get(prim) if prim else None,
            "best_member": max(members.values()) if members else None,
            "best_member_col": (max(members, key=members.get) if members else None),
            "member_mean": round(float(np.mean(list(members.values()))), 4) if members else None,
            "members": {c: members[c] for c in sorted(members)},
        })
        rows.append(row)

    scored = [r for r in rows if r.get("consensus") is not None]
    dl = [r for r in scored if r["dataset"] in DLPFC]

    def _agg(rs: list[dict]) -> dict:
        if not rs:
            return {}
        return {
            "n": len(rs),
            "consensus_mean": round(float(np.mean([r["consensus"] for r in rs])), 4),
            "best_member_mean": round(float(np.mean([r["best_member"] for r in rs])), 4),
            "member_mean_mean": round(float(np.mean([r["member_mean"] for r in rs])), 4),
            "consensus_beats_member_mean": sum(
                1 for r in rs if r["consensus"] > r["member_mean"]),
            "consensus_beats_best_member": sum(
                1 for r in rs if r["consensus"] > r["best_member"]),
            # The cleanest architectural comparison available: same pool, same
            # data, neither side reads truth. "Pool them" against "pick one by
            # PAS" -- which is what the pipeline actually delivers. best_member
            # is an oracle: nothing blind can identify it.
            "consensus_minus_primary_mean": round(float(np.mean(
                [r["consensus"] - r["pipeline_primary"] for r in rs
                 if r["pipeline_primary"] is not None])), 4),
            "consensus_beats_primary": sum(
                1 for r in rs if r["pipeline_primary"] is not None
                and r["consensus"] > r["pipeline_primary"]),
            "primary_is_consensus": sum(
                1 for r in rs if r["pipeline_primary_col"] == "consensus_domains"),
        }

    def _policies(rs: list[dict]) -> dict:
        """What would each way of answering have scored, over the same slices?

        The table compares the consensus against members and against what the
        pipeline picked, but the question a reader asks first is blunter: is any
        of this better than always running one tool? A fixed tool needs no
        selection machinery at all, so it is the baseline the machinery has to
        beat. It is scored with truth across slices, which makes it a mild
        oracle -- stated here rather than hidden.
        """
        if not rs:
            return {}
        out = {
            "always_consensus": round(float(np.mean([r["consensus"] for r in rs])), 4),
            "pipeline_pas_pick": round(float(np.mean(
                [r["pipeline_primary"] for r in rs
                 if r["pipeline_primary"] is not None])), 4),
            "ORACLE_best_member_per_slice": round(float(np.mean(
                [r["best_member"] for r in rs])), 4),
        }
        tools = sorted({c for r in rs for c in r["members"]})
        fixed = {}
        for t in tools:
            vals = [r["members"][t] for r in rs if t in r["members"]]
            if len(vals) == len(rs):
                fixed[t] = round(float(np.mean(vals)), 4)
        out["fixed_single_tool"] = fixed
        if fixed:
            bt = max(fixed, key=fixed.get)
            out["SEMI_ORACLE_best_fixed_tool"] = {"tool": bt, "mean": fixed[bt]}
        return out

    dom = [r for r in scored if r.get("truth_kind") == "domain"]
    ct = [r for r in scored if r.get("truth_kind") == "cell_type"]
    return {"run_dir": str(run_dir), "rows": rows,
            "dlpfc_12": _agg(dl),
            "domain_annotated": _agg(dom),
            "celltype_annotated_NOT_COMPARABLE": _agg(ct),
            "policies_dlpfc_12": _policies(dl),
            "policies_domain_annotated": _policies(dom)}


if __name__ == "__main__":
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        os.environ.get("RUN19_OUT") or (ROOT / "outputs/run20_trace_st_20260913"))
    s = summarize(run)
    print(f"{'dataset':<32}{'K':>14}{'cons':>8}{'primary':>9}{'best':>8}{'mean':>8}  members")
    for r in s["rows"]:
        if r.get("consensus") is None:
            print(f"{r['dataset']:<32}  {r.get('note', 'not scored')}")
            continue
        print(f"{r['dataset']:<32}{str(r['k_source']):>14}"
              f"{r['consensus']:>8.4f}"
              f"{(r['pipeline_primary'] if r['pipeline_primary'] is not None else float('nan')):>9.4f}"
              f"{r['best_member']:>8.4f}{r['member_mean']:>8.4f}  "
              + " ".join(f"{c.replace('_domains','')}={v:.3f}"
                         for c, v in r["members"].items()))
    for name in ("dlpfc_12", "domain_annotated",
                 "celltype_annotated_NOT_COMPARABLE"):
        if s[name]:
            print(f"\n{name}: {json.dumps(s[name])}")
    for name in ("policies_dlpfc_12", "policies_domain_annotated"):
        if s.get(name):
            print(f"\n{name}: {json.dumps(s[name])}")
    dest = run / "summary.json"
    dest.write_text(json.dumps(s, indent=2))
    print(f"\nwritten: {dest}")
