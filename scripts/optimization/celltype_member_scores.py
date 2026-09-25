"""Per-member accuracy of a STAMapper consensus run (prereg celltype_robustness_20260925, descriptive).

The pipeline scores the deployed consensus and then deletes its scoring cache, so this rebuilds the scoring
h5ad the way the cell-type template does (obs['celltype_<tool>_labels'] aligned by cell ID, 'unassigned' where
the adapter gave nothing, uns['cell_type_annotation_adapter']['output_csv'] -> the scored CSV) and calls the
headline scorer itself (core8_figures.compute_celltype_metric).

Validity check (prereg): the same rebuild applied to the run's consensus CSV must reproduce the accuracy and
macro-F1 in the run's score.json to 4 decimals; otherwise the member numbers are reported as void.

Usage: celltype_member_scores.py <run_root> [<run_root> ...]   (run_root = .../cell_type_annotation/<dataset>)
"""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
import scipy.sparse as sp

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT))
from spatial_explorer.agent_runtime.core8_figures import compute_celltype_metric
with contextlib.redirect_stdout(io.StringIO()):
    import run_agent

TOOL = "stamapper"


def score_csv(obs: pd.DataFrame, csv: Path, gt_col: str, tmp: Path) -> dict:
    """Rebuild the template's obs column and uns entry for `csv`, then score with the headline scorer."""
    pred = pd.read_csv(csv)
    pred_map = pred.set_index(pred["cell_id"].astype(str))["predicted_celltype"].astype(str)
    labels = pd.Series("unassigned", index=obs.index.astype(str), dtype="object")
    both = labels.index.intersection(pred_map.index)
    labels.loc[both] = pred_map.reindex(both).to_numpy()
    o = obs.copy()
    o[f"celltype_{TOOL}_labels"] = pd.Categorical(labels.to_numpy())
    a = ad.AnnData(X=sp.csr_matrix((len(o), 1), dtype=np.float32), obs=o)
    a.uns["cell_type_annotation_adapter"] = {"tool": TOOL, "output_csv": str(csv)}
    h5 = tmp / "score_cache.h5ad"
    a.write_h5ad(h5)
    _, recs = compute_celltype_metric(h5, tmp, gt_col)
    if not recs:
        raise RuntimeError(f"scorer returned no record for {csv}")
    r = recs[0]
    return {"accuracy": r["agent_value"], "macro_f1": r["macro_f1"], "n_evaluated": r["n_evaluated"],
            "coverage": r["coverage"], "accuracy_all_cells": r["accuracy_all_cells"]}


def run(run_root: Path) -> dict:
    dataset = run_root.name
    entry = run_agent.DATASETS[dataset]
    gt_col = entry["ground_truth_col"]
    obs = ad.read_h5ad(ROOT / entry["h5ad_path"], backed="r").obs.copy()
    obs.index = obs.index.astype(str)
    bridge = run_root / "csv" / "cell_type_adapter_bridge" / TOOL
    delivered = json.loads((run_root / "score.json").read_text())["metrics"][0]
    out = {"run_root": str(run_root.relative_to(ROOT)), "dataset": dataset,
           "delivered": {"accuracy": delivered["agent_value"], "macro_f1": delivered["macro_f1"]}}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        cons = score_csv(obs, bridge / "stamapper_predictions.csv", gt_col, tmp)
        valid = (round(cons["accuracy"], 4) == round(delivered["agent_value"], 4)
                 and round(cons["macro_f1"], 4) == round(delivered["macro_f1"], 4))
        out["consensus_rebuilt"], out["valid"] = cons, bool(valid)
        out["members"] = {}
        for m in sorted(bridge.glob("member_*/stamapper_predictions.csv")):
            out["members"][m.parent.name] = score_csv(obs, m, gt_col, tmp)
    acc = [v["accuracy"] for v in out["members"].values()]
    if acc:
        out["member_summary"] = {"n": len(acc), "mean": float(np.mean(acc)), "sd": float(np.std(acc, ddof=1)) if len(acc) > 1 else None,
                                 "min": float(min(acc)), "max": float(max(acc))}
    return out


def main(argv):
    results = [run(Path(p).resolve()) for p in argv]
    for r in results:
        print(f"{r['run_root']}: delivered {r['delivered']['accuracy']:.4f} / F1 {r['delivered']['macro_f1']:.4f}; "
              f"rebuilt consensus {r['consensus_rebuilt']['accuracy']:.4f} / {r['consensus_rebuilt']['macro_f1']:.4f} -> "
              f"{'VALID' if r['valid'] else 'INVALID (member numbers void)'}")
        if r["valid"]:
            for name, v in r["members"].items():
                print(f"  {name}: accuracy {v['accuracy']:.4f}  macro-F1 {v['macro_f1']:.4f}  n={v['n_evaluated']}  coverage {v['coverage']}")
            s = r.get("member_summary")
            if s:
                print(f"  members: mean {s['mean']:.4f} sd {s['sd']:.4f} range [{s['min']:.4f}, {s['max']:.4f}]")
    dest = ROOT / "outputs" / "celltype_member_scores_20260925.json"
    old = json.loads(dest.read_text()) if dest.exists() else {}
    old.update({r["run_root"]: r for r in results})
    dest.write_text(json.dumps(old, indent=1))
    return 0 if all(r["valid"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
