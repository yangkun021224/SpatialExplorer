import json

import pandas as pd

from spatial_explorer.core5.pathway_adapters import (
    run_aucell_pathway_trial,
    run_clusterprofiler_gsea_pathway_trial,
    run_decoupler_activity_pathway_trial,
    run_decoupler_ora_pathway_trial,
    run_fgsea_pathway_trial,
    run_gsva_pathway_trial,
    run_gseapy_dual_pathway_trial,
)


def test_run_gseapy_dual_pathway_trial_writes_contract(tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": ["A", "B", "C", "D", "E", "F", "G", "H"],
            "I": [8, 7, 6, 5, 4, 3, 2, 1],
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tA\tB\tC\tD\nSET_TWO\tdesc\tE\tE\tF\tG\tH\n",
        encoding="utf-8",
    )

    result = run_gseapy_dual_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
        top_n=4,
        permutations=5,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "pathway_dual_result.v1"
    assert payload["evidence_level"] == "bounded_bridge_smoke"
    assert payload["benchmark_scope"] == "biological_pathway_recovery_validation_not_direct_leaderboard"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["canonical_target_table"] == "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv"
    assert payload["n_ranked_genes"] == 8
    assert payload["n_prerank_pathways"] >= 1
    assert payload["n_ora_pathways"] >= 1


def test_run_fgsea_pathway_trial_writes_contract(monkeypatch, tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": ["A", "B", "C", "D", "E", "F", "G", "H"],
            "score": [8, 7, 6, 5, 4, 3, 2, 1],
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tA\tB\tC\tD\nSET_TWO\tdesc\tE\tE\tF\tG\tH\n",
        encoding="utf-8",
    )

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            {
                "pathway": ["SET_ONE", "SET_TWO"],
                "pval": [0.01, 0.5],
                "padj": [0.02, 0.5],
                "NES": [1.8, -0.2],
                "size": [4, 4],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "pathway_fgsea_result.v1",
                "evidence_level": "bounded_bridge_smoke",
                "benchmark_scope": "biological_pathway_recovery_validation_not_direct_leaderboard",
                "not_full_paper_leaderboard": True,
                "canonical_target_table": "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
                "tool": "fgsea_prerank",
                "input_svg_csv": inputs["svg_csv"],
                "gene_sets": inputs["gmt_path"],
                "n_ranked_genes": 8,
                "prerank_csv": output_csv,
                "n_prerank_pathways": 2,
                "top_prerank_pathways": [{"pathway": "SET_ONE", "NES": 1.8}],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result = run_fgsea_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
        permutations=5,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "pathway_fgsea_result.v1"
    assert payload["tool"] == "fgsea_prerank"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_ranked_genes"] == 8
    assert payload["n_prerank_pathways"] == 2


def test_run_fgsea_pathway_trial_uppercases_obvious_gene_case_mismatch(monkeypatch, tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": ["Aqp4", "Mbp", "Sox2", "Ttr"],
            "score": [4, 3, 2, 1],
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tAQP4\tMBP\tSOX2\n",
        encoding="utf-8",
    )

    def fake_run_rscript(script, *, inputs, **kwargs):
        ranking = pd.read_csv(inputs["ranking_csv"])
        assert ranking["gene"].tolist()[:3] == ["AQP4", "MBP", "SOX2"]
        assert inputs["gene_symbol_transform"] == "uppercase"
        assert any("uppercased" in warning for warning in inputs["warnings"])
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            {
                "pathway": ["SET_ONE"],
                "pval": [0.01],
                "padj": [0.02],
                "NES": [1.8],
                "size": [3],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "pathway_fgsea_result.v1",
                "tool": "fgsea_prerank",
                "n_ranked_genes": 4,
                "prerank_csv": output_csv,
                "n_prerank_pathways": 1,
                "top_prerank_pathways": [{"pathway": "SET_ONE", "NES": 1.8}],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result = run_fgsea_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
        permutations=5,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["gene_symbol_transform"] == "uppercase"
    assert any("uppercased" in warning for warning in payload["warnings"])


def test_run_fgsea_pathway_trial_warns_when_ranking_collapses_to_few_genes(monkeypatch, tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": [f"G{i % 5}" for i in range(100)],
            "score": list(range(100, 0, -1)),
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tG0\tG1\tG2\nSET_TWO\tdesc\tG3\tG4\tG0\n",
        encoding="utf-8",
    )

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            {
                "pathway": [],
                "pval": [],
                "padj": [],
                "NES": [],
                "size": [],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "pathway_fgsea_result.v1",
                "tool": "fgsea_prerank",
                "n_ranked_genes": 5,
                "prerank_csv": output_csv,
                "n_prerank_pathways": 0,
                "top_prerank_pathways": [],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result = run_fgsea_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
        permutations=5,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["n_ranked_genes"] == 5
    assert any("input-quality-limited" in warning for warning in payload["warnings"])
    assert any("simulation feature ranking" in warning for warning in payload["warnings"])


def test_run_clusterprofiler_gsea_pathway_trial_writes_contract(monkeypatch, tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": ["A", "B", "C", "D", "E", "F", "G", "H"],
            "score": [8, 7, 6, 5, 4, 3, 2, 1],
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tA\tB\tC\tD\nSET_TWO\tdesc\tE\tF\tG\tH\n",
        encoding="utf-8",
    )

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            {
                "pathway": ["SET_ONE", "SET_TWO"],
                "ID": ["SET_ONE", "SET_TWO"],
                "Description": ["SET_ONE", "SET_TWO"],
                "pvalue": [0.01, 0.5],
                "p.adjust": [0.02, 0.5],
                "NES": [1.8, -0.2],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "pathway_clusterprofiler_gsea_result.v1",
                "evidence_level": "bounded_bridge_smoke",
                "benchmark_scope": "biological_pathway_recovery_validation_not_direct_leaderboard",
                "not_full_paper_leaderboard": True,
                "canonical_target_table": "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
                "tool": "clusterprofiler_gsea",
                "input_svg_csv": inputs["svg_csv"],
                "gene_sets": inputs["gmt_path"],
                "n_ranked_genes": 8,
                "prerank_csv": output_csv,
                "n_prerank_pathways": 2,
                "top_prerank_pathways": [{"pathway": "SET_ONE", "NES": 1.8}],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result = run_clusterprofiler_gsea_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
        permutations=5,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "pathway_clusterprofiler_gsea_result.v1"
    assert payload["tool"] == "clusterprofiler_gsea"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_ranked_genes"] == 8
    assert payload["n_prerank_pathways"] == 2


def test_run_decoupler_ora_pathway_trial_writes_contract(tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": ["A", "B", "C", "D", "E", "F", "G", "H"],
            "score": [8, 7, 6, 5, 4, 3, 2, 1],
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tA\tB\tC\tD\nSET_TWO\tdesc\tE\tE\tF\tG\tH\n",
        encoding="utf-8",
    )

    result = run_decoupler_ora_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
        top_n=4,
        min_size=3,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "pathway_decoupler_ora_result.v1"
    assert payload["tool"] == "decoupler_ora"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_ranked_genes"] == 8
    assert payload["top_n_for_ora"] == 4
    assert payload["n_ora_pathways"] >= 1
    assert payload["ora_csv"].endswith("pathway_decoupler_ora_result.v1.csv")
    assert any("duplicate source-target" in warning for warning in payload["warnings"])


def test_run_decoupler_activity_pathway_trial_writes_contract(tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": ["A", "B", "C", "D", "E", "F", "G", "H"],
            "score": [8, 7, 6, 5, 4, 3, 2, 1],
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tA\tB\tC\tD\nSET_TWO\tdesc\tE\tE\tF\tG\tH\n",
        encoding="utf-8",
    )

    result = run_decoupler_activity_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
        method="ulm",
        min_size=3,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "pathway_decoupler_activity_result.v1"
    assert payload["tool"] == "decoupler_activity_ulm"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_ranked_genes"] == 8
    assert payload["n_activity_pathways"] >= 1
    assert payload["activity_csv"].endswith("pathway_decoupler_activity_result.v1.csv")
    assert any("duplicate source-target" in warning for warning in payload["warnings"])


def test_run_aucell_pathway_trial_writes_contract(monkeypatch, tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": ["A", "B", "C", "D", "E", "F", "G", "H"],
            "score": [8, 7, 6, 5, 4, 3, 2, 1],
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tA\tB\tC\tD\nSET_TWO\tdesc\tE\tF\tG\tH\n",
        encoding="utf-8",
    )

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        assert inputs["auc_max_rank"] == 4
        pd.DataFrame(
            {
                "pathway": ["SET_ONE", "SET_TWO"],
                "auc": [1.0, 0.0],
                "gene_set_size": [4, 4],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "pathway_aucell_result.v1",
                "evidence_level": "bounded_bridge_smoke",
                "benchmark_scope": "biological_pathway_activity_interpretation_not_direct_leaderboard",
                "not_full_paper_leaderboard": True,
                "canonical_target_table": "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
                "tool": "aucell",
                "input_svg_csv": inputs["svg_csv"],
                "gene_sets": inputs["gmt_path"],
                "n_ranked_genes": 8,
                "activity_csv": output_csv,
                "auc_csv": output_csv,
                "n_activity_pathways": 2,
                "top_activity_pathways": [{"pathway": "SET_ONE", "auc": 1.0}],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result = run_aucell_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
        auc_max_rank=4,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "pathway_aucell_result.v1"
    assert payload["tool"] == "aucell"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_ranked_genes"] == 8
    assert payload["n_activity_pathways"] == 2
    assert payload["activity_csv"].endswith("pathway_aucell_result.v1.csv")
    assert any("AUCell" in warning for warning in payload["warnings"])


def test_run_gsva_pathway_trial_writes_contract(monkeypatch, tmp_path):
    svg_csv = tmp_path / "svg.csv"
    gmt = tmp_path / "sets.gmt"
    pd.DataFrame(
        {
            "gene": ["A", "B", "C", "D", "E", "F", "G", "H"],
            "score": [8, 7, 6, 5, 4, 3, 2, 1],
        }
    ).to_csv(svg_csv, index=False)
    gmt.write_text(
        "SET_ONE\tdesc\tA\tB\tC\tD\nSET_TWO\tdesc\tE\tF\tG\tH\n",
        encoding="utf-8",
    )

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        assert inputs["method"] == "ssgsea"
        pd.DataFrame(
            {
                "pathway": ["SET_ONE", "SET_TWO"],
                "gsva_score": [0.7, -0.2],
                "gene_set_size": [4, 4],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "pathway_gsva_result.v1",
                "evidence_level": "bounded_bridge_smoke",
                "benchmark_scope": "biological_pathway_activity_interpretation_not_direct_leaderboard",
                "not_full_paper_leaderboard": True,
                "canonical_target_table": "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
                "tool": "gsva_ssgsea",
                "method": inputs["method"],
                "input_svg_csv": inputs["svg_csv"],
                "gene_sets": inputs["gmt_path"],
                "n_ranked_genes": 8,
                "activity_csv": output_csv,
                "gsva_csv": output_csv,
                "n_activity_pathways": 2,
                "top_activity_pathways": [{"pathway": "SET_ONE", "gsva_score": 0.7}],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result = run_gsva_pathway_trial(
        svg_csv=svg_csv,
        out_dir=tmp_path / "out",
        gmt_path=gmt,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "pathway_gsva_result.v1"
    assert payload["tool"] == "gsva_ssgsea"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_ranked_genes"] == 8
    assert payload["n_activity_pathways"] == 2
    assert payload["activity_csv"].endswith("pathway_gsva_result.v1.csv")
    assert any("GSVA" in warning for warning in payload["warnings"])
