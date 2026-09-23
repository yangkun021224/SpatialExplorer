"""Paper baselines attached to the simulation benchmarks' scoring records.

run_agent passed only SDD targets to the scoring hooks, so SVG and SpatialBenchmarking
records always read target "(n/a)". _benchmark_targets_for_dataset supplies each
benchmark's best published method per metric (scoring only, never selection).
"""
from __future__ import annotations

import contextlib
import io

from _artifacts import requires_artifacts

_SVG_TARGETS = "data/targets/svg/svg_target_to_beat.csv"
_SB_BASELINE = "data/functions/deconv/baseline/SpatialBenchmarking_Figure4/PCC.csv"


def _run_agent():
    with contextlib.redirect_stdout(io.StringIO()):
        import run_agent
    return run_agent


@requires_artifacts(_SVG_TARGETS)
def test_svg_simulation_dataset_gets_its_best_published_method_per_metric():
    targets = _run_agent()._benchmark_targets_for_dataset("svg_01_10x_visium_mouse_brain")
    assert set(targets) == {"Kendall", "auPRC"}
    value, method = targets["Kendall"]
    assert 0.0 < value <= 1.0 and "Li & Pinello 2025" in method


@requires_artifacts(_SB_BASELINE)
def test_spatialbenchmarking_picks_max_for_similarity_and_min_for_error():
    targets = _run_agent()._benchmark_targets_for_dataset("deconv_sb_dataset14")
    assert set(targets) == {"PCC", "SSIM", "RMSE", "JSD"}
    # dataset 14: SpatialDWLS has the best mean PCC in Figure 4 (0.9258)
    assert targets["PCC"][1].startswith("SpatialDWLS") and abs(targets["PCC"][0] - 0.9258) < 1e-3
    assert targets["RMSE"][0] < 0.2 and targets["JSD"][0] < 0.5


def test_datasets_without_a_simulation_baseline_get_none():
    assert _run_agent()._benchmark_targets_for_dataset("dlpfc151673_visium") is None
    assert _run_agent()._benchmark_targets_for_dataset("not_a_dataset") is None
