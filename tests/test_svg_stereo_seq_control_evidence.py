import json

from scripts.build_svg_stereo_seq_control_evidence import (
    build_svg_stereo_seq_control_evidence,
    write_svg_stereo_seq_control_evidence,
)


def test_build_svg_stereo_seq_control_evidence_summarizes_best_methods(tmp_path):
    result = tmp_path / "batch" / "svg_trial_result.v1.json"
    result.parent.mkdir()
    result.write_text(
        json.dumps(
            {
                "method_results": [
                    {
                        "method": "sparkx",
                        "dataset": "d1",
                        "status": "completed",
                        "n_genes_ranked": 100,
                        "join_key": "feature_name:Row.names",
                        "n_joined_rows": 100,
                        "aupr": 0.99,
                        "kendall": 0.2,
                    },
                    {
                        "method": "moran_i",
                        "dataset": "d1",
                        "status": "completed",
                        "n_genes_ranked": 100,
                        "join_key": "feature_name",
                        "n_joined_rows": 100,
                        "aupr": 0.95,
                        "kendall": 0.8,
                    },
                ]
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
                        "platform": "stereo_seq",
                        "target_leaders": {
                            "Kendall": {"leader_method": "SPARK-X", "target_value": 0.7},
                            "auPRC": {"leader_method": "SpaGFT", "target_value": 0.99},
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    payload = build_svg_stereo_seq_control_evidence(
        result_jsons=[result],
        coverage_json=coverage,
    )

    assert payload["schema_version"] == "svg_stereo_seq_control_evidence.v1"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["summary"]["best_method_by_mean_aupr"] == "sparkx"
    assert payload["summary"]["best_method_by_mean_kendall"] == "moran_i"
    assert payload["runs"][0]["platform"] == "stereo_seq"
    assert payload["runs"][0]["auprc_paper_leader"] == "SpaGFT"


def test_write_svg_stereo_seq_control_evidence_outputs_files(tmp_path):
    payload = {
        "schema_version": "svg_stereo_seq_control_evidence.v1",
        "evidence_level": "bounded_adapter_control_execution",
        "evidence_scope": "test",
        "benchmark_scope": "test_scope",
        "not_full_paper_leaderboard": True,
        "summary": {
            "n_results": 1,
            "n_completed": 1,
            "dataset_count": 1,
            "best_method_by_mean_aupr": "sparkx",
            "best_method_by_mean_kendall": "moran_i",
        },
        "by_method": {
            "sparkx": {
                "n_results": 1,
                "n_completed": 1,
                "mean_aupr": 0.9,
                "mean_kendall": 0.5,
                "mean_joined_rows": 100,
            }
        },
        "runs": [
            {
                "batch_scope": "batch",
                "method": "sparkx",
                "dataset": "d1",
                "status": "completed",
                "n_joined_rows": 100,
                "join_key": "feature_name",
                "aupr": 0.9,
                "kendall": 0.5,
            }
        ],
    }

    json_path, csv_path, doc_path = write_svg_stereo_seq_control_evidence(
        payload,
        out_dir=tmp_path / "out",
        doc_out=tmp_path / "doc.md",
    )

    assert json_path.exists()
    assert csv_path.exists()
    assert doc_path is not None and doc_path.exists()
    assert "not a full 50-dataset SVG paper leaderboard claim" in doc_path.read_text(encoding="utf-8")
