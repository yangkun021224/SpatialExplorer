"""Cell_type blind-signal CALIBRATION (capability #3) — offline, no GPU/LLM.

Retina disproved `js_align` as a cell_type self-acceptance signal (it preferred the WORSE smoke
config). The rigorous fix is not to pick a signal by intuition but to CALIBRATE candidate signals
across datasets: a trustworthy blind signal must prefer the true-better config on BOTH hypo and
retina. This reads the already-computed prediction results (no re-run) and reports, per candidate
signal, whether the optimization Agent (using that signal) accepts the true-better config on both.

Truth (Accuracy, used only to define "better"): paper > smoke on BOTH datasets.
A signal is CALIBRATED iff the Agent accepts `paper` on BOTH datasets.
"""
from __future__ import annotations

import json
from pathlib import Path

from spatial_explorer.agent_runtime.optimization_agent import (
    Candidate, ObjectiveSpec, select_optimized_candidate)

REPO = Path(__file__).resolve().parent.parent
DATASETS = ["hypo", "retina"]
# candidate GT-free signals (all higher = better) + a per-signal accept margin (signal-scale aware)
SIGNALS = {"coverage": 0.05, "js_align": 0.01, "pred_entropy": 0.05}
REPORT = REPO / "docs/tier2/optimization_agent_celltype_signal_calibration.md"


def load(ds: str) -> dict:
    p = REPO / f"outputs/opt_agent_fidelity_{ds}/fidelity_demo_result.json"
    return json.loads(p.read_text())["analysis"]["configs"]


def main() -> None:
    data = {ds: load(ds) for ds in DATASETS}
    # sanity: paper is the true-better config on both
    truth = {ds: data[ds]["paper"]["true_acc"] > data[ds]["smoke"]["true_acc"] for ds in DATASETS}

    rows = []           # (signal, ds, smoke_val, paper_val, agent_pick, correct)
    calibrated = {}
    for sig, margin in SIGNALS.items():
        picks_paper = {}
        for ds in DATASETS:
            c = data[ds]
            cands = [Candidate(id=n, signals={sig: c[n][sig]}, meta={"k": c[n]["n_pred_types"]})
                     for n in ("smoke", "paper")]
            obj = ObjectiveSpec(weights={sig: 1.0}, directions={sig: +1})
            d = select_optimized_candidate(cands, default_id="smoke", objective=obj, margin=margin)
            picks_paper[ds] = d.accepted_id == "paper"
            rows.append((sig, ds, c["smoke"][sig], c["paper"][sig], d.accepted_id, picks_paper[ds]))
        calibrated[sig] = all(picks_paper[ds] for ds in DATASETS)

    lines = [
        "# Cell_type blind-signal calibration (capability #3) — which signal generalizes?",
        "",
        "> A trustworthy self-acceptance signal must prefer the TRUE-better config (paper, higher",
        f"> Accuracy on both: {truth}) on BOTH datasets. Default=smoke; Agent accepts paper only if the",
        "> blind signal beats default by margin. GT (Accuracy) defines 'better'; the decision is blind.",
        "",
        "| signal | dataset | smoke | paper | Agent pick | prefers true-better? |",
        "|---|---|--:|--:|---|:--:|",
    ]
    for sig, ds, sv, pv, pick, ok in rows:
        lines.append(f"| {sig} | {ds} | {sv:.4f} | {pv:.4f} | {pick} | {'✅' if ok else '❌'} |")
    lines += ["", "## Verdict"]
    for sig in SIGNALS:
        verdict = "CALIBRATED (accepts paper on both → trustworthy)" if calibrated[sig] \
            else "NOT calibrated (fails on ≥1 dataset → do NOT deploy)"
        lines.append(f"- **{sig}**: {verdict}")
    good = [s for s in SIGNALS if calibrated[s]]
    lines += [
        "",
        f"**Recommended cell_type self-acceptance signal(s): {good or 'NONE (keep P2 static paper-default)'}**.",
        "",
        "Method note: this is the capability-#3 discipline — candidate blind signals are validated",
        "cross-dataset against GT OFFLINE, then frozen; only a calibrated signal is trusted at run time.",
        "`js_align` looked fine on hypo alone but fails retina (Goodhart-style) — exactly why single-",
        "dataset validation is insufficient. The framework stays safe regardless (revert-to-default).",
    ]
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n[written] {REPORT}")


if __name__ == "__main__":
    main()
