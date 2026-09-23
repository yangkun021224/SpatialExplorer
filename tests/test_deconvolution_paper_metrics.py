from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.core5.deconvolution_paper_metrics import extract_deconvolution_paper_metrics


def test_extract_deconvolution_paper_metrics_reads_xlsx_baselines():
    metrics = extract_deconvolution_paper_metrics(
        Path("data/functions/deconv/baseline/41467_2023_37168_MOESM6_ESM.xlsx")
    )

    assert metrics["schema_version"] == "deconvolution_paper_metrics.v1"
    assert metrics["figure_3a_seqfish"]["RCTD"]["JSD"] == 0.01
    assert metrics["figure_3a_seqfish"]["SpatialDWLS"]["RMSE"] == 0.18
    assert metrics["figure_3b_merfish"]["STdeconvolve"]["JSD"] == 0.06
    assert metrics["best"]["figure_3a_seqfish_by_jsd"]["method"] == "RCTD"
    assert metrics["best"]["figure_3b_merfish_by_rmse"]["method"] == "STdeconvolve"


def test_deconvolution_paper_metrics_script_writes_json(tmp_path):
    out = tmp_path / "deconv_paper_metrics.json"
    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/extract_deconvolution_paper_metrics.py",
            "--xlsx",
            "data/functions/deconv/baseline/41467_2023_37168_MOESM6_ESM.xlsx",
            "--out-json",
            out.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "figure_3a_methods=" in completed.stdout
    assert payload["schema_version"] == "deconvolution_paper_metrics.v1"
    assert payload["best"]["figure_3a_seqfish_by_jsd"]["value"] == 0.01
