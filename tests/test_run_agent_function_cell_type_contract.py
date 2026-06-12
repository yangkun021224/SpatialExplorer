from __future__ import annotations

import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from scripts.run_agent_function_cell_type_contract import run_contract


def test_run_agent_function_cell_type_contract_supports_spatialanno_and_celltrek_choices():
    source = Path("scripts/run_agent_function_cell_type_contract.py").read_text(encoding="utf-8")

    assert '"spatialanno"' in source
    assert '"celltrek"' in source
    assert (
        'choices=["celldex", "celltypist", "celltrek", "rctd", "scanpy", "scanvi", "sctype", "seurat", "singler", "spatialanno", "stamapper", "tangram"]'
        in source
    )


def test_run_agent_function_cell_type_contract_declares_bounded_metric_claim():
    source = Path("scripts/run_agent_function_cell_type_contract.py").read_text(encoding="utf-8")

    assert 'METRICS_CLAIM = "bounded_cell_type_route_metric_evidence"' in source
    assert '"bounded_celltrek_coordinate_mapping_evidence"' in source
    assert "ordinary ST spot Accuracy/Macro F1 is not computed" in source
    assert '"benchmark_claim_ready": False' in source
    assert '"leaderboard_claim_ready": False' in source
    assert "not a paper-aligned leaderboard claim" in source


def test_run_agent_function_cell_type_contract_writes_canonical_prediction_csv(
    monkeypatch,
    tmp_path,
):
    spatial_h5ad = tmp_path / "spatial.h5ad"
    reference_h5ad = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.ones((3, 2)),
        obs=pd.DataFrame(index=["cell1", "cell2", "cell3"]),
        var=pd.DataFrame(index=["G1", "G2"]),
    ).write_h5ad(spatial_h5ad)
    ad.AnnData(
        X=np.ones((4, 2)),
        obs=pd.DataFrame({"celltype": ["A", "A", "B", "B"]}, index=[f"ref{i}" for i in range(4)]),
        var=pd.DataFrame(index=["G1", "G2"]),
    ).write_h5ad(reference_h5ad)

    def fake_run_cell_type_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        prediction_csv = out_dir / "rctd_predictions.csv"
        result_json = out_dir / "rctd_cell_type_result.v1.json"
        pd.DataFrame(
            {
                "cell_id": ["cell1", "cell2"],
                "predicted_celltype": ["A", "B"],
            }
        ).to_csv(prediction_csv, index=False)
        result_json.write_text(
            json.dumps(
                {
                    "schema_version": "cell_type_annotation_result.v1",
                    "tool": "rctd",
                    "mode": "rctd_reference_transfer",
                    "output_csv": prediction_csv.as_posix(),
                    "n_cells_predicted": 2,
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_json

    import spatial_explorer.core5.cell_type_adapters as cell_type_adapters

    monkeypatch.setattr(
        cell_type_adapters,
        "run_cell_type_adapter",
        fake_run_cell_type_adapter,
    )

    contract_path = run_contract(
        tool="rctd",
        spatial_h5ad=spatial_h5ad,
        reference_h5ad=reference_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        truth_column=None,
        truth_csv=None,
        max_obs=3,
        max_vars=2,
        max_genes=2,
        max_reference_cells=4,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "passed"
    assert payload["canonical_prediction_csv"] == "csv/cell_type_predictions.csv"
    assert (tmp_path / "out" / "csv" / "cell_type_predictions.csv").exists()
