from __future__ import annotations

import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
import pytest

from scripts import run_agent_function_deconvolution_contract
from scripts import run_deconvolution_contract_trial


def test_run_deconvolution_contract_trial_writes_bounded_summary(monkeypatch, tmp_path):
    def fake_run_tangram_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.2, 0.8], [0.5, 0.5]],
            index=["spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "tangram",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "clusters",
                    "label_column": "celltype_subset",
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_tangram_deconvolution_adapter",
        fake_run_tangram_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "tangram",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["evidence_level"] == "bounded_adapter_contract"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2
    assert payload["row_sum_min"] == 1.0


def test_run_deconvolution_contract_trial_supports_rctd(monkeypatch, tmp_path):
    def fake_run_rctd_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.4, 0.6], [0.1, 0.9]],
            index=["spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "rctd",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "doublet",
                    "label_column": "celltype_subset",
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_rctd_deconvolution_adapter",
        fake_run_rctd_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "rctd",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["tool"] == "rctd"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2


def test_run_deconvolution_contract_trial_supports_spotlight(monkeypatch, tmp_path):
    def fake_run_spotlight_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.7, 0.3], [0.2, 0.8]],
            index=["spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "spotlight",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "nnls_after_nmf",
                    "label_column": "celltype_subset",
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_spotlight_deconvolution_adapter",
        fake_run_spotlight_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "spotlight",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["tool"] == "spotlight"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2


def test_run_deconvolution_contract_trial_supports_card(monkeypatch, tmp_path):
    def fake_run_card_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.3, 0.7], [0.8, 0.2]],
            index=["spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "card",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "card_ref",
                    "label_column": "celltype_subset",
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_card_deconvolution_adapter",
        fake_run_card_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "card",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["tool"] == "card"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2


def test_run_deconvolution_contract_trial_supports_spatialdwls(monkeypatch, tmp_path):
    def fake_run_spatialdwls_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.9, 0.1], [0.35, 0.65]],
            index=["spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "spatialdwls",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "giotto_dwls_direct",
                    "label_column": "celltype_subset",
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_spatialdwls_deconvolution_adapter",
        fake_run_spatialdwls_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "spatialdwls",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["tool"] == "spatialdwls"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2


def test_run_deconvolution_contract_trial_supports_destvi(monkeypatch, tmp_path):
    def fake_run_destvi_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.15, 0.85], [0.65, 0.35]],
            index=["spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "destvi",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "scvi_destvi",
                    "label_column": "celltype_subset",
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_destvi_deconvolution_adapter",
        fake_run_destvi_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "destvi",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["tool"] == "destvi"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2


def test_run_deconvolution_contract_trial_supports_cell2location(monkeypatch, tmp_path):
    def fake_run_cell2location_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.45, 0.55], [0.25, 0.75]],
            index=["spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "cell2location",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "cell2location_regression_abundance",
                    "label_column": "celltype_subset",
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_cell2location_deconvolution_adapter",
        fake_run_cell2location_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "cell2location",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["tool"] == "cell2location"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2


def test_run_deconvolution_contract_trial_supports_stdeconvolve(monkeypatch, tmp_path):
    def fake_run_stdeconvolve_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.3, 0.7], [0.8, 0.2]],
            index=["spot1", "spot2"],
            columns=["topic_1", "topic_2"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "stdeconvolve",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "reference_free_lda_topics",
                    "label_column": None,
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_stdeconvolve_deconvolution_adapter",
        fake_run_stdeconvolve_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "stdeconvolve",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["tool"] == "stdeconvolve"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2


def test_run_deconvolution_contract_trial_supports_spatialdecon(monkeypatch, tmp_path):
    def fake_run_spatialdecon_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame(
            [[0.6, 0.4], [0.3, 0.7]],
            index=["spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path = out_dir / "deconvolution_result.v1.json"
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "spatialdecon",
                    "output_csv": csv_path.as_posix(),
                    "matrix_orientation": "spots_by_cell_types",
                    "mode": "spatialdecon_profile_matrix",
                    "label_column": "celltype_subset",
                }
            ),
            encoding="utf-8",
        )
        return result_path

    monkeypatch.setattr(
        run_deconvolution_contract_trial,
        "run_spatialdecon_deconvolution_adapter",
        fake_run_spatialdecon_deconvolution_adapter,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_deconvolution_contract_trial.py",
            "--tool",
            "spatialdecon",
            "--out-dir",
            str(tmp_path),
        ],
    )

    run_deconvolution_contract_trial.main()

    payload = json.loads((tmp_path / "deconvolution_contract_trial_summary.v1.json").read_text())
    assert payload["schema_version"] == "deconvolution_contract_trial_summary.v1"
    assert payload["tool"] == "spatialdecon"
    assert payload["metrics_claim"] == "blocked_without_verified_ground_truth_composition"
    assert payload["n_spots"] == 2
    assert payload["n_cell_types"] == 2


def test_agent_deconvolution_contract_supports_spatialdecon_choice():
    source = Path(run_agent_function_deconvolution_contract.__file__).read_text(encoding="utf-8")

    assert '"spatialdecon"' in source
    assert "choices=TOOL_CHOICES" in source


def test_agent_deconvolution_contract_supports_retained_prediction_route(tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    retained_csv = tmp_path / "SpiceMix.csv"
    ad.AnnData(
        X=np.ones((3, 2)),
        obs=pd.DataFrame(index=["spot0", "spot1", "spot2"]),
        var=pd.DataFrame(index=["G0", "G1"]),
    ).write_h5ad(spatial_path)
    pd.DataFrame(
        [[2.0, 1.0], [0.0, 0.0], [0.25, 0.75]],
        index=["spot0", "spot1", "spot2"],
        columns=["eNeuron", "astrocytes"],
    ).to_csv(retained_csv)

    contract_path = run_agent_function_deconvolution_contract.run_contract(
        tool="spicemix",
        spatial_h5ad=spatial_path,
        reference_h5ad=None,
        out_dir=tmp_path / "agent_spicemix",
        label_column="celltype_subset",
        max_obs=0,
        max_vars=0,
        max_spots=0,
        max_genes=0,
        max_reference_cells=0,
        seed=13,
        retained_prediction_csv=retained_csv,
        retained_dataset_label="seqFISH_10000",
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(tmp_path / "agent_spicemix" / payload["result_csv"], index_col=0)
    assert payload["status"] == "passed"
    assert payload["tool"] == "spicemix"
    assert payload["reference_h5ad"] is None
    assert payload["metrics"]["mode"] == "retained_prediction_contract"
    assert payload["metrics"]["n_spots"] == 3
    assert payload["metrics"]["n_cell_types"] == 3
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])
    warning_text = " ".join(payload["warnings"]) + " " + " ".join(payload["metrics"]["warnings"])
    assert "retained prediction CSV route" in warning_text
    assert "does not execute the original algorithm" in warning_text
    assert "JSD/RMSE scoring remains blocked" in warning_text


@pytest.mark.parametrize("tool", ["spicemix", "dstg", "sd2", "berglund"])
def test_agent_deconvolution_contract_cli_allows_original_gap_tools_without_retained_csv(
    monkeypatch,
    tmp_path,
    tool,
):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(4)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(3)]),
    ).write_h5ad(spatial_path)
    ad.AnnData(
        X=np.ones((5, 3)),
        obs=pd.DataFrame({"celltype_subset": ["A", "A", "B", "B", "B"]}),
        var=pd.DataFrame(index=[f"G{i}" for i in range(3)]),
    ).write_h5ad(reference_path)

    def fake_run_contract(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        contract_path = out_dir / "agent_function_result_contract.v1.json"
        contract_path.write_text(
            json.dumps(
                {
                    "schema_version": "agent_function_result_contract.v1",
                    "status": "passed",
                    "function": "deconvolution",
                    "tool": kwargs["tool"],
                    "reference_h5ad": kwargs["reference_h5ad"].as_posix(),
                    "retained_prediction_csv": kwargs.get("retained_prediction_csv"),
                }
            ),
            encoding="utf-8",
        )
        return contract_path

    monkeypatch.setattr(run_agent_function_deconvolution_contract, "run_contract", fake_run_contract)
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_agent_function_deconvolution_contract.py",
            "--tool",
            tool,
            "--spatial-h5ad",
            str(spatial_path),
            "--reference-h5ad",
            str(reference_path),
            "--out-dir",
            str(tmp_path / f"agent_{tool}"),
        ],
    )

    run_agent_function_deconvolution_contract.main()

    payload = json.loads(
        (tmp_path / f"agent_{tool}" / "agent_function_result_contract.v1.json").read_text(encoding="utf-8")
    )
    assert payload["status"] == "passed"
    assert payload["tool"] == tool
    assert payload["reference_h5ad"] == reference_path.as_posix()
    assert payload["retained_prediction_csv"] is None


def test_agent_deconvolution_contract_writes_failed_contract_when_agent_falls_back(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(4)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(3)]),
    ).write_h5ad(spatial_path)
    ad.AnnData(
        X=np.ones((5, 3)),
        obs=pd.DataFrame({"celltype_subset": ["A", "A", "B", "B", "B"]}),
        var=pd.DataFrame(index=[f"G{i}" for i in range(3)]),
    ).write_h5ad(reference_path)

    monkeypatch.setattr(
        run_agent_function_deconvolution_contract.AnalystAgent,
        "_direct_deconvolution_template",
        staticmethod(lambda tools: "print('DECONVOLUTION_ADAPTER_FALLBACK: no retained adapter output')"),
    )

    contract_path = run_agent_function_deconvolution_contract.run_contract(
        tool="stdeconvolve",
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "agent_fallback",
        label_column="celltype_subset",
        max_obs=4,
        max_vars=3,
        max_spots=4,
        max_genes=3,
        max_reference_cells=0,
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "failed"
    assert payload["tool"] == "stdeconvolve"
    assert "missing deconvolution adapter result JSON" in payload["error"]
    assert "DECONVOLUTION_ADAPTER_FALLBACK" in (
        tmp_path / "agent_fallback" / "agent_function_stdout.txt"
    ).read_text(encoding="utf-8")
