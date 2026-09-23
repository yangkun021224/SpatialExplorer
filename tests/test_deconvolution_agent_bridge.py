from __future__ import annotations

import ast
import json
from pathlib import Path
from types import SimpleNamespace

import anndata as ad
import numpy as np
import pandas as pd
import pytest

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agents.planner_agent import AnalysisStep
from spatial_explorer.core5.deconvolution_adapters import (
    _format_tangram_composition_matrix,
    run_berglund_deconvolution_adapter,
    run_card_deconvolution_adapter,
    run_cell2location_deconvolution_adapter,
    run_destvi_deconvolution_adapter,
    run_dstg_deconvolution_adapter,
    run_nmfreg_deconvolution_adapter,
    run_retained_prediction_deconvolution_adapter,
    run_rctd_deconvolution_adapter,
    run_sd2_deconvolution_adapter,
    run_spatialdecon_deconvolution_adapter,
    run_spatialdwls_deconvolution_adapter,
    run_spicemix_deconvolution_adapter,
    run_spotlight_deconvolution_adapter,
    run_stereoscope_deconvolution_adapter,
    run_stride_deconvolution_adapter,
    run_stdeconvolve_deconvolution_adapter,
)


def test_deconvolution_direct_override_uses_tangram_adapter_bridge():
    step = AnalysisStep(
        scale_name="Deconvolution",
        scale_goal="Estimate cell-type composition in spatial spots.",
        skill_name="Deconvolution",
        skill_category="deconvolution",
        selected_tools=["tangram", "card"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_tangram_deconvolution_adapter" in code
    assert "_DECONV_SELECTED_TOOLS = ['tangram', 'card']" in code
    assert "DECONVOLUTION_ADAPTER_EVIDENCE" in code
    assert "DECONVOLUTION_ADAPTER_FALLBACK" in code


def test_deconvolution_template_merges_adapter_matrix_into_uns(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_tangram_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.7, 0.3], [0.2, 0.8]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "tangram",
                    "mode": "clusters",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_tangram_deconvolution_adapter",
        fake_run_tangram_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["tangram"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "tangram"
    assert out.uns["deconvolution_adapter"]["n_spots"] == 2
    assert out.uns["deconvolution_adapter"]["n_cell_types"] == 2
    assert out.uns["deconvolution"]["A"] == [0.7, 0.2]
    assert (tmp_path / "csv" / "cell_type_proportions.csv").exists()


def test_deconvolution_template_can_route_to_rctd(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_rctd_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.6, 0.4], [0.1, 0.9]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "rctd",
                    "mode": "doublet",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_rctd_deconvolution_adapter",
        fake_run_rctd_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["rctd", "tangram"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "rctd"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.6, 0.1]


def test_deconvolution_template_can_route_to_spotlight(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_spotlight_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.55, 0.45], [0.15, 0.85]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "spotlight",
                    "mode": "nnls_after_nmf",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_spotlight_deconvolution_adapter",
        fake_run_spotlight_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["spotlight", "tangram"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "spotlight"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.55, 0.15]


def test_deconvolution_template_can_route_to_card(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_card_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.65, 0.35], [0.25, 0.75]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "card",
                    "mode": "card_ref",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_card_deconvolution_adapter",
        fake_run_card_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["card", "tangram"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "card"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.65, 0.25]


def test_deconvolution_template_can_route_to_spatialdwls(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_spatialdwls_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.45, 0.55], [0.85, 0.15]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "spatialdwls",
                    "mode": "giotto_dwls_direct",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_spatialdwls_deconvolution_adapter",
        fake_run_spatialdwls_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["spatialdwls", "tangram"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "spatialdwls"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.45, 0.85]


def test_deconvolution_template_can_route_to_spatialdecon(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_spatialdecon_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.35, 0.65], [0.75, 0.25]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "spatialdecon",
                    "mode": "spatialdecon_profile_matrix",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_spatialdecon_deconvolution_adapter",
        fake_run_spatialdecon_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["spatialdecon", "tangram"])
    assert "spatialdecon" in code.split("_DECONV_KNOWN_TOOLS", 1)[1].split("\n", 1)[0]
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "spatialdecon"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.35, 0.75]


def test_deconvolution_template_can_route_to_stride_original_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_stride_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.42, 0.58], [0.77, 0.23]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "stride",
                    "mode": "stride_topic_model_original",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_stride_deconvolution_adapter",
        fake_run_stride_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["stride"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "stride"
    assert out.uns["deconvolution_adapter"]["mode"] == "stride_topic_model_original"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.42, 0.77]


def test_deconvolution_template_can_route_to_stereoscope_original_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_stereoscope_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.31, 0.69], [0.8, 0.2]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "stereoscope",
                    "mode": "stereoscope_original",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_stereoscope_deconvolution_adapter",
        fake_run_stereoscope_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["stereoscope"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "stereoscope"
    assert out.uns["deconvolution_adapter"]["mode"] == "stereoscope_original"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.31, 0.8]


def test_deconvolution_template_can_route_to_nmfreg_original_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_nmfreg_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.64, 0.36], [0.2, 0.8]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "nmfreg",
                    "mode": "nmfreg_nmf_nnls_original",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_nmfreg_deconvolution_adapter",
        fake_run_nmfreg_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["nmfreg"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "nmfreg"
    assert out.uns["deconvolution_adapter"]["mode"] == "nmfreg_nmf_nnls_original"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.64, 0.2]


@pytest.mark.parametrize(
    ("tool", "mode"),
    [
        ("spicemix", "spicemix_original_latent_factors"),
        ("dstg", "dstg_original_gcn"),
        ("sd2", "sd2_original_gcn"),
        ("berglund", "berglund_std_poisson_original"),
    ],
)
def test_deconvolution_template_can_route_retained_gap_tools_to_original_adapters(
    monkeypatch,
    tmp_path,
    tool,
    mode,
):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).poisson(2, size=(8, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    ).write_h5ad(ref_path)

    def fake_original_adapter(**kwargs):
        assert kwargs["spatial_h5ad"] == h5ad_path
        assert kwargs["reference_h5ad"] == ref_path
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.62, 0.38], [0.2, 0.8]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": tool,
                    "mode": mode,
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 5,
                    "output_csv": str(csv_path),
                    "warnings": ["original method adapter route"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(deconv_adapters, f"run_{tool}_deconvolution_adapter", fake_original_adapter)
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))
    monkeypatch.delenv("SPATIAL_EXPLORER_DECONV_RETAINED_PREDICTION_CSV", raising=False)

    code = AnalystAgent._direct_deconvolution_template([tool])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, f"<deconv_{tool}_original_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == tool
    assert out.uns["deconvolution_adapter"]["mode"] == mode
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.62, 0.2]


def test_deconvolution_template_can_route_to_destvi(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_destvi_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.35, 0.65], [0.75, 0.25]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "destvi",
                    "mode": "scvi_destvi",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_destvi_deconvolution_adapter",
        fake_run_destvi_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["destvi", "tangram"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "destvi"
    assert out.uns["deconvolution_adapter"]["mode"] == "scvi_destvi"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.35, 0.75]


def test_deconvolution_template_can_route_to_cell2location(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).normal(size=(10, 4)).clip(min=0),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_cell2location_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.4, 0.6], [0.8, 0.2]],
            index=["spot0", "spot1"],
            columns=["A", "B"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "cell2location",
                    "mode": "cell2location_regression_abundance",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["A", "B"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_cell2location_deconvolution_adapter",
        fake_run_cell2location_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["cell2location", "tangram"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "cell2location"
    assert out.uns["deconvolution_adapter"]["mode"] == "cell2location_regression_abundance"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["A"] == [0.4, 0.8]


def test_deconvolution_template_can_route_to_stdeconvolve(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).poisson(2, size=(8, 4)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(14).poisson(3, size=(10, 4)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    ).write_h5ad(ref_path)

    def fake_run_stdeconvolve_deconvolution_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.25, 0.75], [0.6, 0.4]],
            index=["spot0", "spot1"],
            columns=["topic_1", "topic_2"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "stdeconvolve",
                    "mode": "reference_free_lda_topics",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["topic_1", "topic_2"],
                    "n_genes": 4,
                    "output_csv": str(csv_path),
                    "warnings": ["reference-free topics are not named cell types"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_stdeconvolve_deconvolution_adapter",
        fake_run_stdeconvolve_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))

    code = AnalystAgent._direct_deconvolution_template(["stdeconvolve", "tangram"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "stdeconvolve"
    assert out.uns["deconvolution_adapter"]["mode"] == "reference_free_lda_topics"
    assert out.uns["deconvolution_adapter"]["matrix_orientation"] == "spots_by_cell_types"
    assert out.uns["deconvolution"]["topic_1"] == [0.25, 0.6]


def test_deconvolution_template_can_route_to_retained_prediction_tool(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(8, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)
    retained_csv = tmp_path / "SpiceMix.csv"
    pd.DataFrame(
        [[0.8, 0.2], [0.1, 0.9]],
        index=["spot0", "spot1"],
        columns=["eNeuron", "astrocytes"],
    ).to_csv(retained_csv)

    def fake_run_retained_prediction_deconvolution_adapter(**kwargs):
        assert kwargs["tool"] == "spicemix"
        assert kwargs["prediction_csv"] == retained_csv
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        result_path = out_dir / "deconvolution_result.v1.json"
        pd.DataFrame(
            [[0.8, 0.2], [0.1, 0.9]],
            index=["spot0", "spot1"],
            columns=["eNeuron", "astrocytes"],
        ).to_csv(csv_path)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "deconvolution_result.v1",
                    "tool": "spicemix",
                    "mode": "retained_prediction_contract",
                    "matrix_orientation": "spots_by_cell_types",
                    "n_reference_items": 2,
                    "n_spots": 2,
                    "n_cell_types": 2,
                    "cell_type_names": ["eNeuron", "astrocytes"],
                    "n_genes": None,
                    "output_csv": str(csv_path),
                    "warnings": [
                        "retained prediction CSV route: validates and normalizes an existing prediction table; does not execute the original algorithm",
                    ],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    monkeypatch.setattr(
        deconv_adapters,
        "run_retained_prediction_deconvolution_adapter",
        fake_run_retained_prediction_deconvolution_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_RETAINED_PREDICTION_CSV", str(retained_csv))

    code = AnalystAgent._direct_deconvolution_template(["spicemix"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<deconv_retained_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["deconvolution_adapter"]["tool"] == "spicemix"
    assert out.uns["deconvolution_adapter"]["mode"] == "retained_prediction_contract"
    assert out.uns["deconvolution"]["eNeuron"] == [0.8, 0.1]


def test_run_retained_prediction_deconvolution_adapter_writes_contract(tmp_path):
    retained_csv = tmp_path / "SpiceMix.csv"
    pd.DataFrame(
        [[2.0, 1.0], [0.0, 0.0], [0.25, 0.75]],
        index=["spot0", "spot1", "spot2"],
        columns=["eNeuron", "astrocytes"],
    ).to_csv(retained_csv)

    result_path = run_retained_prediction_deconvolution_adapter(
        tool="spicemix",
        prediction_csv=retained_csv,
        out_dir=tmp_path / "spicemix",
        spatial_dataset_label="seqFISH_10000",
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "spicemix"
    assert payload["mode"] == "retained_prediction_contract"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["spatial_dataset"] == "seqFISH_10000"
    assert payload["source_prediction_csv"] == retained_csv.as_posix()
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert payload["n_genes"] is None
    assert payload["row_sum_min"] == pytest.approx(1.0)
    assert payload["row_sum_max"] == pytest.approx(1.0)
    assert payload["negative_entry_count"] == 0
    assert payload["nonfinite_entry_count"] == 0
    assert "unassigned" in matrix.columns
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])
    warning_text = " ".join(payload["warnings"])
    assert "retained prediction CSV" in warning_text
    assert "does not execute the original algorithm" in warning_text
    assert "JSD/RMSE scoring remains blocked" in warning_text


def test_run_rctd_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.obsm["spatial"] = np.column_stack([np.arange(6), np.zeros(6)])
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            [[0.25, 0.75], [0.0, 0.0], [1.0, 0.0]],
            index=["spot0", "spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(output_csv)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "deconvolution_result.v1",
                "tool": "rctd",
                "spatial_dataset": inputs["spatial_h5ad"],
                "reference_dataset": inputs["reference_h5ad"],
                "mode": inputs["doublet_mode"],
                "label_column": inputs["label_column"],
                "matrix_orientation": "spots_by_cell_types",
                "n_reference_items": 2,
                "n_spots": 3,
                "n_cell_types": 2,
                "cell_type_names": ["A", "B"],
                "n_genes": 5,
                "output_csv": output_csv,
                "weight_source": "results_df_plus_weights_doublet",
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result_path = run_rctd_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "rctd",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "rctd"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["weight_source"] == "results_df_plus_weights_doublet"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert "unassigned" in matrix.columns
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_card_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.obsm["spatial"] = np.column_stack([np.arange(6), np.zeros(6)])
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            [[0.3, 0.7], [0.0, 0.0], [0.8, 0.2]],
            index=["spot0", "spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(output_csv)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "deconvolution_result.v1",
                "tool": "card",
                "spatial_dataset": inputs["spatial_h5ad"],
                "reference_dataset": inputs["reference_h5ad"],
                "mode": "card_ref",
                "label_column": inputs["label_column"],
                "matrix_orientation": "spots_by_cell_types",
                "n_reference_items": 2,
                "n_spots": 3,
                "n_cell_types": 2,
                "cell_type_names": ["A", "B"],
                "n_genes": 5,
                "output_csv": output_csv,
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result_path = run_card_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "card",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "card"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert "unassigned" in matrix.columns
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_spatialdwls_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            [[0.4, 0.6], [0.0, 0.0], [0.7, 0.3]],
            index=["spot0", "spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(output_csv)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "deconvolution_result.v1",
                "tool": "spatialdwls",
                "spatial_dataset": inputs["spatial_h5ad"],
                "reference_dataset": inputs["reference_h5ad"],
                "mode": "giotto_dwls_direct",
                "label_column": inputs["label_column"],
                "matrix_orientation": "spots_by_cell_types",
                "n_reference_items": 2,
                "n_spots": 3,
                "n_cell_types": 2,
                "cell_type_names": ["A", "B"],
                "n_genes": 5,
                "engine": "Giotto",
                "giotto_version": "4.2.3",
                "output_csv": output_csv,
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result_path = run_spatialdwls_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "spatialdwls",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "spatialdwls"
    assert payload["mode"] == "giotto_dwls_direct"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["engine"] == "Giotto"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert "unassigned" in matrix.columns
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_spatialdecon_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    def fake_run_rscript(script, *, inputs, **kwargs):
        assert "SpatialDecon::spatialdecon" in script
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            [[0.2, 0.8], [0.0, 0.0], [0.55, 0.45]],
            index=["spot0", "spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(output_csv)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "deconvolution_result.v1",
                "tool": "spatialdecon",
                "spatial_dataset": inputs["spatial_h5ad"],
                "reference_dataset": inputs["reference_h5ad"],
                "mode": "spatialdecon_profile_matrix",
                "label_column": inputs["label_column"],
                "matrix_orientation": "spots_by_cell_types",
                "n_reference_items": 2,
                "n_spots": 3,
                "n_cell_types": 2,
                "cell_type_names": ["A", "B"],
                "n_genes": 5,
                "engine": "SpatialDecon",
                "spatialdecon_version": "1.0.0",
                "output_csv": output_csv,
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result_path = run_spatialdecon_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "spatialdecon",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "spatialdecon"
    assert payload["mode"] == "spatialdecon_profile_matrix"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["engine"] == "SpatialDecon"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert "unassigned" in matrix.columns
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_spotlight_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    def fake_run_rscript(script, *, inputs, **kwargs):
        output_csv = inputs["output_csv"]
        pd.DataFrame(
            [[0.2, 0.8], [0.0, 0.0], [0.6, 0.4]],
            index=["spot0", "spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(output_csv)
        return {
            "status": "ok",
            "stdout": "",
            "stderr": "",
            "result": {
                "schema_version": "deconvolution_result.v1",
                "tool": "spotlight",
                "spatial_dataset": inputs["spatial_h5ad"],
                "reference_dataset": inputs["reference_h5ad"],
                "mode": "nnls_after_nmf",
                "label_column": inputs["label_column"],
                "matrix_orientation": "spots_by_cell_types",
                "n_reference_items": 2,
                "n_spots": 3,
                "n_cell_types": 2,
                "cell_type_names": ["A", "B"],
                "n_genes": 5,
                "n_markers": 4,
                "output_csv": output_csv,
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result_path = run_spotlight_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "spotlight",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "spotlight"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert "unassigned" in matrix.columns
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_destvi_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    class FakeCondSCVI:
        @staticmethod
        def setup_anndata(adata, labels_key):
            adata.uns["fake_condscvi_setup"] = {"labels_key": labels_key}

        def __init__(self, adata, n_latent, **kwargs):
            self.adata = adata
            self.n_latent = n_latent

        def train(self, max_epochs, **kwargs):
            self.max_epochs = max_epochs

    class FakeDestVI:
        @staticmethod
        def setup_anndata(adata):
            adata.uns["fake_destvi_setup"] = True

        @classmethod
        def from_rna_model(cls, spatial_adata, sc_model):
            return cls(spatial_adata, sc_model)

        def __init__(self, spatial_adata, sc_model):
            self.spatial_adata = spatial_adata
            self.sc_model = sc_model

        def train(self, max_epochs, **kwargs):
            self.max_epochs = max_epochs

        def get_proportions(self, normalize=True, **kwargs):
            return pd.DataFrame(
                [[0.2, 0.8], [0.0, 0.0], [0.6, 0.4]],
                index=self.spatial_adata.obs_names.astype(str),
                columns=["A", "B"],
            )

    import scvi.model

    monkeypatch.setattr(scvi.model, "CondSCVI", FakeCondSCVI)
    monkeypatch.setattr(scvi.model, "DestVI", FakeDestVI)

    result_path = run_destvi_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "destvi",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
        condscvi_epochs=1,
        destvi_epochs=1,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "destvi"
    assert payload["mode"] == "scvi_destvi"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert payload["n_reference_items"] == 3
    assert "unassigned" in matrix.columns
    assert matrix["unassigned"].max() == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_cell2location_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    class FakeRegressionModel:
        @staticmethod
        def setup_anndata(adata, labels_key):
            adata.uns["fake_cell2loc_regression_setup"] = {"labels_key": labels_key}

        def __init__(self, adata):
            self.adata = adata

        def train(self, max_epochs, **kwargs):
            self.max_epochs = max_epochs

        def export_posterior(self, adata, sample_kwargs=None, **kwargs):
            adata.varm["means_per_cluster_mu_fg"] = pd.DataFrame(
                {
                    "means_per_cluster_mu_fg_A": [1.0, 2.0, 3.0, 4.0, 5.0],
                    "means_per_cluster_mu_fg_B": [5.0, 4.0, 3.0, 2.0, 1.0],
                },
                index=adata.var_names.astype(str),
            )
            return adata

    spatial_train_batches = []

    class FakeCell2location:
        @staticmethod
        def setup_anndata(adata):
            adata.uns["fake_cell2location_setup"] = True

        def __init__(self, adata, cell_state_df, **kwargs):
            self.adata = adata
            self.cell_state_df = cell_state_df

        def train(self, max_epochs, **kwargs):
            self.max_epochs = max_epochs
            spatial_train_batches.append(kwargs.get("batch_size", "missing"))

        def export_posterior(self, adata, sample_kwargs=None, **kwargs):
            adata.obsm["q05_cell_abundance_w_sf"] = pd.DataFrame(
                [[0.1, 0.9], [0.0, 0.0], [0.55, 0.45]],
                index=adata.obs_names.astype(str),
                columns=["A", "B"],
            )
            return adata

    import cell2location.models

    monkeypatch.setattr(cell2location.models, "RegressionModel", FakeRegressionModel)
    monkeypatch.setattr(cell2location.models, "Cell2location", FakeCell2location)

    result_path = run_cell2location_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "cell2location",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
        regression_epochs=1,
        cell2location_epochs=1,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    # the non-amortised spatial model trains on the full data; minibatches left it at its prior
    assert spatial_train_batches == [None]
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "cell2location"
    assert payload["mode"] == "cell2location_regression_abundance"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert payload["n_reference_items"] == 3
    assert payload["abundance_source"] == "q05_cell_abundance_w_sf"
    assert "unassigned" in matrix.columns
    assert matrix["unassigned"].max() == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_stdeconvolve_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.write_h5ad(spatial_path)
    reference_path = tmp_path / "reference.h5ad"
    ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(4, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A", "A", "B", "B"]}, index=[f"cell{i}" for i in range(4)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    ).write_h5ad(reference_path)

    def fake_run_rscript(script, *, inputs, **kwargs):
        assert "fitLDA" in script
        assert "getBetaTheta" in script
        assert Path(inputs["spatial_expr_csv"]).exists()
        output_csv = Path(inputs["output_csv"])
        pd.DataFrame(
            [[0.2, 0.8], [0.0, 0.0], [0.55, 0.45]],
            index=["spot0", "spot1", "spot2"],
            columns=["topic_1", "topic_2"],
        ).to_csv(output_csv)
        return {
            "status": "ok",
            "stdout": "stdeconvolve ok",
            "stderr": "",
            "result": {
                "schema_version": "deconvolution_result.v1",
                "tool": "stdeconvolve",
                "spatial_dataset": inputs["spatial_h5ad"],
                "reference_dataset": None,
                "mode": "reference_free_lda_topics",
                "label_column": None,
                "matrix_orientation": "spots_by_cell_types",
                "n_reference_items": 2,
                "n_spots": 3,
                "n_cell_types": 2,
                "cell_type_names": ["topic_1", "topic_2"],
                "n_genes": 5,
                "output_csv": inputs["output_csv"],
                "warnings": inputs["warnings"],
            },
        }

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    result_path = run_stdeconvolve_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "stdeconvolve",
        max_spots=3,
        max_genes=5,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    csv_header = Path(payload["output_csv"]).read_text(encoding="utf-8").splitlines()[0]
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "stdeconvolve"
    assert payload["mode"] == "reference_free_lda_topics"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert payload["n_reference_items"] == 3
    assert csv_header.startswith("spot_id,")
    assert "unassigned" in matrix.columns
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_stride_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    def fake_deconvolve(**kwargs):
        out_dir = Path(kwargs["out_dir"])
        out_prefix = kwargs["out_prefix"]
        env = __import__("os").environ
        assert env["MPLBACKEND"] == "Agg"
        assert env["QT_QPA_PLATFORM"] == "offscreen"
        assert Path(kwargs["sc_count_file"]).exists()
        assert Path(kwargs["sc_anno_file"]).exists()
        assert Path(kwargs["st_count_file"]).exists()
        pd.DataFrame(
            [[0.2, 0.8], [0.0, 0.0], [0.55, 0.45]],
            index=["spot0", "spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(out_dir / f"{out_prefix}_spot_celltype_frac.txt", sep="\t")

    monkeypatch.setattr(
        "spatial_explorer.core5.deconvolution_adapters._run_stride_deconvolve",
        fake_deconvolve,
    )

    result_path = run_stride_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "stride",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "stride"
    assert payload["mode"] == "stride_topic_model_original"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert payload["n_reference_items"] == 3
    assert payload["n_genes"] == 5
    assert "unassigned" in matrix.columns
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_stereoscope_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    spatial = ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.random.default_rng(2).poisson(3, size=(10, 5)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(5)]),
    )
    reference.write_h5ad(reference_path)

    def fake_stereoscope(**kwargs):
        out_dir = Path(kwargs["out_dir"])
        section_dir = out_dir / Path(kwargs["st_count_file"]).stem
        section_dir.mkdir(parents=True, exist_ok=True)
        assert Path(kwargs["sc_count_file"]).exists()
        assert Path(kwargs["sc_labels_file"]).exists()
        assert Path(kwargs["st_count_file"]).exists()
        sc_counts = pd.read_csv(kwargs["sc_count_file"], sep="\t", index_col=0)
        sc_labels = pd.read_csv(kwargs["sc_labels_file"], sep="\t", index_col=0)
        st_counts = pd.read_csv(kwargs["st_count_file"], sep="\t", index_col=0)
        assert sc_counts.shape == (8, 5)
        assert all(str(idx).startswith("cell") for idx in sc_counts.index)
        assert "bio_celltype" in sc_labels.columns
        assert st_counts.shape == (3, 5)
        assert all(str(idx).startswith("spot") for idx in st_counts.index)
        pd.DataFrame(
            [[0.25, 0.75], [float("nan"), float("nan")], [0.4, 0.6]],
            index=["spot0", "spot1", "spot2"],
            columns=["A", "B"],
        ).to_csv(section_dir / "W.mock.tsv", sep="\t")

    monkeypatch.setattr(
        "spatial_explorer.core5.deconvolution_adapters._run_stereoscope",
        fake_stereoscope,
    )

    result_path = run_stereoscope_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "stereoscope",
        max_spots=3,
        max_reference_cells=8,
        max_genes=5,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "stereoscope"
    assert payload["mode"] == "stereoscope_original"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 3
    assert payload["n_cell_types"] == 3
    assert payload["n_reference_items"] == 3
    assert payload["n_genes"] == 5
    assert payload["nonfinite_entry_count"] == 2
    assert "unassigned" in matrix.columns
    assert not matrix.isna().any().any()
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0])


def test_run_nmfreg_deconvolution_adapter_writes_schema(tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    rng = np.random.default_rng(17)
    spatial = ad.AnnData(
        X=rng.poisson(4, size=(6, 8)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(8)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=np.vstack(
            [
                rng.poisson(8, size=(5, 8)),
                rng.poisson(2, size=(5, 8)),
            ]
        ),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(8)]),
    )
    reference.write_h5ad(reference_path)

    result_path = run_nmfreg_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "nmfreg",
        max_spots=4,
        max_reference_cells=8,
        max_genes=8,
        n_components=3,
        max_iter=80,
        seed=13,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "nmfreg"
    assert payload["mode"] == "nmfreg_nmf_nnls_original"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 4
    assert payload["n_cell_types"] == 2
    assert payload["n_reference_items"] == 2
    assert payload["n_genes"] == 8
    assert payload["n_components"] == 3
    assert payload["nonfinite_entry_count"] == 0
    assert set(matrix.columns) == {"A", "B"}
    assert not matrix.isna().any().any()
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0, 1.0])


def test_run_spicemix_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    rng = np.random.default_rng(21)
    spatial = ad.AnnData(
        X=rng.poisson(3, size=(6, 7)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(7)]),
    )
    spatial.obsm["spatial"] = np.column_stack([np.arange(6), np.zeros(6)])
    spatial.write_h5ad(spatial_path)
    ad.AnnData(
        X=rng.poisson(4, size=(8, 7)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 4 + ["B"] * 4}, index=[f"cell{i}" for i in range(8)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(7)]),
    ).write_h5ad(reference_path)

    def fake_spicemix(**kwargs):
        dataset_dir = Path(kwargs["dataset_dir"])
        assert (dataset_dir / "files" / "expression_0.txt").exists()
        assert (dataset_dir / "files" / "genes_0.txt").exists()
        assert (dataset_dir / "files" / "neighborhood_0.txt").exists()
        result_h5 = Path(kwargs["result_h5"])
        result_h5.parent.mkdir(parents=True, exist_ok=True)
        import h5py

        with h5py.File(result_h5, "w") as h5:
            h5.create_dataset(
                "latent_states/XT/0/10",
                data=np.array([[2.0, 1.0], [0.0, 0.0], [0.25, 0.75], [1.0, 1.0]]),
            )

    monkeypatch.setattr("spatial_explorer.core5.deconvolution_adapters._run_spicemix", fake_spicemix)

    result_path = run_spicemix_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "spicemix",
        max_spots=4,
        max_genes=7,
        n_factors=2,
        max_iter=10,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "spicemix"
    assert payload["mode"] == "spicemix_original_latent_factors"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 4
    assert payload["n_cell_types"] == 3
    assert payload["n_reference_items"] == 3
    assert payload["n_genes"] == 7
    assert payload["native_result_h5"].endswith("SpiceMix.h5")
    assert "unassigned" in matrix.columns
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0, 1.0])
    assert "reference-free latent factors" in " ".join(payload["warnings"])


@pytest.mark.parametrize(
    ("tool", "adapter", "runner_name", "mode"),
    [
        ("dstg", run_dstg_deconvolution_adapter, "_run_dstg_original_gcn", "dstg_original_gcn"),
        ("sd2", run_sd2_deconvolution_adapter, "_run_sd2_original_gcn", "sd2_original_gcn"),
    ],
)
def test_run_original_gcn_deconvolution_adapters_write_schema(
    monkeypatch,
    tmp_path,
    tool,
    adapter,
    runner_name,
    mode,
):
    spatial_path = tmp_path / f"{tool}_spatial.h5ad"
    reference_path = tmp_path / f"{tool}_reference.h5ad"
    rng = np.random.default_rng(22)
    spatial = ad.AnnData(
        X=rng.poisson(3, size=(6, 7)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(7)]),
    )
    spatial.write_h5ad(spatial_path)
    reference = ad.AnnData(
        X=rng.poisson(4, size=(10, 7)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(7)]),
    )
    reference.write_h5ad(reference_path)

    def fake_gcn(**kwargs):
        assert kwargs["tool"] == tool
        assert kwargs["source_root"].exists()
        assert kwargs["spatial_matrix"].shape == (4, 7)
        assert kwargs["reference_matrix"].shape[1] == 7
        return pd.DataFrame(
            [[0.7, 0.3], [0.0, 0.0], [0.45, 0.55], [1.0, 0.0]],
            index=kwargs["spot_names"],
            columns=["A", "B"],
        )

    monkeypatch.setattr(f"spatial_explorer.core5.deconvolution_adapters.{runner_name}", fake_gcn)

    result_path = adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / tool,
        max_spots=4,
        max_reference_cells=8,
        max_genes=7,
        epochs=2,
        pseudo_spots=10,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == tool
    assert payload["mode"] == mode
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 4
    assert payload["n_cell_types"] == 3
    assert payload["n_reference_items"] == 3
    assert payload["n_genes"] == 7
    assert "unassigned" in matrix.columns
    assert matrix.loc[matrix.index[1], "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0, 1.0])
    assert "original TensorFlow GCN model" in " ".join(payload["warnings"])


def test_run_berglund_deconvolution_adapter_writes_schema(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    reference_path = tmp_path / "reference.h5ad"
    rng = np.random.default_rng(23)
    spatial = ad.AnnData(
        X=rng.poisson(3, size=(6, 7)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(7)]),
    )
    spatial.obsm["spatial"] = np.column_stack([np.arange(6), np.zeros(6)])
    spatial.write_h5ad(spatial_path)
    ad.AnnData(
        X=rng.poisson(4, size=(8, 7)),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 4 + ["B"] * 4}, index=[f"cell{i}" for i in range(8)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(7)]),
    ).write_h5ad(reference_path)

    def fake_std_poisson(**kwargs):
        counts_tsv = Path(kwargs["counts_tsv"])
        assert counts_tsv.exists()
        output_prefix = Path(kwargs["output_prefix"])
        theta_path = Path(output_prefix.as_posix() + "experiment0000-expected-mix.tsv.gz")
        pd.DataFrame(
            [[0.2, 0.8], [0.0, 0.0], [0.6, 0.4], [1.0, 0.0]],
            index=["0x0", "1x0", "2x0", "3x0"],
            columns=["Factor1", "Factor2"],
        ).to_csv(theta_path, sep="\t")

    monkeypatch.setattr("spatial_explorer.core5.deconvolution_adapters._run_berglund_std_poisson", fake_std_poisson)

    result_path = run_berglund_deconvolution_adapter(
        spatial_h5ad=spatial_path,
        reference_h5ad=reference_path,
        out_dir=tmp_path / "berglund",
        max_spots=4,
        max_genes=7,
        n_factors=2,
        iterations=2,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)
    assert payload["schema_version"] == "deconvolution_result.v1"
    assert payload["tool"] == "berglund"
    assert payload["mode"] == "berglund_std_poisson_original"
    assert payload["matrix_orientation"] == "spots_by_cell_types"
    assert payload["n_spots"] == 4
    assert payload["n_cell_types"] == 3
    assert payload["n_reference_items"] == 3
    assert payload["n_genes"] == 7
    assert payload["raw_matrix_kind"] == "std_output_experiment0000-expected-mix.tsv.gz"
    assert "unassigned" in matrix.columns
    assert matrix.loc[matrix.index[1], "unassigned"] == pytest.approx(1.0)
    assert matrix.sum(axis=1).tolist() == pytest.approx([1.0, 1.0, 1.0, 1.0])
    assert "std-poisson" in " ".join(payload["warnings"])


def test_format_tangram_composition_matrix_uses_spot_by_cell_type_orientation():
    mapped = SimpleNamespace(
        X=np.array(
            [
                [0.2, 0.8],
                [0.3, 0.7],
                [0.9, 0.1],
            ]
        ),
        obs_names=pd.Index(["cluster0", "cluster1", "cluster2"]),
        var_names=pd.Index(["spot0", "spot1"]),
        obs=pd.DataFrame(
            {"celltype_subset": ["A", "A", "B"]},
            index=["cluster0", "cluster1", "cluster2"],
        ),
    )

    composition = _format_tangram_composition_matrix(mapped, "celltype_subset")

    assert composition.index.tolist() == ["spot0", "spot1"]
    assert composition.columns.tolist() == ["A", "B"]
    assert composition.loc["spot0", "A"] == pytest.approx(0.5 / 1.4)
    assert composition.loc["spot0", "B"] == pytest.approx(0.9 / 1.4)
    assert composition.loc["spot1", "A"] == pytest.approx(0.9375)
    assert composition.loc["spot1", "B"] == pytest.approx(0.0625)
    assert composition.sum(axis=1).tolist() == pytest.approx([1.0, 1.0])


def _two_type_reference(path, n_genes):
    """Type A expresses the first genes, type B the last ones -> unambiguous mean profiles."""
    half = n_genes // 2
    a = np.array([[20.0] * half + [1.0] * (n_genes - half)] * 3)
    b = np.array([[1.0] * half + [20.0] * (n_genes - half)] * 3)
    ad.AnnData(
        X=np.vstack([a, b]),
        obs=pd.DataFrame({"celltype_subset": ["A"] * 3 + ["B"] * 3}, index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(n_genes)]),
    ).write_h5ad(path)


def test_stdeconvolve_topics_are_named_after_the_best_matching_reference_type(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 6)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(6)]),
    ).write_h5ad(spatial_path)
    reference_path = tmp_path / "reference.h5ad"
    _two_type_reference(reference_path, 6)

    def fake_run_rscript(script, *, inputs, **kwargs):
        assert "bt$beta" in script
        pd.DataFrame([[0.2, 0.8], [0.0, 0.0], [0.55, 0.45]], index=["spot0", "spot1", "spot2"],
                     columns=["topic_1", "topic_2"]).to_csv(inputs["output_csv"])
        # topic_1 looks like type B, topic_2 like type A
        pd.DataFrame([[0.01, 0.01, 0.02, 0.3, 0.3, 0.36], [0.3, 0.33, 0.3, 0.02, 0.02, 0.03]],
                     index=["topic_1", "topic_2"], columns=[f"G{i}" for i in range(6)]).to_csv(inputs["beta_csv"])
        return {"status": "ok", "stdout": "", "stderr": "", "result": {
            "schema_version": "deconvolution_result.v1", "tool": "stdeconvolve",
            "output_csv": inputs["output_csv"], "warnings": inputs["warnings"]}}

    import spatial_explorer.bridges.r_bridge as r_bridge

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    payload = json.loads(run_stdeconvolve_deconvolution_adapter(
        spatial_h5ad=spatial_path, reference_h5ad=reference_path, out_dir=tmp_path / "std",
        max_spots=3, max_genes=6).read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)

    assert payload["topic_to_cell_type"] == {"topic_1": "B", "topic_2": "A"}
    assert {"A", "B"} <= set(payload["cell_type_names"])
    assert matrix.loc["spot0", "A"] == pytest.approx(0.8) and matrix.loc["spot0", "B"] == pytest.approx(0.2)
    assert matrix.loc["spot1", "unassigned"] == pytest.approx(1.0)
    assert not any("not named biological cell types" in w for w in payload["warnings"])


def test_berglund_factors_are_named_after_the_best_matching_reference_type(monkeypatch, tmp_path):
    spatial_path = tmp_path / "spatial.h5ad"
    rng = np.random.default_rng(23)
    spatial = ad.AnnData(
        X=rng.poisson(3, size=(6, 6)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(6)]),
    )
    spatial.obsm["spatial"] = np.column_stack([np.arange(6), np.zeros(6)])
    spatial.write_h5ad(spatial_path)
    reference_path = tmp_path / "reference.h5ad"
    _two_type_reference(reference_path, 6)

    def fake_std_poisson(**kwargs):
        prefix = Path(kwargs["output_prefix"]).as_posix()
        pd.DataFrame([[0.2, 0.8], [0.0, 0.0], [0.6, 0.4], [1.0, 0.0]], index=["0x0", "1x0", "2x0", "3x0"],
                     columns=["Factor 1", "Factor 2"]).to_csv(prefix + "experiment0000-expected-mix.tsv.gz", sep="\t")
        # Factor 1 looks like type B, Factor 2 like type A
        pd.DataFrame({"Factor 1": [1, 2, 1, 90, 80, 95], "Factor 2": [85, 90, 80, 2, 1, 3]},
                     index=[f"G{i}" for i in range(6)]).to_csv(
            prefix + "experiment0000-contributions_gene_type.tsv.gz", sep="\t")

    monkeypatch.setattr("spatial_explorer.core5.deconvolution_adapters._run_berglund_std_poisson", fake_std_poisson)
    payload = json.loads(run_berglund_deconvolution_adapter(
        spatial_h5ad=spatial_path, reference_h5ad=reference_path, out_dir=tmp_path / "berglund",
        max_spots=4, max_genes=6, n_factors=2, iterations=2).read_text(encoding="utf-8"))
    matrix = pd.read_csv(payload["output_csv"], index_col=0)

    assert payload["factor_to_cell_type"] == {"berglund_factor_0": "B", "berglund_factor_1": "A"}
    assert payload["label_column"] == "celltype_subset"
    assert matrix.iloc[0]["A"] == pytest.approx(0.8) and matrix.iloc[0]["B"] == pytest.approx(0.2)
    assert matrix.iloc[3]["B"] == pytest.approx(1.0)


@pytest.mark.parametrize("env_value, expected", [("default", [2, 3, 4, 5, 6]), ("", [2])])
def test_stride_ntopics_default_follows_the_stride_source(monkeypatch, tmp_path, env_value, expected):
    """STRIDE's Deconvolution.py trains n_celltypes..3*n_celltypes topics when --ntopics is not given."""
    spatial_path, reference_path = tmp_path / "spatial.h5ad", tmp_path / "reference.h5ad"
    ad.AnnData(X=np.random.default_rng(1).poisson(2, size=(6, 5)),
               obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
               var=pd.DataFrame(index=[f"G{i}" for i in range(5)])).write_h5ad(spatial_path)
    ad.AnnData(X=np.random.default_rng(2).poisson(3, size=(10, 5)),
               obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
               var=pd.DataFrame(index=[f"G{i}" for i in range(5)])).write_h5ad(reference_path)
    seen = {}

    def fake_deconvolve(**kwargs):
        seen["ntopics"] = list(kwargs["ntopics_list"])
        pd.DataFrame([[0.5, 0.5]] * 3, index=["spot0", "spot1", "spot2"], columns=["A", "B"]).to_csv(
            Path(kwargs["out_dir"]) / f"{kwargs['out_prefix']}_spot_celltype_frac.txt", sep="\t")

    monkeypatch.setattr("spatial_explorer.core5.deconvolution_adapters._run_stride_deconvolve", fake_deconvolve)
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_STRIDE_NTOPICS", env_value)
    run_stride_deconvolution_adapter(spatial_h5ad=spatial_path, reference_h5ad=reference_path,
                                     out_dir=tmp_path / "stride", max_spots=3, max_reference_cells=8, max_genes=5)
    assert seen["ntopics"] == expected


@pytest.mark.parametrize("resolution, preset, expected", [
    ("spot", None, "full"), ("bin", None, "full"), ("single_cell", None, "doublet"),
    ("bead", None, "doublet"), (None, None, None), ("spot", "doublet", "doublet"),
])
def test_rctd_mode_follows_platform_resolution_unless_set(monkeypatch, tmp_path, resolution, preset, expected):
    """RCTD: 'full' where a spot/bin holds several cells, 'doublet' at single-cell/bead resolution;
    an explicit setting (--benchmark, a user's export) always wins."""
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(X=np.random.default_rng(13).poisson(2, size=(8, 4)).astype(float),
                       obs=pd.DataFrame(index=[f"spot{i}" for i in range(8)]),
                       var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]))
    adata.write_h5ad(h5ad_path)
    ref_path = tmp_path / "reference.h5ad"
    ad.AnnData(X=np.random.default_rng(14).poisson(3, size=(10, 4)).astype(float),
               obs=pd.DataFrame({"celltype_subset": ["A"] * 5 + ["B"] * 5}, index=[f"cell{i}" for i in range(10)]),
               var=pd.DataFrame(index=["G1", "G2", "G3", "G4"])).write_h5ad(ref_path)
    seen = {}

    def fake_rctd(**kwargs):
        import os
        seen["mode"] = os.environ.get("SPATIAL_EXPLORER_DECONV_RCTD_DOUBLET_MODE")
        out_dir = kwargs["out_dir"]; out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "deconvolution_result.v1.csv"
        pd.DataFrame([[0.6, 0.4], [0.1, 0.9]], index=["spot0", "spot1"], columns=["A", "B"]).to_csv(csv_path)
        result = out_dir / "deconvolution_result.v1.json"
        result.write_text(json.dumps({"schema_version": "deconvolution_result.v1", "tool": "rctd", "mode": "x",
                                      "matrix_orientation": "spots_by_cell_types", "n_reference_items": 2,
                                      "n_spots": 2, "n_cell_types": 2, "cell_type_names": ["A", "B"],
                                      "n_genes": 4, "output_csv": str(csv_path), "warnings": []}), encoding="utf-8")
        return result

    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters
    monkeypatch.setattr(deconv_adapters, "run_rctd_deconvolution_adapter", fake_rctd)
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref_path))
    monkeypatch.delenv("SPATIAL_EXPLORER_DECONV_RCTD_DOUBLET_MODE", raising=False)
    if preset:
        monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_RCTD_DOUBLET_MODE", preset)
    code = AnalystAgent._direct_deconvolution_template(["rctd"], resolution_category=resolution)
    exec(compile(code, "<deconv_template>", "exec"), {"adata": adata, "ADATA_PATH": str(h5ad_path)})
    assert seen["mode"] == expected
