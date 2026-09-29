#!/usr/bin/env python3
"""Verify a finished run19 root: every dataset complete, no silent failure, DLPFC equal to the deployed-path replay,
every scored SDD row the delivered column, and the consensus delivered wherever the step made one.

Read-only. Exit status 1 if any check fails; each check says how many items it compared, so a check that
compared nothing cannot pass silently.
Usage: python scripts/verify_run19.py outputs/final_19_benchmark_20260928 [--replay outputs/sdd_deployed_path_20260927/results.json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from pathlib import Path

DATASETS = ([f"dlpfc{s}_visium" for s in ("151507", "151508", "151509", "151510", "151669", "151670", "151671",
                                          "151672", "151673", "151674", "151675", "151676")]
            + ["starmap_benchmarkst", "her2st_f1", "ipmn_hg1_cci", "seqfish_plus_deconv", "mosta_e105_cci",
               "celltype_merfish_retina", "celltype_merfish_hypothalamic"])
FAILURE_MARKERS = ("Traceback", "DIRECT_TOOL_FAILED", "CELLTYPE_ADAPTER_FALLBACK", "Cell execution timed out")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--replay", default="outputs/sdd_deployed_path_20260927/results.json")
    a = ap.parse_args(argv)
    root = Path(a.root)
    problems: list[str] = []

    complete = [k for k in DATASETS if (root / f"{k}.DONE").is_file() and (root / k / "analysis_report.json").is_file()
                and (root / k / "result.json").is_file()]
    for k in sorted(set(DATASETS) - set(complete)):
        problems.append(f"incomplete: {k}")
    print(f"complete: {len(complete)}/{len(DATASETS)}")

    scanned = 0
    for k in complete:
        log = root / f"{k}.log"
        if not log.is_file():
            problems.append(f"no log: {k}")
            continue
        text = log.read_text(encoding="utf-8", errors="replace")
        scanned += 1
        for marker in FAILURE_MARKERS:
            if marker in text:
                problems.append(f"{k}: '{marker}' x{text.count(marker)}")
    print(f"logs scanned: {scanned}")

    replay = json.loads(Path(a.replay).read_text())
    dlpfc = {}
    for k in complete:
        if not k.startswith("dlpfc"):
            continue
        for m in json.loads((root / k / "analysis_report.json").read_text())["benchmark_metrics"]:
            if m["function"] == "spatial_domain_detection" and m["metric"] == "ARI":
                dlpfc[k[5:11]] = m["agent_value"]
    compared = [s for s in dlpfc if s in replay]
    for s in compared:
        if abs(replay[s]["consensus_domains"]["ari"] - dlpfc[s]) > 5e-5:
            problems.append(f"DLPFC {s}: report {dlpfc[s]} vs replay {replay[s]['consensus_domains']['ari']:.4f}")
    if len(compared) != 12:
        problems.append(f"DLPFC replay compared {len(compared)} slices, expected 12")
    mean = round(statistics.mean(dlpfc.values()), 4) if dlpfc else None
    print(f"DLPFC: {len(compared)} slices compared with the replay, mean ARI {mean}")

    scored = 0
    for k in complete:
        rep = json.loads((root / k / "result.json").read_text())["report"]
        delivered = rep.get("delivered_domain_col")
        scores = root / k / "csv" / "sdd_metric_scores.csv"
        tools = {r["tool"] for r in csv.DictReader(scores.open())} if scores.is_file() else set()
        for m in json.loads((root / k / "analysis_report.json").read_text()).get("benchmark_metrics") or []:
            if m["function"] == "spatial_domain_detection" and m["metric"] == "ARI":
                scored += 1
                want = "consensus" if delivered == "consensus_domains" else re.sub(r"_domains$", "", str(delivered))
                if m.get("selection_basis") != "pipeline_delivered" or m.get("agent_method") != want:
                    problems.append(f"{k}: scored {m.get('agent_method')} ({m.get('selection_basis')}), delivered {delivered}")
        if "consensus" in tools and delivered != "consensus_domains":
            problems.append(f"{k}: the step made a consensus but delivered {delivered}")
    print(f"scored SDD rows checked: {scored}")

    for p in problems:
        print("PROBLEM:", p)
    print("VERIFIED" if not problems else f"{len(problems)} PROBLEM(S)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
