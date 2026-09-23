from _artifacts import requires_artifacts
from scripts.build_core5_trial_manifest import TRIAL_SPECS, build_manifest, validate_trial_paths


def test_core5_trial_specs_cover_five_non_sdd_functions():
    functions = {trial.function for trial in TRIAL_SPECS}

    assert functions == {
        "quality_control",
        "svg_detection",
        "pathway_enrichment",
        "deconvolution",
        "cell_communication",
    }


# The pathway trial consumes an SVG result from an earlier run (outputs/, never versioned).
@requires_artifacts("outputs/core5_smoke_20260603_docker_representative/svg/svg_result.v1.csv")
def test_core5_trial_manifest_has_valid_schema_and_all_paths_present():
    manifest = build_manifest()

    assert manifest["schema_version"] == "core5_trial_manifest.v1"
    assert manifest["trial_count"] == 5
    assert all(trial["validation"]["paths_ok"] for trial in manifest["trials"])


def test_core5_trial_specs_record_expected_primary_metrics_and_output_contracts():
    by_function = {trial.function: trial for trial in TRIAL_SPECS}

    assert by_function["quality_control"].primary_metric == "downstream_ari_shift"
    assert by_function["svg_detection"].primary_metric == "AUPRC"
    assert by_function["deconvolution"].primary_metric == "JSD"
    assert by_function["cell_communication"].primary_metric == "Pathway_F1"
    assert by_function["pathway_enrichment"].primary_metric == "known_pathway_recovery"
    assert by_function["svg_detection"].output_contract == "svg_result.v1"
    assert by_function["deconvolution"].output_contract == "deconvolution_result.v1"
    assert "nnsvg" in by_function["svg_detection"].candidate_tools
    assert "nsvg" not in by_function["svg_detection"].candidate_tools


def test_core5_trial_specs_prioritize_small_executable_first_trials():
    by_id = {trial.trial_id: trial for trial in TRIAL_SPECS}

    cci = by_id["cci_ipmn_pathway_f1"]
    assert "IPMN_LG1_exprsn_df.csv" in ";".join(cci.dataset_paths)
    assert cci.paper_baseline["ipmn_avg_f1_top"]["CellNEST"] == 0.757
    assert "cellnest" in cci.candidate_tools
    assert "cellnest" in cci.available_now_tools
    assert "spacci" in cci.pending_tools

    pathway = by_id["pathway_svg_to_hallmark_dlpfc"]
    assert pathway.dataset_paths[0].endswith("svg_result.v1.csv")
    assert pathway.primary_metric == "known_pathway_recovery"
    assert "gseapy" in pathway.available_now_tools


def test_core5_trial_specs_distinguish_available_and_pending_tools():
    by_function = {trial.function: trial for trial in TRIAL_SPECS}

    assert "spotsweeper" in by_function["quality_control"].pending_tools
    assert "moran_i" in by_function["svg_detection"].available_now_tools
    assert "sparkx" in by_function["svg_detection"].pending_tools
    assert "tangram" in by_function["deconvolution"].available_now_tools
    assert "spotlight" in by_function["deconvolution"].pending_tools


def test_validate_trial_paths_reports_missing_paths_for_modified_spec():
    trial = TRIAL_SPECS[0]
    modified = trial.__class__(
        **{
            **trial.__dict__,
            "dataset_paths": [*trial.dataset_paths, "data/datasets/does_not_exist.h5ad"],
        }
    )

    validation = validate_trial_paths(modified)

    assert validation["paths_ok"] is False
    assert validation["missing_paths"] == ["data/datasets/does_not_exist.h5ad"]
