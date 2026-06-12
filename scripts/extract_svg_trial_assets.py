#!/usr/bin/env python3
"""Extract bounded SVG trial assets from benchmark archives."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_svg_trial_manifest import (
    METHODS,
    SELECTED_DATASETS,
    SIMULATION_ZIP,
    SNAKEMAKE_OUTPUTS_TAR,
)


DEFAULT_OUT_ROOT = ROOT / "data" / "derived" / "svg_trial_assets"
MANIFEST_NAME = "svg_trial_asset_manifest.json"


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _copy_stream_to_path(source, destination: Path) -> int:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as handle:
        shutil.copyfileobj(source, handle)
    return destination.stat().st_size


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def extract_svg_trial_assets(
    *,
    out_root: Path = DEFAULT_OUT_ROOT,
    datasets: list[str] | None = None,
    methods: list[str] | None = None,
    simulation_zip: Path = SIMULATION_ZIP,
    snakemake_outputs_tar: Path = SNAKEMAKE_OUTPUTS_TAR,
) -> Path:
    """Extract selected simulation h5ads and replay CSVs into a bounded asset dir."""
    selected_datasets = list(datasets or SELECTED_DATASETS)
    selected_methods = list(methods or METHODS)
    assets: list[dict[str, Any]] = []
    warnings: list[str] = []

    out_root.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(simulation_zip) as zf:
        zip_infos = {info.filename: info for info in zf.infolist() if not info.is_dir()}
        for dataset in selected_datasets:
            member = f"simulation_data/{dataset}.h5ad"
            destination = out_root / "simulation_data" / f"{dataset}.h5ad"
            info = zip_infos.get(member)
            if info is None:
                warnings.append(f"missing simulation h5ad member: {member}")
                continue
            with zf.open(info, "r") as source:
                size_bytes = _copy_stream_to_path(source, destination)
            assets.append(
                {
                    "kind": "simulation_h5ad",
                    "dataset": dataset,
                    "method": None,
                    "source_archive": _rel(simulation_zip),
                    "member": member,
                    "path": _rel(destination),
                    "size_bytes": size_bytes,
                    "archive_size_bytes": int(info.file_size),
                }
            )

    with tarfile.open(snakemake_outputs_tar, "r:gz") as tf:
        tar_members = {member.name: member for member in tf.getmembers() if member.isfile()}
        for method in selected_methods:
            for dataset in selected_datasets:
                member_name = f"02_snakemake_simulate_data/output/{method}/{dataset}.csv"
                destination = out_root / "benchmark_outputs" / method / f"{dataset}.csv"
                member = tar_members.get(member_name)
                if member is None:
                    warnings.append(f"missing benchmark output CSV member: {member_name}")
                    continue
                source = tf.extractfile(member)
                if source is None:
                    warnings.append(f"unreadable benchmark output CSV member: {member_name}")
                    continue
                with source:
                    size_bytes = _copy_stream_to_path(source, destination)
                assets.append(
                    {
                        "kind": "benchmark_output_csv",
                        "dataset": dataset,
                        "method": method,
                        "source_archive": _rel(snakemake_outputs_tar),
                        "member": member_name,
                        "path": _rel(destination),
                        "size_bytes": size_bytes,
                        "archive_size_bytes": int(member.size),
                    }
                )

    payload = {
        "schema_version": "svg_trial_asset_manifest.v1",
        "out_root": _rel(out_root),
        "datasets": selected_datasets,
        "methods": selected_methods,
        "assets": assets,
        "summary": {
            "requested_datasets": len(selected_datasets),
            "requested_methods": len(selected_methods),
            "extracted_h5ads": sum(1 for asset in assets if asset["kind"] == "simulation_h5ad"),
            "extracted_benchmark_csvs": sum(
                1 for asset in assets if asset["kind"] == "benchmark_output_csv"
            ),
            "total_size_bytes": sum(int(asset["size_bytes"]) for asset in assets),
        },
        "warnings": warnings,
    }
    return _write_json(out_root / MANIFEST_NAME, payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument("--datasets", nargs="+", default=SELECTED_DATASETS)
    parser.add_argument("--methods", nargs="+", default=METHODS)
    args = parser.parse_args()

    manifest_path = extract_svg_trial_assets(
        out_root=args.out_root,
        datasets=args.datasets,
        methods=args.methods,
    )
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    summary = payload["summary"]
    print(f"Wrote {_rel(manifest_path)}")
    print(
        "extracted_h5ads={extracted_h5ads} extracted_benchmark_csvs={extracted_benchmark_csvs} "
        "warnings={warnings}".format(
            extracted_h5ads=summary["extracted_h5ads"],
            extracted_benchmark_csvs=summary["extracted_benchmark_csvs"],
            warnings=len(payload["warnings"]),
        )
    )


if __name__ == "__main__":
    main()
