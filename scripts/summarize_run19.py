#!/usr/bin/env python3
"""One table of the benchmark metrics every finished dataset of a run19-style root scored against its paper target.

Reads <root>/<dataset>/analysis_report.json (benchmark_metrics, written by the Core8 report) plus the driver's
<dataset>.DONE markers, and prints a markdown table; --json writes the rows next to the root. Read-only.
Usage: python scripts/summarize_run19.py outputs/final_19_benchmark_20260928 [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def rows_for(root: Path) -> list[dict]:
    rows = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        rep = d / "analysis_report.json"
        done = (root / f"{d.name}.DONE").exists()
        if not rep.is_file():
            rows.append({"dataset": d.name, "status": "running or failed" if not done else "no report"})
            continue
        report = json.loads(rep.read_text(encoding="utf-8"))
        metrics = report.get("benchmark_metrics") or []
        if not metrics:
            rows.append({"dataset": d.name, "status": "done, no benchmark metric" if done else "report only"})
        for m in metrics:
            rows.append({"dataset": d.name, "status": "done" if done else "report only",
                         "function": m.get("function"), "metric": m.get("metric"),
                         "agent": m.get("agent_value"), "agent_method": m.get("agent_method"),
                         "target": m.get("target_value"), "target_method": m.get("best_method"),
                         "delta": m.get("delta"), "selection_basis": m.get("selection_basis")})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root)
    rows = rows_for(root)
    f = lambda v: f"{v:.4f}" if isinstance(v, (int, float)) else ("—" if v in (None, "") else str(v))
    print("| dataset | status | function | metric | agent | method | paper target | target method | delta |")
    print("|---|---|---|---|---:|---|---:|---|---:|")
    for r in rows:
        print(f"| {r['dataset']} | {r['status']} | {r.get('function') or '—'} | {r.get('metric') or '—'} | {f(r.get('agent'))} | "
              f"{r.get('agent_method') or '—'} | {f(r.get('target'))} | {r.get('target_method') or '—'} | {f(r.get('delta'))} |")
    if a.json:
        (root / "summary_metrics.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
