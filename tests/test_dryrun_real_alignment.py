from _artifacts import requires_artifacts
from scripts.build_dryrun_real_alignment import (
    build_alignment_rows,
    build_real_profile_alignment_rows,
)


@requires_artifacts('docs/validation_audits/representative_execution_table_20260602.csv')
def test_dryrun_alignment_matches_representative_best_tools():
    rows = build_alignment_rows()

    assert len(rows) == 4
    by_dataset = {row["dataset"]: row for row in rows}

    expected = {
        "sdmbench_09_151673": "graphst",
        "benchmarkst_mvc": "banksy",
        "istbench_starmap": "banksy",
        "benchmarkst_mhypo_0_04": "banksy",
    }

    for dataset, tool_id in expected.items():
        row = by_dataset[dataset]
        assert row["real_best_tool"] == tool_id
        assert row["dryrun_top1_tool"] == tool_id
        assert row["top1_matches_real_best"] is True


@requires_artifacts('docs/validation_audits/representative_execution_table_20260602.csv')
def test_real_profile_dryrun_alignment_matches_representative_best_tools():
    rows = build_real_profile_alignment_rows()

    assert len(rows) == 4
    by_dataset = {row["dataset"]: row for row in rows}

    expected = {
        "sdmbench_09_151673": "graphst",
        "benchmarkst_mvc": "banksy",
        "istbench_starmap": "banksy",
        "benchmarkst_mhypo_0_04": "banksy",
    }

    for dataset, tool_id in expected.items():
        row = by_dataset[dataset]
        assert row["real_best_tool"] == tool_id
        assert row["dryrun_top1_tool"] == tool_id
        assert row["top1_matches_real_best"] is True
