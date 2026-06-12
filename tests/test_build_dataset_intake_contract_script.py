from __future__ import annotations

import json
import subprocess

import anndata as ad
import numpy as np
import pandas as pd


def test_build_dataset_intake_contract_script_writes_contract_and_steps(tmp_path):
    h5ad = tmp_path / "input.h5ad"
    reference = tmp_path / "reference.h5ad"
    cci_csv = tmp_path / "cci.csv"
    tf_list = tmp_path / "tfs.txt"
    out_json = tmp_path / "intake.json"
    steps_json = tmp_path / "steps.json"

    adata = ad.AnnData(
        X=np.ones((80, 60)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(80)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(60)]),
        obsm={"spatial": np.column_stack([np.arange(80), np.arange(80)])},
    )
    adata.write_h5ad(h5ad)
    adata[:20, :].write_h5ad(reference)
    cci_csv.write_text("gene,spot0\nTGFB1,1\nTGFBR1,2\n", encoding="utf-8")
    tf_list.write_text("G1\nG2\n", encoding="utf-8")

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_dataset_intake_contract.py",
            "--h5ad",
            h5ad.as_posix(),
            "--dataset-name",
            "script_unit",
            "--reference-h5ad",
            reference.as_posix(),
            "--cci-expression-csv",
            cci_csv.as_posix(),
            "--tf-list",
            tf_list.as_posix(),
            "--out-json",
            out_json.as_posix(),
            "--steps-json",
            steps_json.as_posix(),
            "--skip-moran",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    steps = json.loads(steps_json.read_text(encoding="utf-8"))
    assert "dataset_intake_contract.v1" in completed.stdout
    assert payload["schema_version"] == "dataset_intake_contract.v1"
    assert payload["functions"]["deconvolution"]["status"] == "ready"
    assert payload["functions"]["cell_communication"]["route"] == "lr_coexpression_adapter"
    assert [step["skill_category"] for step in steps] == payload["recommended_order"]
