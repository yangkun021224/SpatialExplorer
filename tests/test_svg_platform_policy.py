import json

from scripts.build_svg_platform_policy import (
    build_svg_platform_policy,
    recommend_svg_tool_order,
    write_svg_platform_policy,
)


def _write_trial(path, rows):
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"method_results": rows}), encoding="utf-8")


def test_recommend_svg_tool_order_is_platform_and_objective_aware():
    assert recommend_svg_tool_order(platform="stereo-seq", objective="Kendall rank stability")[0] == "moran_i"
    assert recommend_svg_tool_order(platform="stereo-seq", objective="auPRC broad recovery")[0] == "sparkx"
    assert recommend_svg_tool_order(platform="Visium", execution_budget="small")[0] == "moran_i"
    assert recommend_svg_tool_order(platform="Visium", objective="broad discovery")[0] == "sparkx"


def test_build_svg_platform_policy_combines_evidence_and_keeps_boundaries(tmp_path):
    sparkx_moran = tmp_path / "full50_sparkx_moran" / "svg_trial_result.v1.json"
    _write_trial(
        sparkx_moran,
        [
            {"method": "sparkx", "dataset": "d1", "status": "completed", "aupr": 0.99, "kendall": 0.70, "n_joined_rows": 100},
            {"method": "moran_i", "dataset": "d1", "status": "completed", "aupr": 0.95, "kendall": 0.66, "n_joined_rows": 100},
        ],
    )
    spanve = tmp_path / "spanve" / "svg_trial_result.v1.json"
    _write_trial(
        spanve,
        [
            {"method": "spanve", "dataset": "d1", "status": "completed", "aupr": 0.97, "kendall": 0.55, "n_joined_rows": 100},
        ],
    )
    nnsvg = tmp_path / "nnsvg" / "svg_trial_result.v1.json"
    _write_trial(
        nnsvg,
        [
            {"method": "nnsvg", "dataset": "d1", "status": "completed", "aupr": 0.96, "kendall": 0.56, "n_joined_rows": 100},
        ],
    )
    selected = tmp_path / "selected.json"
    selected.write_text(json.dumps({"methods": {"sparkx": {"mean_aupr": 0.99}}}), encoding="utf-8")
    stereo100 = tmp_path / "stereo100.json"
    stereo100.write_text(
        json.dumps(
            {
                "evidence_scope": "stereo_seq_low_kendall_controls_100genes",
                "by_method": {
                    "sparkx": {"n_completed": 1, "n_results": 1, "mean_aupr": 0.98, "mean_kendall": 0.48},
                    "moran_i": {"n_completed": 1, "n_results": 1, "mean_aupr": 0.96, "mean_kendall": 0.64},
                },
            }
        ),
        encoding="utf-8",
    )
    stereo300 = tmp_path / "stereo300.json"
    stereo300.write_text(
        json.dumps(
            {
                "scope": "all5_stereo_seq_four_tool_300genes_bounded",
                "max_genes": 300,
                "completed_count": 2,
                "run_count": 2,
                "tool_summary": [
                    {"method": "sparkx", "completed": 1, "attempted": 1, "mean_aupr": 0.99, "mean_kendall": 0.59},
                    {"method": "moran_i", "completed": 1, "attempted": 1, "mean_aupr": 0.98, "mean_kendall": 0.63},
                ],
            }
        ),
        encoding="utf-8",
    )
    spatialde = tmp_path / "spatialde.json"
    spatialde.write_text(
        json.dumps(
            {
                "tool": "spatialde",
                "evidence_level": "bounded_partial_adapter_metric",
                "completed_count": 2,
                "dataset_count_requested": 5,
                "aborted_or_failed_count": 3,
                "mean_aupr_completed": 0.98,
                "mean_kendall_completed": 0.42,
                "limitation_note": "partial only",
            }
        ),
        encoding="utf-8",
    )

    payload = build_svg_platform_policy(
        full50_sparkx_moran=sparkx_moran,
        full50_spanve=spanve,
        full49_nnsvg=nnsvg,
        selection_evidence=selected,
        stereo_100=stereo100,
        stereo_300=stereo300,
        spatialde_partial=spatialde,
    )

    assert payload["schema_version"] == "svg_platform_policy.v1"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["policy"]["default_broad_discovery"]["primary_tool"] == "sparkx"
    assert payload["policy"]["stereo_seq_rank_stability"]["primary_tool"] == "moran_i"
    assert "spatialde" in payload["policy"]["manual_review_or_low_budget_only"]["tools"]
    assert payload["evidence_summary"]["full_scope_100_gene"]["sparkx"]["mean_aupr"] == 0.99


def test_write_svg_platform_policy_outputs_json_and_markdown(tmp_path):
    payload = {
        "schema_version": "svg_platform_policy.v1",
        "evidence_summary": {
            "full_scope_100_gene": {
                "sparkx": {
                    "n_completed": 1,
                    "n_results": 1,
                    "mean_aupr": 0.99,
                    "mean_kendall": 0.7,
                    "source": "sparkx.json",
                }
            },
            "stereo_seq_100_gene_controls": {"by_method": {}},
            "stereo_seq_300_gene_controls": {"by_method": {}},
            "spatialde_partial": {},
        },
        "recommendation_matrix": [
            {
                "platform_scope": "any",
                "objective": "broad",
                "execution_budget": "standard",
                "primary_tool": "sparkx",
                "tool_order": ["sparkx", "moran_i"],
            }
        ],
        "guardrails": ["bounded evidence only"],
    }

    out_json, doc_out = write_svg_platform_policy(
        payload,
        out_json=tmp_path / "policy.json",
        doc_out=tmp_path / "policy.md",
    )

    assert out_json.exists()
    assert doc_out is not None and doc_out.exists()
    text = doc_out.read_text(encoding="utf-8")
    assert "SVG Platform-Aware Policy" in text
    assert "bounded evidence only" in text
