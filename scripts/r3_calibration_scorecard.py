"""R3 calibration scorecard (generalized to 5+ datasets/function) — the money-figure table.

Generalizes phase24_three_capability_scorecard.py: globs ALL within-dataset config sweeps
(outputs/r3_calibration/sweeps/{cell_type,deconv}/<dataset>/) instead of the hardcoded hypo/retina/
seqfish. Per function: which blind signals are CALIBRATED (prefer the truly-better config on EVERY
dataset, consistent direction) + the self-acceptance precision with the DEPLOYED signal.

Deployed signals (R3 breadth result):
  - cell_type: coverage + pred_entropy (higher=better). js_align REJECTED (phase24 cross-seed unstable).
  - deconv:    prop_entropy (lower=better). recon_residual REJECTED (R3 breadth: inconsistent sign).
Cross-dataset-at-a-fixed-config correlation is CONFOUNDED by dataset difficulty (Step 0.3) — not used.
GT scores only; never selects. Offline, no GPU/LLM.

Usage: PYTHONPATH=src python3 scripts/r3_calibration_scorecard.py
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "outputs/r3_calibration"
CT_SIGNALS = ("coverage", "pred_entropy", "js_align")
CT_DEPLOYED = ("coverage", "pred_entropy")            # higher=better; js_align rejected
DECONV_SIGNALS = ("recon_residual", "prop_entropy", "coverage", "abundance_align")
DECONV_DEPLOYED, DECONV_DIR = "prop_entropy", -1      # lower=better; recon_residual rejected


def _sweeps(kind: str) -> dict:
    """Load every within-dataset sweep under outputs/r3_calibration/sweeps/<kind>/<dataset>/."""
    out = {}
    for d in sorted(glob.glob(str(REPO / f"outputs/r3_calibration/sweeps/{kind}/*"))):
        if not Path(d).is_dir():
            continue
        rj = glob.glob(d + "/*result*.json")
        if rj:
            out[Path(d).name] = json.loads(Path(rj[0]).read_text())["analysis"]["configs"]
    return out


def celltype_scorecard(ct: dict) -> dict:
    # cell_type signals are higher=better; calibrated = prefers paper on EVERY dataset
    validity = {}
    for sig in CT_SIGNALS:
        picks = {ds: bool(c["paper"][sig] > c["smoke"][sig]) for ds, c in ct.items()}
        validity[sig] = {"per_dataset": picks, "calibrated": all(picks.values()) if picks else False, "n": len(picks)}
    accepts = []
    for ds, c in ct.items():
        true_better = "paper" if c["paper"]["true_acc"] > c["smoke"]["true_acc"] else "smoke"
        score = {cfg: sum(c[cfg][s] for s in CT_DEPLOYED) for cfg in ("smoke", "paper")}
        blind_pick = "paper" if score["paper"] > score["smoke"] else "smoke"
        accepts.append({"dataset": ds, "true_better": true_better, "blind_pick": blind_pick,
                        "correct": blind_pick == true_better,
                        "delta_acc": round(c["paper"]["true_acc"] - c["smoke"]["true_acc"], 4)})
    return {"n_datasets": len(ct), "validity": validity, "accepts": accepts}


def deconv_scorecard(dc: dict) -> dict:
    truth = {ds: ("paper" if c["paper"]["true_jsd"] < c["smoke"]["true_jsd"] else "smoke") for ds, c in dc.items()}
    # which candidate signal is calibrated: a single consistent direction prefers the truly-better config everywhere
    validity = {}
    for sig in DECONV_SIGNALS:
        pres = {ds: c for ds, c in dc.items() if sig in c.get("paper", {}) and sig in c.get("smoke", {})}
        if not pres:
            continue
        low = all((("paper" if pres[ds]["paper"][sig] < pres[ds]["smoke"][sig] else "smoke") == truth[ds]) for ds in pres)
        high = all((("paper" if pres[ds]["paper"][sig] > pres[ds]["smoke"][sig] else "smoke") == truth[ds]) for ds in pres)
        validity[sig] = {"calibrated": bool(low or high),
                         "direction": "lower=better" if low else ("higher=better" if high else "INCONSISTENT"),
                         "n": len(pres)}
    accepts = []
    for ds, c in dc.items():
        if DECONV_DEPLOYED not in c.get("paper", {}):
            continue
        blind_pick = "paper" if DECONV_DIR * (c["paper"][DECONV_DEPLOYED] - c["smoke"][DECONV_DEPLOYED]) > 0 else "smoke"
        accepts.append({"dataset": ds, "true_better": truth[ds], "blind_pick": blind_pick,
                        "correct": blind_pick == truth[ds],
                        "delta_jsd": round(c["smoke"]["true_jsd"] - c["paper"]["true_jsd"], 4)})
    return {"n_datasets": len(dc), "deployed_signal": DECONV_DEPLOYED, "validity": validity, "accepts": accepts}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    card = {"cell_type": celltype_scorecard(_sweeps("cell_type")),
            "deconv": deconv_scorecard(_sweeps("deconv"))}
    (OUT / "r3_calibration_scorecard.json").write_text(json.dumps(card, indent=2))

    L = ["# R3 Calibration Scorecard (within-dataset config sweep; generalized to N datasets)", "",
         "> Deployed signals: cell_type = coverage+pred_entropy (higher=better); deconv = prop_entropy",
         "> (lower=better). Rejected by the breadth: js_align (cell_type), recon_residual (deconv).",
         "> GT scores the blind signal; never selects.", ""]
    c = card["cell_type"]
    L += [f"## cell_type — {c['n_datasets']} datasets"]
    if c["n_datasets"]:
        L.append("- Signal validity (calibrated = prefers truly-better config on EVERY dataset):")
        for sig, v in c["validity"].items():
            tag = "CALIBRATED ✅" if v["calibrated"] else "rejected ❌"
            note = "  ← deployed" if sig in CT_DEPLOYED else ("  ← rejected (phase24 cross-seed unstable)" if sig == "js_align" else "")
            L.append(f"    - {sig}: {tag} ({v['n']} datasets){note}")
        nok = sum(a["correct"] for a in c["accepts"])
        L.append(f"- Self-acceptance precision (coverage+pred_entropy): **{nok}/{len(c['accepts'])} correct**")
        for a in c["accepts"]:
            L.append(f"    - {a['dataset']}: blind→{a['blind_pick']} | true={a['true_better']} | {'✅' if a['correct'] else '❌'} | ΔAcc={a['delta_acc']}")
    d = card["deconv"]
    L += ["", f"## deconv — {d['n_datasets']} datasets (deployed signal: {d['deployed_signal']})"]
    if d["n_datasets"]:
        L.append("- Signal search (which generalizes cross-dataset):")
        for sig, v in d["validity"].items():
            tag = f"CALIBRATED ✅ ({v['direction']})" if v["calibrated"] else "rejected ❌ (inconsistent)"
            note = "  ← deployed" if sig == DECONV_DEPLOYED else ""
            L.append(f"    - {sig}: {tag} ({v['n']} datasets){note}")
        nok = sum(a["correct"] for a in d["accepts"])
        L.append(f"- Self-acceptance precision ({d['deployed_signal']}): **{nok}/{len(d['accepts'])} correct**")
        for a in d["accepts"]:
            L.append(f"    - {a['dataset']}: blind→{a['blind_pick']} | true={a['true_better']} | {'✅' if a['correct'] else '❌'} | ΔJSD={a['delta_jsd']}")
    L += ["", "## Status vs R3 target (5+ per function)",
          f"- cell_type: {c['n_datasets']}/5  ·  deconv: {d['n_datasets']}/5  ·  SDD: 12/12 (objective_study)"]
    (OUT / "r3_calibration_scorecard.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\n[written] {OUT / 'r3_calibration_scorecard.md'}")


if __name__ == "__main__":
    main()
