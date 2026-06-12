import json
import tarfile
import zipfile
from pathlib import Path

from scripts.build_svg_trial_manifest import METHODS, SELECTED_DATASETS
from scripts.extract_svg_trial_assets import extract_svg_trial_assets


def test_extract_svg_trial_assets_extracts_only_requested_members(tmp_path):
    simulation_zip = tmp_path / "simulation_data.zip"
    outputs_tar = tmp_path / "outputs.tar.gz"
    out_root = tmp_path / "assets"

    with zipfile.ZipFile(simulation_zip, "w") as zf:
        zf.writestr("simulation_data/keep.h5ad", b"keep-h5ad")
        zf.writestr("simulation_data/skip.h5ad", b"skip-h5ad")

    keep_csv = tmp_path / "keep.csv"
    skip_csv = tmp_path / "skip.csv"
    keep_csv.write_text("gene,spatial_var,I\ng1,1,0.9\n", encoding="utf-8")
    skip_csv.write_text("gene,spatial_var,I\ng1,0,0.1\n", encoding="utf-8")
    with tarfile.open(outputs_tar, "w:gz") as tf:
        tf.add(keep_csv, arcname="02_snakemake_simulate_data/output/MoranI/keep.csv")
        tf.add(skip_csv, arcname="02_snakemake_simulate_data/output/MoranI/skip.csv")

    manifest_path = extract_svg_trial_assets(
        out_root=out_root,
        datasets=["keep"],
        methods=["MoranI"],
        simulation_zip=simulation_zip,
        snakemake_outputs_tar=outputs_tar,
    )

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "svg_trial_asset_manifest.v1"
    assert (out_root / "simulation_data" / "keep.h5ad").exists()
    assert not (out_root / "simulation_data" / "skip.h5ad").exists()
    assert (out_root / "benchmark_outputs" / "MoranI" / "keep.csv").exists()
    assert not (out_root / "benchmark_outputs" / "MoranI" / "skip.csv").exists()
    assert payload["summary"]["extracted_h5ads"] == 1
    assert payload["summary"]["extracted_benchmark_csvs"] == 1


def test_extract_svg_trial_assets_records_source_member_path_and_size(tmp_path):
    simulation_zip = tmp_path / "simulation_data.zip"
    outputs_tar = tmp_path / "outputs.tar.gz"
    out_root = tmp_path / "assets"

    with zipfile.ZipFile(simulation_zip, "w") as zf:
        zf.writestr("simulation_data/keep.h5ad", b"12345")

    keep_csv = tmp_path / "keep.csv"
    keep_csv.write_text("gene,spatial_var,I\ng1,1,0.9\n", encoding="utf-8")
    with tarfile.open(outputs_tar, "w:gz") as tf:
        tf.add(keep_csv, arcname="02_snakemake_simulate_data/output/MoranI/keep.csv")

    manifest_path = extract_svg_trial_assets(
        out_root=out_root,
        datasets=["keep"],
        methods=["MoranI"],
        simulation_zip=simulation_zip,
        snakemake_outputs_tar=outputs_tar,
    )

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    first_asset = payload["assets"][0]
    assert first_asset["source_archive"].endswith("simulation_data.zip")
    assert first_asset["member"] == "simulation_data/keep.h5ad"
    assert first_asset["path"].endswith("simulation_data/keep.h5ad")
    assert first_asset["size_bytes"] == 5


def test_default_svg_trial_selection_is_bounded():
    assert len(SELECTED_DATASETS) == 5
    assert len(METHODS) == 14
