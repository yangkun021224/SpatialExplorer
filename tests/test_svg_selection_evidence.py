import json

from scripts.build_svg_selection_evidence import build_svg_selection_evidence


def test_build_svg_selection_evidence_promotes_sparkx(tmp_path):
    result = tmp_path / "sparkx.json"
    result.write_text(
        json.dumps(
            {
                "method_results": [
                    {"method": "sparkx", "dataset": "d1", "status": "completed", "aupr": 0.99, "kendall": 0.7},
                    {"method": "sparkx", "dataset": "d2", "status": "completed", "aupr": 1.0, "kendall": 0.8},
                ]
            }
        ),
        encoding="utf-8",
    )

    evidence_path, report_path = build_svg_selection_evidence(result_paths=[result], out_dir=tmp_path / "out")

    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert evidence["evidence_level"] == "bounded_adapter_execution"
    assert evidence["benchmark_scope"] == "selected_five_svg_contract_datasets"
    assert evidence["selected_dataset_count"] == 2
    assert evidence["not_full_paper_leaderboard"] is True
    assert evidence["canonical_target_table"] == "data/datasets/targets/svg/svg_target_to_beat.csv"
    assert evidence["methods"]["sparkx"]["n_completed"] == 2
    assert evidence["methods"]["sparkx"]["mean_aupr"] == 0.995
    candidates = {candidate["tool_id"]: candidate for candidate in report["candidates"]}
    assert candidates["sparkx"]["rank"] == 2
    assert report["evidence_level"] == "bounded_adapter_execution"
    assert report["benchmark_scope"] == "selected_five_svg_contract_datasets"
    assert report["not_full_paper_leaderboard"] is True
    assert report["profile"]["not_full_paper_leaderboard"] is True
    assert report["evidence_summary"]["sparkx"]["n_completed"] == 2
