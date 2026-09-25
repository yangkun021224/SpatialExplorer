"""The cell-type robustness note (prereg celltype_robustness_20260925) under the headline table."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import headline_table  # noqa: E402


def _runs(tmp_path, accs, valid=True):
    d = {}
    for i, a in enumerate(accs):
        d[f"outputs/run{i}"] = {"run_root": f"outputs/run{i}", "valid": valid, "delivered": {"accuracy": a},
                                "members": {f"member_{j}": {"accuracy": a - 0.01 + 0.005 * j} for j in range(3)}}
    f = tmp_path / "scores.json"
    f.write_text(json.dumps(d))
    return f


def test_the_note_reports_every_run_and_calls_it_robust_when_the_mean_holds(tmp_path):
    note = headline_table.celltype_robustness_note(_runs(tmp_path, [0.8801, 0.8876, 0.8700]))
    assert "0.8801 / 0.8876 / 0.8700" in note and "均值 0.8792" in note
    assert "其中 3 次" in note and "稳健" in note and "不稳健" not in note
    assert "9 个单成员" in note


def test_the_note_says_not_robust_when_the_mean_falls_short(tmp_path):
    note = headline_table.celltype_robustness_note(_runs(tmp_path, [0.8801, 0.8600, 0.8600]))
    assert "不稳健" in note and "其中 1 次" in note


def test_runs_whose_rebuild_failed_are_left_out(tmp_path):
    assert headline_table.celltype_robustness_note(_runs(tmp_path, [0.9], valid=False)) is None
    assert headline_table.celltype_robustness_note(tmp_path / "missing.json") is None
