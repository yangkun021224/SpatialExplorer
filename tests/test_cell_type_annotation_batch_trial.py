import json
from pathlib import Path
import subprocess

from spatial_explorer.core5.cell_type_trial import run_cell_type_annotation_batch


def _write_manifest(path: Path) -> Path:
    manifest = {
        "schema_version": "cell_type_annotation_trial_manifest.v1",
        "trials": [
            {
                "trial_id": "trial_a",
                "dataset": "DatasetA",
                "reference_h5ad": "/tmp/reference.h5ad",
                "spatial_h5ad": "/tmp/spatial_sample.h5ad",
                "truth_column": "celltype",
                "available_now_tools": ["celltypist"],
            }
        ],
    }
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_cell_type_batch_dry_run_records_planned_runs(tmp_path):
    manifest_path = _write_manifest(tmp_path / "manifest.json")

    summary_path = run_cell_type_annotation_batch(
        manifest_path=manifest_path,
        out_dir=tmp_path / "out",
        tools=["celltypist", "missing_tool"],
        max_genes=50,
        max_reference_cells=100,
        dry_run=True,
    )

    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "cell_type_annotation_batch_trial.v1"
    assert payload["run_count"] == 2
    by_tool = {run["tool"]: run for run in payload["runs"]}
    assert by_tool["celltypist"]["status"] == "planned"
    assert by_tool["missing_tool"]["status"] == "skipped_unavailable"
    assert "--max-genes" in by_tool["celltypist"]["command"]


def test_cell_type_batch_records_timeout(monkeypatch, tmp_path):
    manifest_path = _write_manifest(tmp_path / "manifest.json")

    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=1, output="out", stderr="err")

    monkeypatch.setattr(subprocess, "run", fake_run)
    summary_path = run_cell_type_annotation_batch(
        manifest_path=manifest_path,
        out_dir=tmp_path / "out",
        tools=["celltypist"],
        per_run_timeout_seconds=1,
    )

    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    assert payload["timeout_count"] == 1
    assert payload["runs"][0]["status"] == "timeout"


def test_cell_type_batch_records_lowercase_metrics(monkeypatch, tmp_path):
    manifest_path = _write_manifest(tmp_path / "manifest.json")

    def fake_run(command, **kwargs):
        out_dir = Path(command[command.index("--out-dir") + 1])
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "celltypist_cell_type_result.v1.json").write_text("{}", encoding="utf-8")
        (out_dir / "celltypist_cell_type_metrics.v1.json").write_text(
            json.dumps(
                {
                    "accuracy": 0.5,
                    "macro_f1": 0.25,
                    "weighted_f1": 0.45,
                    "n_joined_cells": 10,
                }
            ),
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(command, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    summary_path = run_cell_type_annotation_batch(
        manifest_path=manifest_path,
        out_dir=tmp_path / "out",
        tools=["celltypist"],
    )

    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    assert payload["completed_count"] == 1
    assert payload["runs"][0]["metrics"] == {
        "accuracy": 0.5,
        "macro_f1": 0.25,
        "weighted_f1": 0.45,
        "n_joined_cells": 10,
    }


def test_cell_type_batch_bounded_core6_uses_tool_specific_budgets(tmp_path):
    manifest_path = _write_manifest(tmp_path / "manifest.json")

    summary_path = run_cell_type_annotation_batch(
        manifest_path=manifest_path,
        out_dir=tmp_path / "out",
        tools=["celltypist", "rctd"],
        max_genes=80,
        max_reference_cells=500,
        budget_preset="bounded_core6",
        dry_run=True,
    )

    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    by_tool = {run["tool"]: run for run in payload["runs"]}
    assert by_tool["celltypist"]["budget"]["max_genes"] == 80
    assert by_tool["celltypist"]["budget"]["max_reference_cells"] == 500
    assert by_tool["rctd"]["budget"]["max_genes"] == 2000
    assert by_tool["rctd"]["budget"]["max_reference_cells"] == 5000
    assert by_tool["rctd"]["budget"]["env"]["SPATIAL_EXPLORER_RCTD_MAX_SPATIAL_CELLS"] == "200"
    assert "2000" in by_tool["rctd"]["command"]


def test_cell_type_batch_recommended_v1_uses_evidence_backed_budgets(tmp_path):
    manifest_path = _write_manifest(tmp_path / "manifest.json")

    summary_path = run_cell_type_annotation_batch(
        manifest_path=manifest_path,
        out_dir=tmp_path / "out",
        tools=["stamapper", "scanvi", "tangram", "rctd"],
        max_genes=300,
        max_reference_cells=3000,
        budget_preset="recommended_v1",
        dry_run=True,
    )

    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    by_tool = {run["tool"]: run for run in payload["runs"]}
    assert by_tool["scanvi"]["budget"]["max_genes"] == 300
    assert by_tool["scanvi"]["budget"]["env"]["SPATIAL_EXPLORER_SCANVI_EPOCHS"] == "10"
    assert by_tool["scanvi"]["budget"]["env"]["SPATIAL_EXPLORER_SCANVI_MAX_SPATIAL_CELLS"] == "2000"
    assert by_tool["scanvi"]["budget"]["env"]["SPATIAL_EXPLORER_SCANVI_ACCELERATOR"] == "cpu"
    assert by_tool["tangram"]["budget"]["max_genes"] == 150
    assert by_tool["tangram"]["budget"]["env"]["SPATIAL_EXPLORER_TANGRAM_EPOCHS"] == "50"
    assert by_tool["stamapper"]["budget"]["env"]["SPATIAL_EXPLORER_STAMAPPER_EPOCHS"] == "5"
    assert by_tool["rctd"]["budget"]["max_reference_cells"] == 5000


def test_cell_type_batch_recommended_v1_allows_scanvi_gpu_override(monkeypatch, tmp_path):
    manifest_path = _write_manifest(tmp_path / "manifest.json")
    monkeypatch.setenv("SPATIAL_EXPLORER_SCANVI_ACCELERATOR", "gpu")
    monkeypatch.setenv("SPATIAL_EXPLORER_SCANVI_DEVICES", "1")

    summary_path = run_cell_type_annotation_batch(
        manifest_path=manifest_path,
        out_dir=tmp_path / "out",
        tools=["scanvi"],
        max_genes=300,
        max_reference_cells=3000,
        budget_preset="recommended_v1",
        dry_run=True,
    )

    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    budget_env = payload["runs"][0]["budget"]["env"]
    assert budget_env["SPATIAL_EXPLORER_SCANVI_ACCELERATOR"] == "gpu"
    assert budget_env["SPATIAL_EXPLORER_SCANVI_DEVICES"] == "1"
