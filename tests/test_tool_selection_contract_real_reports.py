from _artifacts import requires_artifacts
from pathlib import Path

from spatial_explorer.tool_registry import ToolSelectionContract


REAL_REPORTS = {
    "sdmbench_09_151673": "graphst",
    "benchmarkst_mvc": "banksy",
    "istbench_starmap": "banksy",
    "benchmarkst_mhypo_0_04": "banksy",
}


@requires_artifacts('docs/tool_strategy/tool_selection_report_dry_run_real_istbench_starmap.json')
def test_contract_consumes_real_representative_reports():
    root = Path("docs/tool_strategy")

    for dataset, expected_top1 in REAL_REPORTS.items():
        contract = ToolSelectionContract.from_path(
            root / f"tool_selection_report_dry_run_real_{dataset}.json"
        )

        assert contract.dataset_id == dataset
        assert contract.top_tool_ids("spatial_domain_detection", limit=1) == [
            expected_top1
        ]
        assert "spatial_domain_detection" in contract.to_scout_recommendations()
        assert f"dataset={dataset}" in contract.summary_for_planner()
