from _artifacts import requires_artifacts
import json
from pathlib import Path

from spatial_explorer.result_arbitration import arbitrate_result_json, arbitrate_sdd_results


def test_arbitrate_sdd_results_prefers_gt_accuracy_before_pas():
    result = {
        "metadata": {"dataset": "toy_dataset", "output_dir": "outputs/toy"},
        "accuracy": {
            "agent_produced_domains": True,
            "ground_truth_col": "label",
            "results": [
                {
                    "source": "adata_cache.h5ad",
                    "column": "smooth_domains",
                    "n_domains": 4,
                    "ari": 0.40,
                    "nmi": 0.55,
                    "pas": 0.01,
                },
                {
                    "source": "adata_cache.h5ad",
                    "column": "accurate_domains",
                    "n_domains": 4,
                    "ari": 0.70,
                    "nmi": 0.60,
                    "pas": 0.05,
                },
            ],
        },
        "report": {
            "column_persistence_audit": {
                "diffs": [
                    {
                        "added": ["smooth_domains", "accurate_domains"],
                        "removed": [],
                        "step_idx": 1,
                        "step_name": "Spatial Domain Detection",
                    }
                ],
                "warnings": [],
            }
        },
    }

    report = arbitrate_sdd_results(result, source_result_path="outputs/toy/result.json")

    assert report["schema_version"] == "result_arbitration_report.v1"
    assert report["dataset_id"] == "toy_dataset"
    assert report["task"] == "spatial_domain_detection"
    assert report["ground_truth_available"] is True
    assert report["selected_primary"]["column"] == "accurate_domains"
    assert report["selected_primary"]["rank"] == 1
    assert report["selected_primary"]["status"] == "primary"
    assert report["selected_primary"]["evidence_label"] == "bounded_benchmark"
    assert report["secondary_results"][0]["column"] == "smooth_domains"
    assert report["secondary_results"][0]["status"] == "secondary"
    assert report["secondary_results"][0]["evidence_label"] == "bounded_benchmark"
    assert report["rejected_results"] == []
    assert report["decision_basis"]["strategy"] == "ground_truth_metrics"
    assert "bounded_benchmark" in report["decision_basis"]["evidence_labels"]


def test_arbitrate_sdd_results_rejects_unpersisted_candidate():
    result = {
        "metadata": {"dataset": "toy_dataset"},
        "accuracy": {
            "agent_produced_domains": True,
            "ground_truth_col": "label",
            "results": [
                {
                    "source": "adata_cache.h5ad",
                    "column": "persisted_domains",
                    "n_domains": 3,
                    "ari": 0.30,
                    "nmi": 0.40,
                    "pas": 0.02,
                },
                {
                    "source": "adata_cache.h5ad",
                    "column": "ghost_domains",
                    "n_domains": 3,
                    "ari": 0.90,
                    "nmi": 0.90,
                    "pas": 0.01,
                },
            ],
        },
        "report": {
            "column_persistence_audit": {
                "diffs": [
                    {
                        "added": ["persisted_domains"],
                        "removed": [],
                        "step_idx": 1,
                        "step_name": "Spatial Domain Detection",
                    }
                ],
                "warnings": [],
            }
        },
    }

    report = arbitrate_sdd_results(result)

    assert report["selected_primary"]["column"] == "persisted_domains"
    assert [item["column"] for item in report["rejected_results"]] == ["ghost_domains"]
    assert report["rejected_results"][0]["rejection_reason"] == "candidate_column_not_persisted"
    assert report["rejected_results"][0]["evidence_label"] == "blocked"


def test_arbitrate_sdd_results_uses_non_gt_evidence_when_gt_missing():
    result = {
        "metadata": {"dataset": "unknown_dataset"},
        "accuracy": {
            "agent_produced_domains": True,
            "ground_truth_col": None,
            "results": [
                {
                    "source": "adata_cache.h5ad",
                    "column": "rough_domains",
                    "n_domains": 5,
                    "pas": 0.25,
                },
                {
                    "source": "adata_cache.h5ad",
                    "column": "smooth_domains",
                    "n_domains": 5,
                    "pas": 0.03,
                },
            ],
        },
        "report": {
            "column_persistence_audit": {
                "diffs": [
                    {
                        "added": ["rough_domains", "smooth_domains"],
                        "removed": [],
                        "step_idx": 1,
                        "step_name": "Spatial Domain Detection",
                    }
                ],
                "warnings": [],
            }
        },
    }

    report = arbitrate_sdd_results(result)

    assert report["ground_truth_available"] is False
    assert report["decision_basis"]["strategy"] == "non_gt_evidence"
    assert report["selected_primary"]["column"] == "smooth_domains"
    assert report["selected_primary"]["evidence_label"] == "bridge_smoke"


@requires_artifacts('outputs/contract_direct_sdd_smoke_benchmarkst_mhypo_0_04_20260602/result.json')
def test_arbitrate_real_four_contract_outputs():
    expected = {
        "contract_direct_sdd_smoke_benchmarkst_mhypo_0_04_20260602": "banksy_domains",
        "contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602": "banksy_domains",
        "contract_direct_sdd_smoke_istbench_starmap_20260602": "banksy_domains",
        "contract_direct_sdd_smoke_sdmbench_09_151673_20260602": "graphst_domains",
    }

    reports = []
    for output_name, expected_column in expected.items():
        path = Path("outputs") / output_name / "result.json"
        report = arbitrate_result_json(path)
        reports.append(report)
        assert report["selected_primary"]["column"] == expected_column
        assert report["ground_truth_available"] is True
        assert report["selected_primary"]["status"] == "primary"

    assert len(reports) == 4
    assert all(json.dumps(report, sort_keys=True) for report in reports)
