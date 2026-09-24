#!/usr/bin/env python3
"""Move aside dataset outputs that failed only because of the lane scheduler's per-job address-space cap
(MemoryError), so a `verify_dataset_matrix.py --skip-done` rerun redoes them with a higher cap.
Decided on the failure reason alone, never on scores. Usage: retry_memcap_failures.py <out-root>/<function-dir>"""
import json
import sys
import time
from pathlib import Path

root = Path(sys.argv[1])
moved = []
for d in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.endswith("_memcap")):
    score, result = d / "score.json", d / "result.json"
    if not score.exists() or json.loads(score.read_text()).get("score_status") == "SCORED":
        continue
    reason = json.loads(result.read_text()).get("reason", "") if result.exists() else ""
    if "MemoryError" in reason:
        d.rename(d.with_name(f"{d.name}.{int(time.time())}_memcap"))
        moved.append(d.name)
print(f"moved aside for retry (address-space cap): {moved}")
