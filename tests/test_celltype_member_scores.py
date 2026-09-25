"""celltype_member_scores rebuilds the template's label column and scores it with the headline scorer."""
import importlib.util
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "celltype_member_scores", ROOT / "scripts/optimization/celltype_member_scores.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_score_csv_follows_template_and_headline_scorer(tmp_path):
    m = _load()
    cells = [f"c{i}" for i in range(20)]
    obs = pd.DataFrame({"celltype": ["Astrocyte"] * 12 + ["Microglia"] * 8}, index=cells)
    # the adapter labelled 16 of 20 cells (c16-c19 are filled 'unassigned' by the template);
    # c10, c11 are wrong; the rest are right -> 14/16 on the labelled cells, 14/20 on all cells
    pred = ["Astrocyte"] * 10 + ["Microglia"] * 2 + ["Microglia"] * 4
    csv = tmp_path / "pred.csv"
    pd.DataFrame({"cell_id": cells[:16], "predicted_celltype": pred}).to_csv(csv, index=False)
    work = tmp_path / "work"
    work.mkdir()
    r = m.score_csv(obs, csv, "celltype", work)
    assert r["accuracy"] == round(14 / 16, 4)
    assert r["n_evaluated"] == 16
    assert r["coverage"] == 0.8
    assert r["accuracy_all_cells"] == 0.7


def test_score_csv_aligns_by_cell_id_not_row_order(tmp_path):
    m = _load()
    cells = [f"c{i}" for i in range(12)]
    obs = pd.DataFrame({"celltype": ["Astrocyte", "Microglia"] * 6}, index=cells)
    truth = dict(zip(cells, obs["celltype"]))
    shuffled = list(reversed(cells))
    csv = tmp_path / "pred.csv"
    pd.DataFrame({"cell_id": shuffled, "predicted_celltype": [truth[c] for c in shuffled]}).to_csv(csv, index=False)
    work = tmp_path / "work"
    work.mkdir()
    assert m.score_csv(obs, csv, "celltype", work)["accuracy"] == 1.0
