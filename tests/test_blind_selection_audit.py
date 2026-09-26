"""blind_selection_audit.audit: common-support blind pick, held-out score, selection-only counterfactual."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("blind_selection_audit", ROOT / "scripts/optimization/blind_selection_audit.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_a_tool_missing_the_hard_datasets_does_not_win_the_blind_pick():
    m = _mod()
    # "rctd" skips the hard dataset d3 and would lead on its own datasets; on common support "sparkx" leads
    scores = {"d1": {"sparkx": 0.80, "rctd": 0.79}, "d2": {"sparkx": 0.82, "rctd": 0.81},
              "d3": {"sparkx": 0.40}, "d4": {"sparkx": 0.70, "rctd": 0.60}}
    folds = {d: ([x for x in scores if x != d], [d]) for d in scores}
    paper = {d: 0.5 for d in scores}
    paper_all = {d: {"SPARK-X": 0.5, "RCTD": 0.4} for d in scores}
    r = m.audit("toy", scores, folds, paper, "SPARK-X", True, paper_all)
    assert r["picks"] == {"sparkx": 4} and r["agrees_with_paper_best"] == "4/4"
    assert abs(r["selection_only_diff"]) < 1e-12           # chose the paper's best: no selection loss
    assert r["n_scored"] == 4


def test_selection_only_reports_the_papers_number_for_the_chosen_tool():
    m = _mod()
    scores = {"d1": {"a": 0.9, "b": 0.5}, "d2": {"a": 0.8, "b": 0.6}}
    folds = {d: ([x for x in scores if x != d], [d]) for d in scores}
    paper = {"d1": 0.85, "d2": 0.85}                      # paper best = "B"
    paper_all = {d: {"B": 0.85, "a": 0.80} for d in scores}
    r = m.audit("toy", scores, folds, paper, "B", True, paper_all)
    assert r["picks"] == {"a": 2}
    assert abs(r["diff"] - 0.0) < 1e-12                   # our run of "a": (0.9 + 0.8)/2 = 0.85 = paper best
    assert abs(r["selection_only_diff"] - (-0.05)) < 1e-12  # by the paper's own numbers "a" trails by 0.05
