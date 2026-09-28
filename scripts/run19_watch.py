#!/usr/bin/env python3
"""Is the new architecture actually executing, dataset by dataset?

A 13-hour run that silently skips the consensus still exits 0 and still writes
a result.json. The failure would only surface at scoring time, after the hours
are spent. This reads each finished dataset's logs for the markers the
architecture prints and says which ones are missing, so a bypass is caught on
the first slice instead of the last.

Markers, and what their absence means:
  GRANULARITY_LADDER        the ladder never ran -- one granularity, not three
  LADDER_RUNG_PARTITIONS    rung partitions were not collected for pooling
  SDD_RESTART / GRAPHST_RESTART
                            restarts did not run (or did not announce themselves); the GraphST template, the only
                            tool of the Visium plan since v4, prints GRAPHST_RESTART, the runner templates SDD_RESTART
  CONSENSUS_DOMAINS         no consensus column: the answer is a single tool again
  CONSENSUS_SKIPPED         the consensus refused -- fewer than three partitions
  CONSENSUS_DEGENERATE      linkage returned a different cluster count than asked
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(os.environ.get("RUN19_OUT") or (ROOT / "outputs/final_19_benchmark"))

WANT = ("GRANULARITY_LADDER", "LADDER_RUNG_PARTITIONS", ("SDD_RESTART", "GRAPHST_RESTART"), "CONSENSUS_DOMAINS")
ALARM = ("CONSENSUS_SKIPPED", "CONSENSUS_DEGENERATE", "tool pool NOT derived")


def _nb_output(path: Path) -> str:
    """Only what the notebook PRINTED, never its source.

    The first version of this read the .ipynb whole. Every marker string also
    appears in the print statement that emits it, so a run where the consensus
    was skipped and a run where it succeeded both 'contained' every marker --
    and the alarm strings fired on runs that never hit them. The dry run showed
    CONSENSUS_SKIPPED on the very run measured at 0.9803 reproducibility. A
    check that cannot fail is not a check.
    """
    import json
    try:
        nb = json.loads(path.read_text(errors="ignore"))
    except (OSError, ValueError):
        return ""
    out = []
    for cell in nb.get("cells", []):
        for o in cell.get("outputs", []):
            for key in ("text", "traceback"):
                v = o.get(key)
                if isinstance(v, list):
                    out.extend(str(x) for x in v)
                elif isinstance(v, str):
                    out.append(v)
            data = o.get("data") or {}
            v = data.get("text/plain")
            if isinstance(v, list):
                out.extend(str(x) for x in v)
            elif isinstance(v, str):
                out.append(v)
    return "\n".join(out)


def _text(d: Path) -> str:
    parts = []
    for p in list(d.glob("*.log")) + list(d.rglob("run_log.txt")):
        if p.is_file():
            try:
                parts.append(p.read_text(errors="ignore"))
            except OSError:
                pass
    for p in d.rglob("*.ipynb"):
        parts.append(_nb_output(p))
    return "\n".join(parts)


def main() -> int:
    if not OUT.exists():
        print(f"no run directory at {OUT}")
        return 1
    keys = sorted(p.stem for p in OUT.glob("*.DONE"))
    running = sorted(d.name for d in OUT.iterdir()
                     if d.is_dir() and not (OUT / f"{d.name}.DONE").exists())
    print(f"{OUT}\n  finished {len(keys)}  in flight {running}\n")
    label = lambda w: (w[0] if isinstance(w, tuple) else w).split('_')[0][:7]
    print(f"{'dataset':<32}" + "".join(f"{label(w):>9}" for w in WANT) + "   alarms")
    bad = 0
    for k in keys:
        d = OUT / k
        blob = _text(d) + "\n" + ((OUT / f"{k}.log").read_text(errors="ignore")
                                  if (OUT / f"{k}.log").is_file() else "")
        marks = []
        for w in WANT:
            n = sum(len(re.findall(re.escape(a), blob)) for a in (w if isinstance(w, tuple) else (w,)))
            marks.append(f"{n:>9}" if n else f"{'MISSING':>9}")
        alarms = [a for a in ALARM if a in blob]
        if any("MISSING" in m for m in marks) or alarms:
            bad += 1
        print(f"{k:<32}" + "".join(marks) + "   " + (", ".join(alarms) or "-"))
    print(f"\n{len(keys) - bad}/{len(keys)} finished datasets carry every marker")
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
