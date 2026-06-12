import json
import sys
import types
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.core5 import cell_type_adapters


def test_cell_type_adapter_registry_includes_celltypist():
    assert "celltypist" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_singler():
    assert "singler" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_stamapper():
    assert "stamapper" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_scanvi():
    assert "scanvi" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_scanpy():
    assert "scanpy" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_seurat():
    assert "seurat" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_sctype():
    assert "sctype" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_spatialanno():
    assert "spatialanno" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_celldex():
    assert "celldex" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_rctd():
    assert "rctd" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_tangram():
    assert "tangram" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_cell_type_adapter_registry_includes_celltrek():
    assert "celltrek" in cell_type_adapters.CELL_TYPE_ADAPTERS


def test_run_cell_type_adapter_rejects_unknown_tool(tmp_path):
    try:
        cell_type_adapters.run_cell_type_adapter(
            tool_id="missing",
            reference_h5ad=tmp_path / "ref.h5ad",
            spatial_h5ad=tmp_path / "spatial.h5ad",
            out_dir=tmp_path / "out",
        )
    except ValueError as exc:
        assert "unknown cell type adapter" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_celltypist_normalization_handles_low_range_raw_counts():
    adata = ad.AnnData(
        X=np.array([[0, 1, 2], [3, 0, 1]], dtype=float),
        obs=pd.DataFrame(index=["c1", "c2"]),
        var=pd.DataFrame(index=["g1", "g2", "g3"]),
    )

    normalized = cell_type_adapters._normalize_for_celltypist(adata)

    assert "log1p" in normalized.uns
    assert float(normalized.X.max()) > 2.0


def test_run_celltypist_adapter_disables_minibatch_at_batch_size_boundary(monkeypatch, tmp_path):
    genes = [f"G{i}" for i in range(8)]
    reference_h5ad = tmp_path / "reference.h5ad"
    spatial_h5ad = tmp_path / "spatial.h5ad"
    reference = ad.AnnData(
        X=np.random.default_rng(13).poisson(2, size=(1000, 8)),
        obs=pd.DataFrame({"celltype": ["A"] * 500 + ["B"] * 500}, index=[f"ref{i}" for i in range(1000)]),
        var=pd.DataFrame(index=genes),
    )
    spatial = ad.AnnData(
        X=np.random.default_rng(14).poisson(2, size=(5, 8)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(5)]),
        var=pd.DataFrame(index=genes),
    )
    reference.write_h5ad(reference_h5ad)
    spatial.write_h5ad(spatial_h5ad)
    captured = {}

    def fake_train(*args, **kwargs):
        captured.update(kwargs)
        return object()

    class FakePredictions:
        predicted_labels = pd.Series(["A", "B", "A", "B", "A"], index=spatial.obs_names)

    fake_celltypist = types.SimpleNamespace(train=fake_train, annotate=lambda *args, **kwargs: FakePredictions())
    monkeypatch.setitem(sys.modules, "celltypist", fake_celltypist)

    result = cell_type_adapters.run_celltypist_adapter(
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        max_genes=8,
        max_reference_cells=1000,
    )

    assert captured["mini_batch"] is False
    assert captured["batch_size"] <= 1000
    assert result["tool"] == "celltypist"
    assert result["n_cells_predicted"] == 5


def test_run_cell_type_adapter_normalizes_rctd_warning_string(monkeypatch, tmp_path):
    reference_h5ad = tmp_path / "reference.h5ad"
    spatial_h5ad = tmp_path / "spatial.h5ad"
    ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 4)),
        obs=pd.DataFrame({"celltype": ["A", "A", "B", "B", "C", "C"]}, index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
    ).write_h5ad(reference_h5ad)
    spatial = ad.AnnData(
        X=np.random.default_rng(2).poisson(2, size=(5, 4)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(5)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
    )
    spatial.obsm["spatial"] = np.column_stack([np.arange(5), np.zeros(5)])
    spatial.write_h5ad(spatial_h5ad)

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = Path(inputs["output_csv"])
        pd.DataFrame({"cell_id": ["spot0", "spot1"], "predicted_celltype": ["A", "B"]}).to_csv(
            output_csv,
            index=False,
        )
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "cell_type_annotation_result.v1",
                "tool": "rctd",
                "reference_h5ad": inputs["reference_h5ad"],
                "spatial_h5ad": inputs["spatial_h5ad"],
                "label_column": inputs["label_column"],
                "n_cells_predicted": 2,
                "n_genes_used": 4,
                "output_csv": inputs["output_csv"],
                "warnings": "bounded RCTD adapter warning",
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)

    result_path = cell_type_adapters.run_cell_type_adapter(
        tool_id="rctd",
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        max_genes=4,
        max_reference_cells=6,
    )
    payload = json.loads(result_path.read_text(encoding="utf-8"))

    assert payload["warnings"] == ["bounded RCTD adapter warning"]


def test_run_scanpy_adapter_writes_reference_ingest_predictions(tmp_path):
    reference_h5ad = tmp_path / "reference.h5ad"
    spatial_h5ad = tmp_path / "spatial.h5ad"
    rng = np.random.default_rng(13)
    genes = [f"G{i}" for i in range(6)]
    reference = ad.AnnData(
        X=np.vstack(
            [
                rng.poisson(8, size=(8, 6)),
                rng.poisson(2, size=(8, 6)),
            ]
        ),
        obs=pd.DataFrame(
            {"celltype": ["TypeA"] * 8 + ["TypeB"] * 8},
            index=[f"ref{i}" for i in range(16)],
        ),
        var=pd.DataFrame(index=genes),
    )
    reference.write_h5ad(reference_h5ad)
    spatial = ad.AnnData(
        X=np.vstack(
            [
                rng.poisson(8, size=(3, 6)),
                rng.poisson(2, size=(3, 6)),
            ]
        ),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=genes),
    )
    spatial.write_h5ad(spatial_h5ad)

    result_path = cell_type_adapters.run_cell_type_adapter(
        tool_id="scanpy",
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        max_genes=10,
        max_reference_cells=16,
    )
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    predictions = pd.read_csv(payload["output_csv"])

    assert payload["tool"] == "scanpy"
    assert payload["mode"] == "scanpy_ingest_reference_label_transfer"
    assert payload["n_cells_predicted"] == 6
    assert payload["n_genes_used"] <= 10
    assert set(predictions.columns) == {"cell_id", "predicted_celltype"}
    assert predictions["predicted_celltype"].notna().all()


def test_run_seurat_adapter_writes_reference_transfer_predictions(monkeypatch, tmp_path):
    reference_h5ad = tmp_path / "reference.h5ad"
    spatial_h5ad = tmp_path / "spatial.h5ad"
    genes = [f"G{i}" for i in range(6)]
    reference = ad.AnnData(
        X=np.random.default_rng(13).poisson(3, size=(8, 6)),
        obs=pd.DataFrame(
            {"celltype": ["TypeA"] * 4 + ["TypeB"] * 4},
            index=[f"ref{i}" for i in range(8)],
        ),
        var=pd.DataFrame(index=genes),
    )
    reference.write_h5ad(reference_h5ad)
    spatial = ad.AnnData(
        X=np.random.default_rng(14).poisson(3, size=(5, 6)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(5)]),
        var=pd.DataFrame(index=genes),
    )
    spatial.write_h5ad(spatial_h5ad)

    def fake_run_rscript(script, *, inputs, **kwargs):
        assert "FindTransferAnchors" in script
        assert "TransferData" in script
        assert Path(inputs["reference_expr_csv"]).exists()
        assert Path(inputs["spatial_expr_csv"]).exists()
        assert Path(inputs["reference_labels_csv"]).exists()
        output_csv = Path(inputs["output_csv"])
        pd.DataFrame(
            {
                "cell_id": [f"cell{i}" for i in range(5)],
                "predicted_celltype": ["TypeA", "TypeA", "TypeB", "TypeB", "TypeA"],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "seurat ok",
            "stderr": "",
            "result": {
                "schema_version": "cell_type_annotation_result.v1",
                "tool": "seurat",
                "mode": "seurat_reference_label_transfer",
                "reference_h5ad": inputs["reference_h5ad"],
                "spatial_h5ad": inputs["spatial_h5ad"],
                "label_column": inputs["label_column"],
                "n_cells_predicted": 5,
                "n_genes_used": 6,
                "output_csv": inputs["output_csv"],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)

    result_path = cell_type_adapters.run_cell_type_adapter(
        tool_id="seurat",
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        max_genes=10,
        max_reference_cells=8,
    )
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    predictions = pd.read_csv(payload["output_csv"])

    assert payload["tool"] == "seurat"
    assert payload["mode"] == "seurat_reference_label_transfer"
    assert payload["n_cells_predicted"] == 5
    assert payload["n_genes_used"] == 6
    assert set(predictions.columns) == {"cell_id", "predicted_celltype"}


def test_run_celltrek_adapter_writes_coordinate_mapping_predictions(monkeypatch, tmp_path):
    reference_h5ad = tmp_path / "reference.h5ad"
    spatial_h5ad = tmp_path / "spatial.h5ad"
    genes = [f"G{i}" for i in range(7)]
    reference = ad.AnnData(
        X=np.random.default_rng(13).poisson(3, size=(9, 7)),
        obs=pd.DataFrame(
            {"celltype": ["TypeA"] * 3 + ["TypeB"] * 3 + ["TypeC"] * 3},
            index=[f"ref{i}" for i in range(9)],
        ),
        var=pd.DataFrame(index=genes),
    )
    reference.write_h5ad(reference_h5ad)
    spatial = ad.AnnData(
        X=np.random.default_rng(14).poisson(3, size=(6, 7)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=genes),
    )
    spatial.obsm["spatial"] = np.array(
        [[0, 0], [1, 0], [2, 0], [0, 1], [1, 1], [2, 1]],
        dtype=float,
    )
    spatial.write_h5ad(spatial_h5ad)

    def fake_run_rscript(script, *, inputs, **kwargs):
        assert "library(CellTrek)" in script
        assert "CellTrek::celltrek_from_dist" in script
        assert "python_cosine_expression_distance" in script
        assert Path(inputs["reference_expr_csv"]).exists()
        assert Path(inputs["reference_labels_csv"]).exists()
        assert Path(inputs["distance_csv"]).exists()
        assert Path(inputs["spatial_coords_csv"]).exists()
        distance = pd.read_csv(inputs["distance_csv"], index_col=0)
        assert distance.shape == (9, 6)
        coords = pd.read_csv(inputs["spatial_coords_csv"])
        assert {"cell_id", "x", "y"}.issubset(coords.columns)
        output_csv = Path(inputs["output_csv"])
        mapped_csv = Path(inputs["mapped_coordinates_csv"])
        pd.DataFrame(
            {
                "cell_id": ["ref0", "ref1", "ref2"],
                "predicted_celltype": ["TypeA", "TypeA", "TypeB"],
            }
        ).to_csv(output_csv, index=False)
        pd.DataFrame(
            {
                "cell_id": ["ref0", "ref1", "ref2"],
                "reference_cell_id": ["ref0", "ref1", "ref2"],
                "predicted_celltype": ["TypeA", "TypeA", "TypeB"],
                "mapped_x": [0.0, 1.0, 2.0],
                "mapped_y": [0.1, 0.1, 0.1],
            }
        ).to_csv(mapped_csv, index=False)
        return {
            "status": "ok",
            "stdout": "celltrek ok",
            "stderr": "",
            "result": {
                "schema_version": "cell_type_annotation_result.v1",
                "tool": "celltrek",
                "mode": "celltrek_scrna_to_spatial_coordinate_mapping_from_distance",
                "reference_h5ad": inputs["reference_h5ad"],
                "spatial_h5ad": inputs["spatial_h5ad"],
                "label_column": inputs["label_column"],
                "n_cells_predicted": 3,
                "n_reference_cells": 9,
                "n_spatial_locations": 6,
                "n_genes_used": 7,
                "output_csv": inputs["output_csv"],
                "mapped_coordinates_csv": inputs["mapped_coordinates_csv"],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    monkeypatch.setenv("SPATIAL_EXPLORER_CELLTREK_MAX_SPATIAL_CELLS", "10")

    result_path = cell_type_adapters.run_cell_type_adapter(
        tool_id="celltrek",
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        max_genes=10,
        max_reference_cells=9,
    )
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    predictions = pd.read_csv(payload["output_csv"])
    mapped = pd.read_csv(payload["mapped_coordinates_csv"])

    assert payload["tool"] == "celltrek"
    assert payload["mode"] == "celltrek_scrna_to_spatial_coordinate_mapping_from_distance"
    assert payload["n_cells_predicted"] == 3
    assert "not ordinary ST spot label transfer" in " ".join(payload["warnings"])
    assert set(predictions.columns) == {"cell_id", "predicted_celltype"}
    assert {"reference_cell_id", "mapped_x", "mapped_y"}.issubset(set(mapped.columns))


def test_run_sctype_adapter_writes_marker_score_predictions(monkeypatch, tmp_path):
    reference_h5ad = tmp_path / "reference.h5ad"
    spatial_h5ad = tmp_path / "spatial.h5ad"
    genes = [f"G{i}" for i in range(6)]
    ad.AnnData(
        X=np.random.default_rng(13).poisson(3, size=(8, 6)),
        obs=pd.DataFrame(
            {"celltype": ["TypeA"] * 4 + ["TypeB"] * 4},
            index=[f"ref{i}" for i in range(8)],
        ),
        var=pd.DataFrame(index=genes),
    ).write_h5ad(reference_h5ad)
    ad.AnnData(
        X=np.random.default_rng(14).poisson(3, size=(5, 6)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(5)]),
        var=pd.DataFrame(index=genes),
    ).write_h5ad(spatial_h5ad)

    def fake_run_rscript(script, *, inputs, **kwargs):
        assert "sctype_score" in script
        assert "gene_sets_prepare" in script
        assert "library(HGNChelper)" in script
        assert Path(inputs["sctype_score_r"]).exists()
        assert Path(inputs["gene_sets_prepare_r"]).exists()
        assert Path(inputs["database_xlsx"]).exists()
        assert Path(inputs["spatial_expr_csv"]).exists()
        output_csv = Path(inputs["output_csv"])
        pd.DataFrame(
            {
                "cell_id": [f"cell{i}" for i in range(5)],
                "predicted_celltype": ["TypeA", "Unknown", "TypeB", "TypeB", "TypeA"],
                "sctype_score": [4.0, 0.0, 3.0, 2.5, 4.2],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "sctype ok",
            "stderr": "",
            "result": {
                "schema_version": "cell_type_annotation_result.v1",
                "tool": "sctype",
                "mode": "sctype_marker_database_scoring",
                "reference_h5ad": inputs["reference_h5ad"],
                "spatial_h5ad": inputs["spatial_h5ad"],
                "label_column": inputs["label_column"],
                "tissue_type": inputs["tissue_type"],
                "n_cells_predicted": 5,
                "n_genes_used": 6,
                "output_csv": inputs["output_csv"],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)

    result_path = cell_type_adapters.run_cell_type_adapter(
        tool_id="sctype",
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        max_genes=10,
        max_reference_cells=8,
    )
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    predictions = pd.read_csv(payload["output_csv"])

    assert payload["tool"] == "sctype"
    assert payload["mode"] == "sctype_marker_database_scoring"
    assert payload["n_cells_predicted"] == 5
    assert payload["n_genes_used"] == 6
    assert "marker database" in " ".join(payload["warnings"])
    assert {"cell_id", "predicted_celltype", "sctype_score"}.issubset(set(predictions.columns))


def test_run_spatialanno_adapter_writes_marker_derived_predictions(monkeypatch, tmp_path):
    reference_h5ad = tmp_path / "reference.h5ad"
    spatial_h5ad = tmp_path / "spatial.h5ad"
    genes = [f"G{i}" for i in range(9)]
    reference = ad.AnnData(
        X=np.vstack(
            [
                np.tile([10, 8, 1, 1, 1, 1, 1, 1, 1], (5, 1)),
                np.tile([1, 1, 10, 8, 1, 1, 1, 1, 1], (5, 1)),
            ]
        ).astype(float),
        obs=pd.DataFrame(
            {"celltype": ["TypeA"] * 5 + ["TypeB"] * 5},
            index=[f"ref{i}" for i in range(10)],
        ),
        var=pd.DataFrame(index=genes),
    )
    reference.write_h5ad(reference_h5ad)
    spatial_x = np.random.default_rng(14).poisson(3, size=(6, 9)).astype(float)
    spatial_x[:, 1] = 0.0
    spatial_x[:, 8] = 0.0
    spatial = ad.AnnData(
        X=spatial_x,
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=genes),
    )
    spatial.obsm["spatial"] = np.column_stack([np.arange(6), np.zeros(6)])
    spatial.write_h5ad(spatial_h5ad)

    def fake_run_rscript(script, *, inputs, **kwargs):
        assert "SpatialAnno(" in script
        assert "marker_list_to_mat" in script
        assert "expr_mat <- t(expr_gene_cell)" in script
        assert "nrow(adj) != nrow(expr_mat)" in script
        assert "library(Matrix)" in script
        assert "adj <- Matrix(adj, sparse = TRUE)" in script
        assert "min_non_marker_variance" in script
        assert Path(inputs["spatial_expr_csv"]).exists()
        assert Path(inputs["markers_json"]).exists()
        expr = pd.read_csv(inputs["spatial_expr_csv"], index_col=0)
        assert "G1" not in set(expr.index)
        assert "G8" not in set(expr.index)
        assert {"G0", "G2", "G3"}.issubset(set(expr.index))
        assert float(inputs["min_non_marker_variance"]) > 0
        markers = json.loads(Path(inputs["markers_json"]).read_text(encoding="utf-8"))
        assert set(markers) == {"TypeA", "TypeB"}
        assert "G1" not in markers["TypeA"]
        assert all(markers[label] for label in markers)
        output_csv = Path(inputs["output_csv"])
        pd.DataFrame(
            {
                "cell_id": [f"cell{i}" for i in range(6)],
                "predicted_celltype": ["TypeA", "TypeA", "TypeB", "Unknown", "TypeB", "TypeA"],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "spatialanno ok",
            "stderr": "",
            "result": {
                "schema_version": "cell_type_annotation_result.v1",
                "tool": "spatialanno",
                "mode": "spatialanno_marker_derived_annotation",
                "reference_h5ad": inputs["reference_h5ad"],
                "spatial_h5ad": inputs["spatial_h5ad"],
                "label_column": inputs["label_column"],
                "n_cells_predicted": 6,
                "n_genes_used": expr.shape[0],
                "n_marker_genes": sum(len(v) for v in markers.values()),
                "output_csv": inputs["output_csv"],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)

    result_path = cell_type_adapters.run_cell_type_adapter(
        tool_id="spatialanno",
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        max_genes=8,
        max_reference_cells=10,
    )
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    predictions = pd.read_csv(payload["output_csv"])

    assert payload["tool"] == "spatialanno"
    assert payload["mode"] == "spatialanno_marker_derived_annotation"
    assert payload["n_cells_predicted"] == 6
    assert payload["n_marker_genes"] >= 2
    assert "marker-derived" in " ".join(payload["warnings"])
    assert set(predictions.columns) == {"cell_id", "predicted_celltype"}


def test_run_celldex_adapter_writes_reference_provider_predictions(monkeypatch, tmp_path):
    reference_h5ad = tmp_path / "reference.h5ad"
    spatial_h5ad = tmp_path / "spatial.h5ad"
    genes = [f"G{i}" for i in range(6)]
    ad.AnnData(
        X=np.random.default_rng(13).poisson(3, size=(8, 6)),
        obs=pd.DataFrame(
            {"celltype": ["TypeA"] * 4 + ["TypeB"] * 4},
            index=[f"ref{i}" for i in range(8)],
        ),
        var=pd.DataFrame(index=genes),
    ).write_h5ad(reference_h5ad)
    ad.AnnData(
        X=np.random.default_rng(14).poisson(3, size=(5, 6)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(5)]),
        var=pd.DataFrame(index=genes),
    ).write_h5ad(spatial_h5ad)

    def fake_run_rscript(script, *, inputs, **kwargs):
        assert "library(celldex)" in script
        assert "library(SingleR)" in script
        assert "MouseRNAseqData" in script
        assert "Celldex is a reference provider" in script
        assert Path(inputs["spatial_expr_csv"]).exists()
        assert inputs["celldex_reference"] == "MouseRNAseqData"
        output_csv = Path(inputs["output_csv"])
        pd.DataFrame(
            {
                "cell_id": [f"cell{i}" for i in range(5)],
                "predicted_celltype": ["Neuron", "Astrocyte", "Neuron", "Microglia", "Neuron"],
            }
        ).to_csv(output_csv, index=False)
        return {
            "status": "ok",
            "stdout": "celldex ok",
            "stderr": "",
            "result": {
                "schema_version": "cell_type_annotation_result.v1",
                "tool": "celldex",
                "mode": "celldex_reference_provider_singler",
                "reference_h5ad": inputs["reference_h5ad"],
                "spatial_h5ad": inputs["spatial_h5ad"],
                "label_column": inputs["label_column"],
                "celldex_reference": inputs["celldex_reference"],
                "n_cells_predicted": 5,
                "n_genes_used": 6,
                "output_csv": inputs["output_csv"],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    monkeypatch.setenv("SPATIAL_EXPLORER_CELLDEX_REFERENCE", "MouseRNAseqData")

    result_path = cell_type_adapters.run_cell_type_adapter(
        tool_id="celldex",
        reference_h5ad=reference_h5ad,
        spatial_h5ad=spatial_h5ad,
        out_dir=tmp_path / "out",
        label_column="celltype",
        max_genes=10,
        max_reference_cells=8,
    )
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    predictions = pd.read_csv(payload["output_csv"])

    assert payload["tool"] == "celldex"
    assert payload["mode"] == "celldex_reference_provider_singler"
    assert payload["celldex_reference"] == "MouseRNAseqData"
    assert payload["n_cells_predicted"] == 5
    assert payload["n_genes_used"] == 6
    warning_text = " ".join(payload["warnings"])
    assert "Celldex is a reference provider" in warning_text
    assert "not a standalone annotation algorithm" in warning_text
    assert set(predictions.columns) == {"cell_id", "predicted_celltype"}
