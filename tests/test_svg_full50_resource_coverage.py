import csv
import json
import tarfile
import zipfile

from scripts.audit_svg_full50_resource_coverage import (
    build_svg_full50_resource_coverage,
    write_artifacts,
)


def _write_target_csv(path):
    fieldnames = [
        "schema_version",
        "function",
        "target_id",
        "benchmark",
        "paper_or_source",
        "dataset_scope",
        "dataset_id",
        "metric",
        "direction",
        "best_method",
        "target_value",
        "target_value_text",
        "rank",
        "evidence_tier",
        "comparison_status",
        "source_file",
        "source_table_or_figure",
        "notes",
    ]
    rows = [
        ("d1", "Kendall", "SPARK-X", "0.9", "1"),
        ("d1", "Kendall", "Moran's I", "0.8", "2"),
        ("d1", "auPRC", "SPARK-X", "0.99", "1"),
        ("d2", "Kendall", "SPARK-X", "0.7", "1"),
        ("d2", "Kendall", "Moran's I", "0.6", "2"),
        ("d2", "auPRC", "SPARK-X", "0.95", "1"),
        ("Table S1_method_mean", "mean_Kendall", "SPARK-X", "0.8", "1"),
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for dataset_id, metric, method, value, rank in rows:
            writer.writerow(
                {
                    "schema_version": "core8_paper_targets.v1",
                    "function": "spatial_variable_genes",
                    "target_id": f"{dataset_id}_{metric}_{method}",
                    "benchmark": "SVG test",
                    "paper_or_source": "test",
                    "dataset_scope": "test",
                    "dataset_id": dataset_id,
                    "metric": metric,
                    "direction": "higher",
                    "best_method": method,
                    "target_value": value,
                    "target_value_text": value,
                    "rank": rank,
                    "evidence_tier": "test",
                    "comparison_status": "paper_table_target_per_method_dataset",
                    "source_file": "test.xlsx",
                    "source_table_or_figure": "Table",
                    "notes": "",
                }
            )


def test_svg_full50_resource_coverage_excludes_method_mean_dataset_ids(tmp_path):
    target_csv = tmp_path / "targets.csv"
    simulation_zip = tmp_path / "simulation_data.zip"
    outputs_tar = tmp_path / "outputs.tar.gz"
    _write_target_csv(target_csv)

    with zipfile.ZipFile(simulation_zip, "w") as zf:
        zf.writestr("simulation_data/d1.h5ad", b"d1")
        zf.writestr("simulation_data/d2.h5ad", b"d2")

    csv_path = tmp_path / "d1.csv"
    csv_path.write_text("gene,spatial_var,adjustedPval\ng1,1,0.01\n", encoding="utf-8")
    moran_path = tmp_path / "d1_moran.csv"
    moran_path.write_text("gene,spatial_var,I\ng1,1,0.5\n", encoding="utf-8")
    with tarfile.open(outputs_tar, "w:gz") as tf:
        tf.add(csv_path, arcname="02_snakemake_simulate_data/output/SPARK-X/d1.csv")
        tf.add(csv_path, arcname="02_snakemake_simulate_data/output/SPARK-X/d2.csv")
        tf.add(moran_path, arcname="02_snakemake_simulate_data/output/MoranI/d1.csv")

    payload = build_svg_full50_resource_coverage(
        target_csv=target_csv,
        simulation_zip=simulation_zip,
        snakemake_outputs_tar=outputs_tar,
        selected_datasets=["d1"],
        executed_result_paths=[],
    )

    assert payload["target_table"]["benchmark_dataset_count"] == 2
    assert payload["target_table"]["aggregate_method_mean_id_count"] == 1
    assert payload["summary"]["h5ad_coverage"] == "2/2"
    assert payload["aggregate_mean_leaders"][0]["metric"] == "mean_Kendall"

    method_rows = {row["paper_method"]: row for row in payload["method_coverage"]}
    assert method_rows["Moran's I"]["archive_method"] == "MoranI"
    assert method_rows["Moran's I"]["available_csv_count"] == 1
    assert method_rows["SPARK-X"]["available_csv_count"] == 2

    d1 = next(row for row in payload["dataset_coverage"] if row["dataset_id"] == "d1")
    assert d1["target_leaders"]["Kendall"]["leader_method"] == "SPARK-X"
    assert d1["paper_method_csv_available_count"] == 2


def test_svg_full50_resource_coverage_writes_json_and_flat_csvs(tmp_path):
    target_csv = tmp_path / "targets.csv"
    simulation_zip = tmp_path / "simulation_data.zip"
    outputs_tar = tmp_path / "outputs.tar.gz"
    out_dir = tmp_path / "out"
    _write_target_csv(target_csv)

    with zipfile.ZipFile(simulation_zip, "w") as zf:
        zf.writestr("simulation_data/d1.h5ad", b"d1")
        zf.writestr("simulation_data/d2.h5ad", b"d2")

    csv_path = tmp_path / "d.csv"
    csv_path.write_text("gene,spatial_var,adjustedPval\ng1,1,0.01\n", encoding="utf-8")
    with tarfile.open(outputs_tar, "w:gz") as tf:
        tf.add(csv_path, arcname="02_snakemake_simulate_data/output/SPARK-X/d1.csv")
        tf.add(csv_path, arcname="02_snakemake_simulate_data/output/SPARK-X/d2.csv")

    payload = build_svg_full50_resource_coverage(
        target_csv=target_csv,
        simulation_zip=simulation_zip,
        snakemake_outputs_tar=outputs_tar,
        selected_datasets=["d1"],
        executed_result_paths=[],
    )
    paths = write_artifacts(payload, out_dir=out_dir, doc_out=tmp_path / "doc.md")

    assert (out_dir / "svg_full50_resource_coverage.json").exists()
    assert (out_dir / "svg_full50_dataset_coverage.csv").exists()
    assert (out_dir / "svg_full50_method_coverage.csv").exists()
    assert (tmp_path / "doc.md").exists()
    written = json.loads((out_dir / "svg_full50_resource_coverage.json").read_text(encoding="utf-8"))
    assert written["schema_version"] == "svg_full50_resource_coverage.v1"
    assert paths["dataset_csv"].endswith("svg_full50_dataset_coverage.csv")
