import json

from scripts.build_svg_expansion_evidence import (
    build_svg_expansion_evidence,
    write_svg_expansion_evidence,
)


def test_build_svg_expansion_evidence_adds_target_context(tmp_path):
    result = tmp_path / "batch" / "svg_trial_result.v1.json"
    result.parent.mkdir()
    result.write_text(
        json.dumps(
            {
                "mode": "execute_adapters",
                "method_results": [
                    {
                        "method": "sparkx",
                        "dataset": "d1",
                        "status": "completed",
                        "n_genes_ranked": 100,
                        "join_key": "feature_name:Row.names",
                        "n_joined_rows": 100,
                        "aupr": 0.99,
                        "kendall": 0.7,
                        "truth_csv": "truth.csv",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    coverage = tmp_path / "coverage.json"
    coverage.write_text(
        json.dumps(
            {
                "dataset_coverage": [
                    {
                        "dataset_id": "d1",
                        "platform": "DBiT_seq",
                        "target_leaders": {
                            "Kendall": {"leader_method": "SPARK-X", "target_value": 0.8},
                            "auPRC": {"leader_method": "SPARK-X", "target_value": 0.995},
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    payload = build_svg_expansion_evidence(result_jsons=[result], coverage_json=coverage)

    assert payload["schema_version"] == "svg_expansion_evidence.v1"
    assert payload["evidence_level"] == "bounded_adapter_execution"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["summary"]["n_completed"] == 1
    assert payload["summary"]["completed_platform_count"] == 1
    assert payload["by_method"]["sparkx"]["mean_aupr"] == 0.99
    assert payload["runs"][0]["platform"] == "DBiT_seq"
    assert payload["runs"][0]["kendall_paper_leader"] == "SPARK-X"
    assert payload["runs"][0]["auprc_paper_target"] == 0.995


def test_build_svg_expansion_evidence_prefers_completed_retry_rows(tmp_path):
    failed_result = tmp_path / "old_batch" / "svg_trial_result.v1.json"
    failed_result.parent.mkdir()
    failed_result.write_text(
        json.dumps(
            {
                "mode": "execute_adapters",
                "method_results": [
                    {
                        "method": "scgco",
                        "dataset": "d1",
                        "status": "failed",
                        "n_genes_ranked": 0,
                        "error": "module 'numpy' has no attribute 'in1d'",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    retry_result = tmp_path / "retry_batch" / "svg_trial_result.v1.json"
    retry_result.parent.mkdir()
    retry_result.write_text(
        json.dumps(
            {
                "mode": "execute_adapters",
                "method_results": [
                    {
                        "method": "scgco",
                        "dataset": "d1",
                        "status": "completed",
                        "n_genes_ranked": 80,
                        "join_key": "feature_name",
                        "n_joined_rows": 80,
                        "aupr": 0.98,
                        "kendall": 0.69,
                        "truth_csv": "truth.csv",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = build_svg_expansion_evidence(
        result_jsons=[failed_result, retry_result],
        coverage_json=None,
    )

    assert payload["source_results"] == [
        failed_result.as_posix(),
        retry_result.as_posix(),
    ]
    assert payload["summary"]["n_results"] == 1
    assert payload["summary"]["n_completed"] == 1
    assert payload["summary"]["n_failed"] == 0
    assert payload["runs"][0]["source_result_json"] == retry_result.as_posix()
    assert payload["runs"][0]["error"] is None


def test_write_svg_expansion_evidence_outputs_json_csv_and_md(tmp_path):
    payload = {
        "schema_version": "svg_expansion_evidence.v1",
        "evidence_level": "bounded_adapter_execution",
        "evidence_scope": "test",
        "benchmark_scope": "test_scope",
        "not_full_paper_leaderboard": True,
        "full_paper_dataset_count": 50,
        "canonical_target_table": "data/datasets/targets/svg/svg_target_to_beat.csv",
        "summary": {
            "n_results": 1,
            "n_completed": 1,
            "n_failed": 0,
            "completed_dataset_count": 1,
            "completed_platform_count": 1,
            "mean_aupr": 0.9,
            "mean_kendall": 0.5,
            "mean_ranked_genes": 100,
        },
        "by_batch": {
            "batch": {
                "n_results": 1,
                "n_completed": 1,
                "dataset_count": 1,
                "platforms": ["p"],
                "mean_aupr": 0.9,
                "mean_kendall": 0.5,
            }
        },
        "runs": [
            {
                "batch_scope": "batch",
                "method": "sparkx",
                "dataset": "d1",
                "platform": "p",
                "status": "completed",
                "n_joined_rows": 100,
                "aupr": 0.9,
                "kendall": 0.5,
            }
        ],
    }

    json_path, csv_path, doc_path = write_svg_expansion_evidence(
        payload,
        out_dir=tmp_path / "out",
        doc_out=tmp_path / "doc.md",
    )

    assert json_path.exists()
    assert csv_path.exists()
    assert doc_path is not None and doc_path.exists()
    assert "not a full 50-dataset leaderboard claim" in doc_path.read_text(encoding="utf-8")
