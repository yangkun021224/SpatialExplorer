from __future__ import annotations

import json

import anndata as ad
import numpy as np
import pandas as pd

from scripts.run_agent_function_qc_contract import _slice_vars_with_prefixes, run_contract


def test_run_agent_function_qc_contract_writes_soupx_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run_soupx_qc_trial(**kwargs):
        captured["contamination_fraction"] = kwargs["contamination_fraction"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "qc_soupx_adjusted_counts.v1.csv"
        h5ad_out = out_dir / "soupx_adjusted.h5ad"
        result_path = out_dir / "qc_soupx_adjusted_counts.v1.json"
        pd.DataFrame(
            {
                "cell_id": ["cell0", "cell1"],
                "total_counts_before": [4.0, 4.0],
                "total_counts_after": [3.8, 3.8],
            }
        ).to_csv(csv_path, index=False)
        h5ad_out.write_text("placeholder", encoding="utf-8")
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "qc_soupx_result.v1",
                    "tool": "soupx",
                    "dataset": str(kwargs["h5ad_path"]),
                    "n_obs": 2,
                    "n_vars": 4,
                    "output_csv": str(csv_path),
                    "output_h5ad": str(h5ad_out),
                    "metrics": {
                        "contamination_fraction": 0.05,
                        "total_count_reduction_fraction": 0.05,
                    },
                    "warnings": ["bounded SoupX test warning"],
                }
            ),
            encoding="utf-8",
        )

        class Result:
            def to_dict(self):
                return json.loads(result_path.read_text(encoding="utf-8"))

        return Result()

    import spatial_explorer.core5.qc_adapters as qc_adapters

    monkeypatch.setattr(qc_adapters, "run_soupx_qc_trial", fake_run_soupx_qc_trial)

    contract_path = run_contract(
        tool="soupx",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=4,
        max_vars=4,
        contamination_fraction=0.05,
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "quality_control"
    assert payload["tool"] == "soupx"
    assert payload["metrics"]["contamination_fraction"] == 0.05
    assert payload["metrics"]["total_count_reduction_fraction"] == 0.05
    assert payload["benchmark_claim_ready"] is False
    assert "bounded SoupX test warning" in payload["warnings"]
    assert captured["contamination_fraction"] == 0.05


def test_run_agent_function_qc_contract_writes_cellbender_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    raw_h5_path = tmp_path / "raw_feature_bc_matrix.h5"
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
    )
    adata.write_h5ad(h5ad_path)
    raw_h5_path.write_bytes(b"h5")
    captured = {}

    def fake_run_cellbender_qc_trial(**kwargs):
        captured["raw_h5_path"] = kwargs["raw_h5_path"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        output_h5 = out_dir / "cellbender_output.h5"
        filtered_h5 = out_dir / "cellbender_output_filtered.h5"
        metrics_csv = out_dir / "cellbender_output_metrics.csv"
        result_path = out_dir / "qc_cellbender_result.v1.json"
        output_h5.write_bytes(b"h5")
        filtered_h5.write_bytes(b"h5")
        metrics_csv.write_text("target_fpr,0.01\nfound_cells,961\n", encoding="utf-8")
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "qc_cellbender_result.v1",
                    "tool": "cellbender",
                    "dataset": str(kwargs["raw_h5_path"]),
                    "output_h5": str(output_h5),
                    "filtered_h5": str(filtered_h5),
                    "metrics_csv": str(metrics_csv),
                    "metrics": {"target_fpr": 0.01, "found_cells": 961},
                    "warnings": ["bounded CellBender test warning"],
                }
            ),
            encoding="utf-8",
        )

        class Result:
            def to_dict(self):
                return json.loads(result_path.read_text(encoding="utf-8"))

        return Result()

    import spatial_explorer.core5.qc_adapters as qc_adapters

    monkeypatch.setattr(qc_adapters, "run_cellbender_qc_trial", fake_run_cellbender_qc_trial)

    contract_path = run_contract(
        tool="cellbender",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=4,
        max_vars=4,
        contamination_fraction=0.05,
        seed=13,
        cellbender_raw_h5=raw_h5_path,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "quality_control"
    assert payload["tool"] == "cellbender"
    assert payload["metrics"]["found_cells"] == 961
    assert payload["result_h5"].endswith("cellbender_output.h5")
    assert payload["result_filtered_h5"].endswith("cellbender_output_filtered.h5")
    assert "bounded CellBender test warning" in payload["warnings"]
    assert captured["raw_h5_path"] == raw_h5_path


def test_run_agent_function_qc_contract_writes_dropletutils_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run_dropletutils_qc_trial(**kwargs):
        captured["fdr_threshold"] = kwargs["fdr_threshold"]
        captured["lower_umi"] = kwargs["lower_umi"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "qc_dropletutils_emptydrops.v1.csv"
        result_path = out_dir / "qc_dropletutils_emptydrops.v1.json"
        pd.DataFrame(
            {
                "cell_id": ["cell0", "cell1"],
                "total_counts": [4.0, 1.0],
                "emptydrops_fdr": [0.001, 0.2],
                "emptydrops_is_cell": [True, False],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "qc_dropletutils_result.v1",
                    "tool": "dropletutils",
                    "dataset": str(kwargs["h5ad_path"]),
                    "n_obs": 2,
                    "n_vars": 4,
                    "output_csv": str(csv_path),
                    "metrics": {"n_scored_barcodes": 2, "n_called_cells": 1},
                    "warnings": ["bounded DropletUtils test warning"],
                }
            ),
            encoding="utf-8",
        )

        class Result:
            def to_dict(self):
                return json.loads(result_path.read_text(encoding="utf-8"))

        return Result()

    import spatial_explorer.core5.qc_adapters as qc_adapters

    monkeypatch.setattr(qc_adapters, "run_dropletutils_qc_trial", fake_run_dropletutils_qc_trial)

    contract_path = run_contract(
        tool="dropletutils",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=4,
        max_vars=4,
        contamination_fraction=0.05,
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "passed"
    assert payload["function"] == "quality_control"
    assert payload["tool"] == "dropletutils"
    assert payload["metrics"]["n_called_cells"] == 1
    assert "bounded DropletUtils test warning" in payload["warnings"]
    assert captured["fdr_threshold"] == 0.01
    assert captured["lower_umi"] == 10


def test_run_agent_function_qc_contract_writes_scdblfinder_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_scdblfinder_qc_trial(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "qc_scdblfinder_doublets.v1.csv"
        result_path = out_dir / "qc_scdblfinder_doublets.v1.json"
        pd.DataFrame(
            {
                "cell_id": ["cell0", "cell1"],
                "doublet_score": [0.1, 0.8],
                "predicted_doublet": [False, True],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "qc_scdblfinder_result.v1",
                    "tool": "scdblfinder",
                    "dataset": str(kwargs["h5ad_path"]),
                    "n_obs": 2,
                    "n_vars": 4,
                    "output_csv": str(csv_path),
                    "metrics": {"n_scored_cells": 2, "n_predicted_doublets": 1},
                    "warnings": ["bounded scDblFinder test warning"],
                }
            ),
            encoding="utf-8",
        )

        class Result:
            def to_dict(self):
                return json.loads(result_path.read_text(encoding="utf-8"))

        return Result()

    import spatial_explorer.core5.qc_adapters as qc_adapters

    monkeypatch.setattr(qc_adapters, "run_scdblfinder_qc_trial", fake_run_scdblfinder_qc_trial)

    contract_path = run_contract(
        tool="scdblfinder",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=4,
        max_vars=4,
        contamination_fraction=0.05,
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "passed"
    assert payload["function"] == "quality_control"
    assert payload["tool"] == "scdblfinder"
    assert payload["metrics"]["n_predicted_doublets"] == 1
    assert "bounded scDblFinder test warning" in payload["warnings"]


def test_run_agent_function_qc_contract_writes_singlecelltk_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_singlecelltk_qc_trial(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "qc_singlecelltk_per_cell_qc.v1.csv"
        result_path = out_dir / "qc_singlecelltk_per_cell_qc.v1.json"
        pd.DataFrame(
            {
                "cell_id": ["cell0", "cell1"],
                "singlecelltk_sum": [4.0, 4.0],
                "singlecelltk_detected": [4, 4],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "qc_singlecelltk_result.v1",
                    "tool": "singlecelltk",
                    "dataset": str(kwargs["h5ad_path"]),
                    "n_obs": 2,
                    "n_vars": 4,
                    "output_csv": str(csv_path),
                    "metrics": {"n_scored_cells": 2, "median_total_counts": 4.0},
                    "warnings": ["bounded singleCellTK test warning"],
                }
            ),
            encoding="utf-8",
        )

        class Result:
            def to_dict(self):
                return json.loads(result_path.read_text(encoding="utf-8"))

        return Result()

    import spatial_explorer.core5.qc_adapters as qc_adapters

    monkeypatch.setattr(qc_adapters, "run_singlecelltk_qc_trial", fake_run_singlecelltk_qc_trial)

    contract_path = run_contract(
        tool="singlecelltk",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=4,
        max_vars=4,
        contamination_fraction=0.05,
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "passed"
    assert payload["function"] == "quality_control"
    assert payload["tool"] == "singlecelltk"
    assert payload["metrics"]["median_total_counts"] == 4.0
    assert "bounded singleCellTK test warning" in payload["warnings"]


def test_singlecelltk_contract_var_slice_preserves_mito_genes():
    adata = ad.AnnData(
        X=np.ones((3, 6)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(3)]),
        var=pd.DataFrame(index=["G0", "G1", "G2", "G3", "G4", "MT-ND1"]),
    )

    subset = _slice_vars_with_prefixes(adata, max_vars=3, prefixes=("MT-",))

    assert list(subset.var_names) == ["G0", "G1", "G2", "MT-ND1"]
