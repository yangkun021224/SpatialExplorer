from __future__ import annotations

import json
import subprocess
from pathlib import Path


SCRIPT = Path("scripts/build_agent_runtime_core8_pipeline_blueprint.py")


def test_build_agent_runtime_core8_pipeline_blueprint_script(tmp_path: Path):
    out = tmp_path / "core8_pipeline_blueprint.v1.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--out",
            str(out),
            "--top-n",
            "3",
            "--with-reference",
            "--with-lr-resource",
            "--with-pathway-gmt",
            "--with-tf-list",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "functions=8" in result.stdout
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_runtime_core8_pipeline_blueprint.v1"
    assert payload["function_count"] == 8
    assert payload["status_counts"] == {"ready": 8}
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["functions"]["gene_regulatory_network"]["status"] == "ready"


def test_build_agent_runtime_core8_pipeline_blueprint_accepts_profile_json(tmp_path: Path):
    profile = tmp_path / "profile.json"
    profile.write_text(
        json.dumps(
            {
                "dataset_name": "profile_json_unit",
                "n_obs": 120,
                "n_vars": 500,
                "zero_ratio": 0.8,
                "median_umi": 1000.0,
                "spatial_bbox_width": 0.0,
                "spatial_bbox_height": 0.0,
                "spot_density": 0.0,
                "platform_guess": "unknown",
                "platform_confidence": "low",
                "morans_I_top20_mean": 0.0,
                "morans_I_top20_max": 0.0,
                "morans_I_top20_min": 0.0,
                "morans_I_top5_genes": {},
                "morans_computation_status": "failed_unknown",
                "has_reference_scrna": False,
                "species_guess": "human",
                "species_confidence": "medium",
                "scale_bin": "small",
                "sparsity_bin": "low",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "from_profile.v1.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--profile-json",
            str(profile),
            "--out",
            str(out),
            "--top-n",
            "2",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "functions=8" in result.stdout
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["dataset_name"] == "profile_json_unit"
    assert payload["capabilities"]["spatial_coordinates"] is False
    assert payload["functions"]["spatial_domain_detection"]["status"] == "blocked"
    assert payload["functions"]["spatial_variable_genes"]["status"] == "blocked"
    assert payload["functions"]["cell_communication"]["status"] == "blocked"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
