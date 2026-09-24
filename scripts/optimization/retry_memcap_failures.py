#!/usr/bin/env python3
"""Move aside dataset outputs that failed only because of the lane scheduler's per-job address-space cap
(MemoryError) -- and, with --timeouts, those that ran out of the per-dataset time budget -- so a
`verify_dataset_matrix.py --skip-done` rerun redoes them with a higher cap / longer budget.
Decided on the failure reason alone, never on scores. Usage: retry_memcap_failures.py <out-root>/<function-dir> [--timeouts]"""
import json
import sys
import time
from pathlib import Path

root = Path(sys.argv[1])
timeouts = "--timeouts" in sys.argv[2:]
moved = []
for d in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.endswith("_memcap")):
    score, result = d / "score.json", d / "result.json"
    if not score.exists() or json.loads(score.read_text()).get("score_status") == "SCORED":
        continue
    res = json.loads(result.read_text()) if result.exists() else {}
    reason, status = res.get("reason", "") or "", res.get("status", "")
    if "MemoryError" in reason or (timeouts and status == "TIMEOUT"):
        d.rename(d.with_name(f"{d.name}.{int(time.time())}_memcap"))
        moved.append(d.name)
print(f"moved aside for retry (address-space cap): {moved}")
