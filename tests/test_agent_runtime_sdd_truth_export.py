import json
import subprocess
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.agent_runtime.sdd_truth_export import (
    SDD_TRUTH_EXPORT_SCHEMA_VERSION,
    build_sdd_truth_export_report,
)


SCRIPT = Path("scripts/build_agent_runtime_sdd_truth_export.py")


def _write_h5ad(path: Path, rows: list[dict[str, str]]) -> None:
    obs = pd.DataFrame(rows)
    obs.index = obs.pop("obs_name")
    adata = ad.AnnData(
        X=np.ones((len(obs), 2), dtype=np.float32),
        obs=obs,
        var=pd.DataFrame(index=["g1", "g2"]),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    adata.write_h5ad(path)


def _input_contract(tmp_path: Path) -> Path:
    slice1 = tmp_path / "151507.h5ad"
    slice2 = tmp_path / "151508.h5ad"
    combined = tmp_path / "combined.h5ad"
    _write_h5ad(
        slice1,
        [
            {"obs_name": "s1", "slices": "151507", "original_domain": "L1"},
            {"obs_name": "s2", "slices": "151507", "original_domain": "L2"},
        ],
    )
    _write_h5ad(
        slice2,
        [
            {"obs_name": "s1", "slices": "151508", "original_domain": "L3"},
            {"obs_name": "s3", "slices": "151508", "original_domain": "WM"},
        ],
    )
    _write_h5ad(
        combined,
        [
            {"obs_name": "s1", "slices": "151507", "original_domain": "L1"},
            {"obs_name": "s2", "slices": "151507", "original_domain": "L2"},
            {"obs_name": "s1", "slices": "151508", "original_domain": "L3"},
        ],
    )
    payload = {
        "schema_version": "agent_runtime_sdd_multislice_input_contract.v1",
        "tasks": [
            {
                "leaderboard_id": "sdd_demo_slices",
                "function": "spatial_domain_detection",
                "sample_groups": [
                    {
                        "sample_id": "DLPFC_sample1",
                        "slice_ids": ["151507", "151508"],
                        "original_slices": [
                            {"slice_id": "151507", "path": slice1.as_posix()},
                            {"slice_id": "151508", "path": slice2.as_posix()},
                        ],
                        "combined_h5ad": combined.as_posix(),
                    }
                ],
            },
            {
                "leaderboard_id": "sdd_demo_groups",
                "function": "spatial_domain_detection",
                "sample_groups": [
                    {
                        "sample_id": "DLPFC_sample1",
                        "slice_ids": ["151507", "151508"],
                        "original_slices": [
                            {"slice_id": "151507", "path": slice1.as_posix()},
                            {"slice_id": "151508", "path": slice2.as_posix()},
                        ],
                        "combined_h5ad": combined.as_posix(),
                    }
                ],
            },
        ],
    }
    path = tmp_path / "input_contract.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_sdd_truth_export_writes_slicewise_truth_csv_with_global_spot_ids(tmp_path):
    report = build_sdd_truth_export_report(
        input_contract_path=_input_contract(tmp_path),
        out_dir=tmp_path / "truth",
        repo_root=Path("."),
        leaderboard_ids=["sdd_demo_slices"],
    ).to_dict()

    assert report["schema_version"] == SDD_TRUTH_EXPORT_SCHEMA_VERSION
    assert report["report_status"] == "passed"
    task = report["tasks"][0]
    assert task["leaderboard_id"] == "sdd_demo_slices"
    assert task["export_status"] == "passed"
    assert task["subjob_strategy"] == "slicewise_original_h5ad_jobs"
    assert task["truth_csv"].endswith("sdd_demo_slices_truth.csv")
    assert task["duplicate_spot_id_count"] == 0
    truth = pd.read_csv(task["truth_csv"])
    assert list(truth.columns) == [
        "spot_id",
        "ground_truth",
        "raw_spot_id",
        "subjob_id",
        "sample_id",
        "slice_id",
    ]
    assert truth["spot_id"].tolist() == [
        "DLPFC_sample1::151507::s1",
        "DLPFC_sample1::151507::s2",
        "DLPFC_sample1::151508::s1",
        "DLPFC_sample1::151508::s3",
    ]
    assert truth["ground_truth"].tolist() == ["L1", "L2", "L3", "WM"]
    assert report["executes_tools"] is False
    assert report["would_execute"] is False
    assert report["would_score"] is False


def test_sdd_truth_export_writes_sample_group_truth_csv_with_global_spot_ids(tmp_path):
    report = build_sdd_truth_export_report(
        input_contract_path=_input_contract(tmp_path),
        out_dir=tmp_path / "truth",
        repo_root=Path("."),
        leaderboard_ids=["sdd_demo_groups"],
    ).to_dict()

    task = report["tasks"][0]
    assert task["export_status"] == "passed"
    assert task["subjob_strategy"] == "sample_group_combined_h5ad_jobs"
    truth = pd.read_csv(task["truth_csv"])
    assert truth["spot_id"].tolist() == [
        "DLPFC_sample1::151507::s1",
        "DLPFC_sample1::151507::s2",
        "DLPFC_sample1::151508::s1",
    ]
    assert task["duplicate_spot_id_count"] == 0
    assert task["warnings"] == []


def test_build_agent_runtime_sdd_truth_export_script(tmp_path):
    out_dir = tmp_path / "truth"
    out_json = tmp_path / "truth_report.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--input-contract",
            str(_input_contract(tmp_path)),
            "--out-dir",
            str(out_dir),
            "--out",
            str(out_json),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert "report_status=passed" in result.stdout
    assert payload["schema_version"] == SDD_TRUTH_EXPORT_SCHEMA_VERSION
    assert payload["task_count"] == 2
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
