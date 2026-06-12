from pathlib import Path
import json
import subprocess

import pandas as pd

from spatial_explorer.agent_runtime.cci_input_preparation import (
    build_cci_input_preparation_report,
    prepare_cci_csv_to_h5ad,
)


def test_cci_input_preparation_report_probes_csv_schema_without_conversion():
    report = build_cci_input_preparation_report(
        [
            Path("data/datasets/Cell_Communication/data/DLPFC_151507_exprsn_df.csv"),
            Path("data/datasets/Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv"),
        ],
        sample_rows=3,
    ).to_dict()

    assert report["schema_version"] == "agent_runtime_cci_input_preparation_report.v1"
    assert report["executes_tools"] is False
    assert report["would_execute"] is False
    assert report["would_convert"] is False
    assert report["csv_count"] == 2
    assert report["convertible_count"] == 2


def test_cci_input_preparation_identifies_coordinate_and_metadata_columns():
    report = build_cci_input_preparation_report(
        [
            Path("data/datasets/Cell_Communication/data/DLPFC_151507_exprsn_df.csv"),
            Path("data/datasets/Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv"),
        ],
        sample_rows=3,
    ).to_dict()
    by_name = {Path(item["csv_path"]).name: item for item in report["csv_files"]}

    dlpfc = by_name["DLPFC_151507_exprsn_df.csv"]
    assert dlpfc["x_column"] == "x"
    assert dlpfc["y_column"] == "y"
    assert dlpfc["cell_id_column"] == "cell"
    assert dlpfc["cell_type_column"] == "cell_type"
    assert dlpfc["expression_column_count"] > 30000
    assert dlpfc["recommended_h5ad_path"].endswith("DLPFC_151507_exprsn_df.h5ad")

    mosta = by_name["E10.5_E2S1.MOSTA_exprsn_df.csv"]
    assert mosta["x_column"] == "x"
    assert mosta["y_column"] == "y"
    assert mosta["cell_id_column"] == "cell"
    assert mosta["cell_type_column"] == "cell_type"
    assert mosta["expression_column_count"] > 20000
    assert mosta["recommended_h5ad_path"].endswith("E10.5_E2S1.MOSTA_exprsn_df.h5ad")


def test_cci_input_preparation_report_script_defaults_to_all_dlpfc_s36b_slices(tmp_path):
    out = tmp_path / "cci_input_preparation_report.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_agent_runtime_cci_input_preparation_report.py",
            "--out",
            out.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    paths = [Path(item["csv_path"]).name for item in payload["csv_files"]]
    assert "csvs=5" in result.stdout
    assert payload["csv_count"] == 5
    assert payload["convertible_count"] == 5
    assert paths[:4] == [
        "DLPFC_151507_exprsn_df.csv",
        "DLPFC_151508_exprsn_df.csv",
        "DLPFC_151509_exprsn_df.csv",
        "DLPFC_151510_exprsn_df.csv",
    ]
    assert paths[-1] == "E10.5_E2S1.MOSTA_exprsn_df.csv"


def test_prepare_cci_csv_to_h5ad_converts_expression_schema(tmp_path):
    csv_path = tmp_path / "tiny_cci.csv"
    pd.DataFrame(
        {
            "Unnamed: 0": ["spot_a", "spot_b"],
            "x": [1.0, 2.0],
            "y": [3.0, 4.0],
            "cell_type": ["Layer1", "Layer2"],
            "cell": ["spot_a", "spot_b"],
            "GeneA": [5, 0],
            "GeneB": [0, 7],
        }
    ).to_csv(csv_path, index=False)
    out_h5ad = tmp_path / "tiny_cci.h5ad"

    result = prepare_cci_csv_to_h5ad(csv_path, out_h5ad).to_dict()

    assert result["schema_version"] == "agent_runtime_cci_prepared_h5ad.v1"
    assert result["status"] == "prepared"
    assert result["out_h5ad"] == out_h5ad.as_posix()
    assert result["n_obs"] == 2
    assert result["n_vars"] == 2
    assert result["executes_tools"] is False

    import anndata as ad

    adata = ad.read_h5ad(out_h5ad)
    assert list(adata.obs_names) == ["spot_a", "spot_b"]
    assert list(adata.var_names) == ["GeneA", "GeneB"]
    assert list(adata.obs["cell_type"]) == ["Layer1", "Layer2"]
    assert "spatial" in adata.obsm
    assert adata.obsm["spatial"].shape == (2, 2)
