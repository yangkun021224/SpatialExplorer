from pathlib import Path

from spatial_explorer.agent_runtime.artifact_validators import (
    VALIDATOR_REGISTRY,
    validate_artifact_file,
    validate_command_artifacts,
    validator_spec,
)
from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")


def test_all_dry_run_required_artifact_validators_are_registered():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)

    required = {
        artifact.validator
        for task in plan.tasks
        for artifact in task.required_artifacts
        if artifact.validator
    }

    assert required
    assert required <= set(VALIDATOR_REGISTRY)


def test_validator_specs_are_structured_and_non_executing():
    spec = validator_spec("deconvolution_composition_matrix")

    assert spec.name == "deconvolution_composition_matrix"
    assert spec.artifact_type == "prediction"
    assert "spot_id" in spec.required_columns
    assert spec.executes_tools is False
    assert spec.to_dict()["executes_tools"] is False


def test_validate_artifact_file_checks_csv_columns(tmp_path):
    path = tmp_path / "spatial_variable_genes.csv"
    path.write_text("rank,gene,score\n1,g1,0.9\n", encoding="utf-8")

    result = validate_artifact_file(
        validator="svg_ranked_gene_table",
        artifact_path=path,
    )

    assert result.status == "passed"
    assert result.row_count == 1
    assert result.missing_columns == ()
    assert result.executes_tools is False
    assert result.would_score is False


def test_validate_artifact_file_reports_missing_csv_columns(tmp_path):
    path = tmp_path / "bad_svg.csv"
    path.write_text("gene,score\ng1,0.9\n", encoding="utf-8")

    result = validate_artifact_file(
        validator="svg_ranked_gene_table",
        artifact_path=path,
    )

    assert result.status == "failed"
    assert result.missing_columns == ("rank",)


def test_validate_artifact_file_checks_json_keys(tmp_path):
    path = tmp_path / "metrics.json"
    path.write_text(
        '{"Kendall": 0.6, "auPRC": 0.9, "tool": "moran_i"}',
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="svg_leaderboard_metrics",
        artifact_path=path,
    )

    assert result.status == "passed"
    assert result.missing_keys == ()


def test_validate_artifact_file_accepts_nested_metric_keys(tmp_path):
    path = tmp_path / "metrics.json"
    path.write_text(
        '{"tool": "moran_i", "metrics": {"Kendall": 0.6, "auPRC": 0.9}}',
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="svg_leaderboard_metrics",
        artifact_path=path,
    )

    assert result.status == "passed"
    assert result.missing_keys == ()


def test_validate_command_artifacts_combines_results(tmp_path):
    ranked = tmp_path / "spatial_variable_genes.csv"
    ranked.write_text("rank,gene,score\n1,g1,0.9\n", encoding="utf-8")
    metrics = tmp_path / "metrics.json"
    metrics.write_text('{"Kendall": 0.6, "tool": "moran_i"}', encoding="utf-8")

    payload = validate_command_artifacts(
        artifact_paths_by_validator={
            "svg_ranked_gene_table": ranked,
            "svg_leaderboard_metrics": metrics,
        }
    )

    assert payload["schema_version"] == "agent_runtime_artifact_validation.v1"
    assert payload["status"] == "failed"
    assert payload["executes_tools"] is False
    by_validator = {item["validator"]: item for item in payload["results"]}
    assert by_validator["svg_ranked_gene_table"]["status"] == "passed"
    assert by_validator["svg_leaderboard_metrics"]["missing_keys"] == ["auPRC"]


def test_validate_command_artifacts_fails_empty_artifact_set():
    payload = validate_command_artifacts(artifact_paths_by_validator={})

    assert payload["schema_version"] == "agent_runtime_artifact_validation.v1"
    assert payload["status"] == "failed"
    assert payload["results"] == []
    assert payload["value_issues"] == ["no_artifacts_to_validate"]
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False


def test_validate_deconvolution_composition_checks_proportion_semantics(tmp_path):
    path = tmp_path / "bad_deconvolution.csv"
    path.write_text(
        "spot_id,cell_type,proportion\n"
        "spot1,A,0.7\n"
        "spot1,B,0.7\n"
        "spot2,A,-0.1\n"
        "spot2,B,1.1\n",
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="deconvolution_composition_matrix",
        artifact_path=path,
    )

    assert result.status == "failed"
    assert any("proportion_out_of_range" in issue for issue in result.value_issues)
    assert any("spot_proportion_sum_not_one" in issue for issue in result.value_issues)


def test_validate_deconvolution_composition_accepts_wide_matrix(tmp_path):
    path = tmp_path / "cell_type_proportions.csv"
    path.write_text(
        "spot,A,B\n"
        "spot1,0.7,0.3\n"
        "spot2,0.2,0.8\n",
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="deconvolution_composition_matrix",
        artifact_path=path,
    )

    assert result.status == "passed"
    assert result.row_count == 2
    assert result.missing_columns == ()


def test_validate_cci_pathway_prediction_table(tmp_path):
    path = tmp_path / "pathway_predictions.csv"
    path.write_text(
        "pathway_id,predicted_positive,paper_aligned,paper_aligned_dataset_id,paper_aligned_method_config_present\n"
        "hsa04350,true,true,dataset,true\n",
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="cci_pathway_prediction_table",
        artifact_path=path,
    )

    assert result.status == "passed"
    assert result.row_count == 1


def test_validate_cci_pathway_prediction_table_rejects_spatial_contact_proxy(tmp_path):
    path = tmp_path / "inter_domain_spatial_contacts.csv"
    path.write_text(
        "domain_a,domain_b,edge_count,cross_domain,fraction\n"
        "A,B,10,true,0.5\n",
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="cci_pathway_prediction_table",
        artifact_path=path,
    )

    assert result.status == "failed"
    assert result.missing_columns == ("pathway_id", "predicted_positive")


def test_validate_svg_ranked_gene_table_checks_rank_semantics(tmp_path):
    path = tmp_path / "bad_svg.csv"
    path.write_text(
        "rank,gene,score\n1,g1,0.9\n1,g2,0.8\n0,g3,0.7\n",
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="svg_ranked_gene_table",
        artifact_path=path,
    )

    assert result.status == "failed"
    assert "rank_not_unique" in result.value_issues
    assert "rank_not_positive_integer" in result.value_issues


def test_validate_metric_json_checks_metric_ranges(tmp_path):
    path = tmp_path / "metrics.json"
    path.write_text(
        '{"tool": "moran_i", "Kendall": 1.5, "auPRC": 0.8}',
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="svg_leaderboard_metrics",
        artifact_path=path,
    )

    assert result.status == "failed"
    assert "metric_out_of_range:Kendall" in result.value_issues


def test_validate_cci_metrics_accepts_explicitly_uncomputed_avg_f1(tmp_path):
    path = tmp_path / "cci_metrics.v1.json"
    path.write_text(
        "{"
        '"tool": "spacci", '
        '"F1": 0.0, '
        '"Precision": 0.0, '
        '"Recall": 0.0, '
        '"Avg_F1": null, '
        '"Avg_F1_status": "not_computed_paper_definition"'
        "}",
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="cci_f1_precision_recall_metrics",
        artifact_path=path,
    )

    assert result.status == "passed"
    assert result.value_issues == ()


def test_validate_cci_metrics_accepts_core_pathway_f1_schema(tmp_path):
    path = tmp_path / "cci_metrics.v1.json"
    path.write_text(
        "{"
        '"schema_version": "cell_communication_pathway_f1.v1", '
        '"benchmark_claim_ready": true, '
        '"f1": 0.25, '
        '"precision": 0.5, '
        '"recall": 0.1666666667'
        "}",
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="cci_f1_precision_recall_metrics",
        artifact_path=path,
    )

    assert result.status == "passed"
    assert result.missing_keys == ()
    assert result.value_issues == ()


def test_validate_sdd_metrics_accepts_explicitly_uncomputed_chaos(tmp_path):
    path = tmp_path / "sdd_metrics.v1.json"
    path.write_text(
        "{"
        '"dataset_id": "sdd_multislice", '
        '"tool": "graphst", '
        '"ARI": 0.6, '
        '"NMI": 0.7, '
        '"PAS": 0.02, '
        '"CHAOS": null, '
        '"CHAOS_status": "not_computed_by_current_sdd_dispatch", '
        '"metrics": {"ARI": 0.6, "NMI": 0.7, "PAS": 0.02, "CHAOS": null}'
        "}",
        encoding="utf-8",
    )

    result = validate_artifact_file(
        validator="sdd_metric_table",
        artifact_path=path,
    )

    assert result.status == "passed"
    assert result.value_issues == ()
