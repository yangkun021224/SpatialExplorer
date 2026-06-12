from pathlib import Path

from scripts.build_representative_real_profile_reports import (
    REPRESENTATIVE_REAL_PROFILE_SPECS,
    build_representative_real_profile_reports,
)


def test_representative_real_profile_specs_cover_guarded_datasets():
    dataset_names = {spec.dataset_name for spec in REPRESENTATIVE_REAL_PROFILE_SPECS}

    assert dataset_names == {
        "sdmbench_09_151673",
        "benchmarkst_mvc",
        "istbench_starmap",
        "benchmarkst_mhypo_0_04",
    }


def test_build_representative_real_profile_reports_calls_existing_builder(monkeypatch):
    calls = []

    def fake_build_profile_and_selection(**kwargs):
        calls.append(kwargs)
        return {"dataset_name": kwargs["dataset_name"]}, {"dataset_id": kwargs["dataset_name"]}

    monkeypatch.setattr(
        "scripts.build_representative_real_profile_reports.build_profile_and_selection",
        fake_build_profile_and_selection,
    )

    outputs = build_representative_real_profile_reports()

    assert len(calls) == 4
    assert len(outputs) == 4
    by_name = {call["dataset_name"]: call for call in calls}
    assert by_name["sdmbench_09_151673"]["platform_override"] == "visium"
    assert by_name["benchmarkst_mvc"]["platform_override"] == "starmap"
    assert by_name["istbench_starmap"]["platform_override"] == "starmap"
    assert by_name["benchmarkst_mhypo_0_04"]["loader_platform"] == "benchmarkst_mhypo"
    assert by_name["benchmarkst_mhypo_0_04"]["loader_kwargs"] == {"section_id": "-0.04"}

    for call in calls:
        assert call["tasks"] == [
            "spatial_domain_detection",
            "svg_detection",
            "pathway_enrichment",
        ]
        assert Path(call["profile_out"]).name.startswith("data_profile_real_")
        assert Path(call["report_out"]).name.startswith("tool_selection_report_dry_run_real_")
