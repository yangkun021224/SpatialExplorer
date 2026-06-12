import json
import subprocess
from pathlib import Path

import pytest

from spatial_explorer.core5 import (
    Core5ResultContractError,
    build_core5_result_contract,
    expected_core5_functions,
    parse_core5_function_result,
)


def _write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _write_core5_fixture(root: Path) -> Path:
    _write_json(
        root / "qc/qc_result.v1.json",
        {
            "schema_version": "qc_result.v1",
            "tool": "scanpy_basic_qc_manual_metrics",
            "before": {"n_obs": 10, "n_vars": 5},
            "after": {"n_obs": 8, "n_vars": 5},
            "summary": {"spots_removed": 2},
            "warnings": [],
        },
    )
    _write_json(
        root / "svg/svg_result.v1.json",
        {
            "schema_version": "svg_result.v1",
            "tool": "squidpy_morans_i",
            "n_genes_ranked": 5,
            "top_genes": [{"gene": "GeneA", "score": 0.7}],
            "output_csv": "svg/svg_result.v1.csv",
            "warnings": [],
        },
    )
    _write_json(
        root / "pathway/pathway_result.v1.json",
        {
            "schema_version": "pathway_result.v1",
            "tool": "gseapy_prerank",
            "n_ranked_genes": 5,
            "n_pathways": 2,
            "top_pathways": [{"term": "pathway_a", "nes": 1.2}],
            "output_csv": "pathway/pathway_result.v1.csv",
            "warnings": [],
        },
    )
    _write_json(
        root / "deconvolution/deconvolution_result.v1.json",
        {
            "schema_version": "deconvolution_result.v1",
            "tool": "tangram",
            "mode": "bounded",
            "n_reference_items": 3,
            "n_spots": 4,
            "n_genes": 5,
            "output_csv": "deconvolution/deconvolution_result.v1.csv",
            "warnings": [],
        },
    )
    _write_json(
        root / "cell_communication/cci_result.v1.json",
        {
            "schema_version": "cell_communication_result.v1",
            "tool": "commot_import_plus_lr_coexpression_smoke",
            "n_genes": 5,
            "n_candidate_interactions": 2,
            "top_interactions": [{"ligand": "Lig", "receptor": "Rec", "score": 0.9}],
            "output_csv": "cell_communication/cci_result.v1.csv",
            "warnings": [],
        },
    )
    return root


def test_parse_core5_function_result_accepts_valid_svg_payload(tmp_path):
    path = _write_json(
        tmp_path / "svg_result.v1.json",
        {
            "schema_version": "svg_result.v1",
            "tool": "squidpy_morans_i",
            "n_genes_ranked": 500,
            "top_genes": [{"gene": "SCGB2A2", "I": 0.42}],
            "output_csv": "outputs/svg/svg_result.v1.csv",
            "warnings": [],
        },
    )

    result = parse_core5_function_result("svg_detection", path)

    assert result.function == "svg_detection"
    assert result.status == "passed"
    assert result.tool == "squidpy_morans_i"
    assert result.result_csv == "outputs/svg/svg_result.v1.csv"
    assert result.metrics["n_genes_ranked"] == 500


def test_parse_core5_function_result_rejects_unknown_schema(tmp_path):
    path = _write_json(
        tmp_path / "svg_result.v1.json",
        {
            "schema_version": "svg_result.future",
            "tool": "squidpy_morans_i",
            "n_genes_ranked": 500,
            "output_csv": "outputs/svg/svg_result.v1.csv",
            "warnings": [],
        },
    )

    with pytest.raises(Core5ResultContractError, match="schema_version"):
        parse_core5_function_result("svg_detection", path)


def test_parse_core5_function_result_requires_csv_for_tabular_results(tmp_path):
    path = _write_json(
        tmp_path / "pathway_result.v1.json",
        {
            "schema_version": "pathway_result.v1",
            "tool": "gseapy_prerank",
            "n_ranked_genes": 500,
            "n_pathways": 32,
            "top_pathways": [],
            "warnings": [],
        },
    )

    with pytest.raises(Core5ResultContractError, match="output_csv"):
        parse_core5_function_result("pathway_enrichment", path)


def test_build_core5_result_contract_loads_complete_core5_output_set(tmp_path):
    source_dir = _write_core5_fixture(tmp_path / "core5_smoke")

    contract = build_core5_result_contract(source_dir)

    assert contract.schema_version == "core5_result_contract.v1"
    assert contract.status == "passed"
    assert [result.function for result in contract.results] == expected_core5_functions()
    assert {result.tool for result in contract.results} == {
        "scanpy_basic_qc_manual_metrics",
        "squidpy_morans_i",
        "gseapy_prerank",
        "tangram",
        "commot_import_plus_lr_coexpression_smoke",
    }
    assert all(result.metrics for result in contract.results)


def test_build_core5_result_contract_script_writes_contract_without_top_level_import_side_effects(tmp_path):
    source_dir = _write_core5_fixture(tmp_path / "core5_smoke")
    out = tmp_path / "contract.json"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_core5_result_contract.py",
            source_dir.as_posix(),
            "--out",
            out.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=passed results=5" in completed.stdout
    assert payload["schema_version"] == "core5_result_contract.v1"
    assert payload["status"] == "passed"
    assert len(payload["results"]) == 5
