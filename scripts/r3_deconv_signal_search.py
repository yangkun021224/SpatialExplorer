"""Search for a cross-dataset-calibrated deconv signal on the SpatialBenchmarking sweeps.

phase24 deployed `recon_residual` (validated on 1 dataset). R3 breadth: for each candidate GT-free
signal, check whether ONE consistent direction makes it prefer the truly-better (lower-JSD) config on
EVERY dataset. The signal that generalizes is the deployable deconv calibration signal; the rest are
rejected (the same reject-then-keep discipline used for cell_type / SDD). GT only scores.

Usage: PYTHONPATH=src python3 scripts/r3_deconv_signal_search.py
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SIGNALS = ("recon_residual", "prop_entropy", "coverage", "abundance_align")
OUT = REPO / "outputs/r3_calibration"


def main():
    dc = {}
    for d in sorted(glob.glob(str(REPO / "outputs/r3_calibration/sweeps/deconv/*"))):
        rj = glob.glob(d + "/*result*.json")
        if rj:
            dc[Path(d).name] = json.loads(Path(rj[0]).read_text())["analysis"]["configs"]
    truth = {ds: ("paper" if c["paper"]["true_jsd"] < c["smoke"]["true_jsd"] else "smoke")
             for ds, c in dc.items()}

    L = ["# R3 deconv signal search (which GT-free signal generalizes cross-dataset)", "",
         f"Datasets ({len(dc)}): {list(dc)}",
         f"Truly-better config (lower JSD): {truth}", ""]
    report = {"datasets": list(dc), "truth": truth, "signals": {}}
    for sig in SIGNALS:
        pres = {ds: c for ds, c in dc.items() if sig in c.get("paper", {}) and sig in c.get("smoke", {})}
        if not pres:
            continue
        low = all((("paper" if pres[ds]["paper"][sig] < pres[ds]["smoke"][sig] else "smoke") == truth[ds]) for ds in pres)
        high = all((("paper" if pres[ds]["paper"][sig] > pres[ds]["smoke"][sig] else "smoke") == truth[ds]) for ds in pres)
        direction = "lower=better" if low else ("higher=better" if high else "INCONSISTENT")
        deltas = {ds: round(pres[ds]["paper"][sig] - pres[ds]["smoke"][sig], 4) for ds in pres}
        report["signals"][sig] = {"calibrated": bool(low or high), "direction": direction,
                                  "n": len(pres), "paper_minus_smoke": deltas}
        L.append(f"- **{sig}**: calibrated={low or high} · direction={direction} · n={len(pres)}")
        L.append(f"    paper−smoke per dataset: {deltas}")
    winners = [s for s, v in report["signals"].items() if v["calibrated"]]
    L += ["", f"## Generalizing deconv signal(s): {winners or 'NONE'}",
          "Deployable = a signal calibrated (consistent direction) on every dataset; others rejected."]
    (OUT / "r3_deconv_signal_search.md").write_text("\n".join(L) + "\n")
    (OUT / "r3_deconv_signal_search.json").write_text(json.dumps(report, indent=2))
    print("\n".join(L))


if __name__ == "__main__":
    main()
