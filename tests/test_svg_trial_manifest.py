from scripts.build_svg_trial_manifest import (
    METHODS,
    SELECTED_DATASETS,
    build_svg_trial_manifest,
)


def test_svg_trial_manifest_discovers_simulation_archives():
    manifest = build_svg_trial_manifest()

    assert manifest["schema_version"] == "svg_trial_manifest.v1"
    assert manifest["archives"]["simulation_data_zip"]["exists"] is True
    assert manifest["archives"]["snakemake_outputs_tar_gz"]["exists"] is True
    assert "01_10x_Visium_mouse_brain" in manifest["selected_datasets"]


def test_svg_trial_manifest_counts_selected_dataset_h5ads():
    manifest = build_svg_trial_manifest()

    selected = manifest["simulation_datasets"]

    assert set(selected) == set(SELECTED_DATASETS)
    assert all(info["exists"] for info in selected.values())
    assert selected["01_10x_Visium_mouse_brain"]["member"].endswith(
        "01_10x_Visium_mouse_brain.h5ad"
    )


def test_svg_trial_manifest_reports_method_output_availability():
    manifest = build_svg_trial_manifest()
    availability = manifest["benchmark_output_availability"]

    assert set(availability) == set(METHODS)
    assert availability["SPARK-X"]["selected_dataset_csv_count"] >= 1
    assert availability["nnSVG"]["selected_dataset_csv_count"] >= 1
    assert availability["MoranI"]["selected_dataset_csv_count"] >= 1
    assert availability["MoranI"]["selected_dataset_csvs"][0].startswith(
        "02_snakemake_simulate_data/output/MoranI/"
    )
