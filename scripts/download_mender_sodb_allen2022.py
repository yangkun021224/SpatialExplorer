#!/usr/bin/env python3
"""Download the MENDER MERFISH 31-experiment SODB validation dataset."""

from __future__ import annotations

import argparse
import csv
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import requests
from tqdm import tqdm


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = ROOT / "data" / "raw_external" / "mender" / "merfish_frontal_cortex_31"
DEFAULT_MANIFEST = ROOT / "docs" / "validation_audits" / "mender_sodb_allen2022_manifest.csv"
SERVER = "https://gene.ai.tencent.com/SpatialOmics/api/pysodb"
DATASET = "Allen2022Molecular_aging"
EXPECTED_EXPERIMENTS = [
    "MsBrainAgingSpatialDonor_10_0",
    "MsBrainAgingSpatialDonor_10_1",
    "MsBrainAgingSpatialDonor_10_2",
    "MsBrainAgingSpatialDonor_11_0",
    "MsBrainAgingSpatialDonor_11_1",
    "MsBrainAgingSpatialDonor_11_2",
    "MsBrainAgingSpatialDonor_12_0",
    "MsBrainAgingSpatialDonor_12_1",
    "MsBrainAgingSpatialDonor_1_0",
    "MsBrainAgingSpatialDonor_2_0",
    "MsBrainAgingSpatialDonor_2_1",
    "MsBrainAgingSpatialDonor_3_0",
    "MsBrainAgingSpatialDonor_3_1",
    "MsBrainAgingSpatialDonor_4_0",
    "MsBrainAgingSpatialDonor_4_1",
    "MsBrainAgingSpatialDonor_4_2",
    "MsBrainAgingSpatialDonor_5_0",
    "MsBrainAgingSpatialDonor_5_1",
    "MsBrainAgingSpatialDonor_5_2",
    "MsBrainAgingSpatialDonor_6_0",
    "MsBrainAgingSpatialDonor_6_1",
    "MsBrainAgingSpatialDonor_6_2",
    "MsBrainAgingSpatialDonor_7_0",
    "MsBrainAgingSpatialDonor_7_1",
    "MsBrainAgingSpatialDonor_7_2",
    "MsBrainAgingSpatialDonor_8_0",
    "MsBrainAgingSpatialDonor_8_1",
    "MsBrainAgingSpatialDonor_8_2",
    "MsBrainAgingSpatialDonor_9_0",
    "MsBrainAgingSpatialDonor_9_1",
    "MsBrainAgingSpatialDonor_9_2",
]


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def fetch_remote_experiments(timeout: int) -> list[str]:
    response = requests.get(f"{SERVER}/info", timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != 0:
        raise RuntimeError(f"SODB /info returned nonzero code: {payload!r}")
    experiments = [
        row[2]
        for row in payload.get("data", [])
        if len(row) >= 3 and row[1] == DATASET
    ]
    return experiments


def download_url(experiment: str) -> str:
    return f"{SERVER}/download/{DATASET}/{experiment}"


def load_known_sizes(path: Path) -> dict[str, int]:
    if not path.exists():
        return {}
    sizes: dict[str, int] = {}
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            raw_size = row.get("remote_content_length", "")
            if raw_size and raw_size.isdigit():
                sizes[row["experiment"]] = int(raw_size)
    return sizes


def remote_size(url: str, timeout: int, retries: int) -> tuple[int | None, str]:
    last_error = ""
    for attempt in range(1, retries + 1):
        try:
            response = requests.head(url, allow_redirects=True, timeout=timeout)
            status = str(response.status_code)
            size_header = response.headers.get("Content-Length")
            size = int(size_header) if size_header and size_header.isdigit() else None
            return size, status
        except requests.RequestException as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < retries:
                time.sleep(min(2 * attempt, 10))
    return None, f"head_error:{last_error}"


def download_one(url: str, dst: Path, expected_size: int | None, timeout: int) -> str:
    if dst.exists() and expected_size is not None and dst.stat().st_size == expected_size:
        return "present"

    dst.parent.mkdir(parents=True, exist_ok=True)
    part = dst.with_suffix(dst.suffix + ".part")
    existing = part.stat().st_size if part.exists() else 0
    headers = {}
    mode = "wb"
    initial = 0
    if existing > 0 and expected_size is not None and existing < expected_size:
        headers["Range"] = f"bytes={existing}-"
        mode = "ab"
        initial = existing

    with requests.get(url, stream=True, timeout=timeout, headers=headers) as response:
        if response.status_code == 200 and initial:
            part.unlink(missing_ok=True)
            mode = "wb"
            initial = 0
        elif response.status_code not in {200, 206}:
            response.raise_for_status()

        total = expected_size
        with part.open(mode + "") as fh, tqdm(
            total=total,
            initial=initial,
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
            desc=dst.name,
        ) as bar:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                fh.write(chunk)
                bar.update(len(chunk))

    if expected_size is not None and part.stat().st_size != expected_size:
        raise RuntimeError(
            f"Downloaded size mismatch for {dst.name}: "
            f"{part.stat().st_size} != {expected_size}"
        )
    shutil.move(str(part), str(dst))
    return "downloaded"


def validate_h5ad(path: Path) -> dict[str, Any]:
    import scanpy as sc

    adata = sc.read_h5ad(path, backed="r")
    obs_columns = list(adata.obs.columns)
    var_columns = list(adata.var.columns)
    obsm_keys = list(adata.obsm.keys())
    shape = f"{adata.n_obs} x {adata.n_vars}"
    gt_columns = [c for c in ["tissue", "clust_annot", "age", "slice"] if c in adata.obs]
    label_counts = []
    for column in gt_columns:
        try:
            label_counts.append(f"{column}:{adata.obs[column].nunique(dropna=False)}")
        except Exception:
            label_counts.append(f"{column}:unknown")
    adata.file.close()
    return {
        "shape": shape,
        "obs_columns_preview": ";".join(obs_columns[:12]),
        "var_columns_preview": ";".join(var_columns[:8]),
        "obsm_keys": ";".join(obsm_keys),
        "label_counts": ";".join(label_counts),
    }


def write_manifest(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--head-timeout", type=int, default=30)
    parser.add_argument("--head-retries", type=int, default=3)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()

    remote = fetch_remote_experiments(args.timeout)
    if remote != EXPECTED_EXPERIMENTS:
        missing = sorted(set(EXPECTED_EXPERIMENTS) - set(remote))
        extra = sorted(set(remote) - set(EXPECTED_EXPERIMENTS))
        raise RuntimeError(f"Unexpected SODB experiment list. missing={missing}; extra={extra}")

    known_sizes = load_known_sizes(args.manifest)
    rows: list[dict[str, Any]] = []
    for experiment in EXPECTED_EXPERIMENTS:
        url = download_url(experiment)
        dst = args.out_dir / f"{experiment}.h5ad"
        expected_size, head_status = remote_size(url, args.head_timeout, args.head_retries)
        if expected_size is None:
            expected_size = known_sizes.get(experiment)
        local_size = dst.stat().st_size if dst.exists() else 0
        action = "dry_run"
        error = ""
        validation: dict[str, Any] = {
            "shape": "",
            "obs_columns_preview": "",
            "var_columns_preview": "",
            "obsm_keys": "",
            "label_counts": "",
        }
        try:
            if not args.dry_run:
                action = download_one(url, dst, expected_size, args.timeout)
                local_size = dst.stat().st_size if dst.exists() else 0
            if args.validate and dst.exists():
                validation = validate_h5ad(dst)
        except Exception as exc:
            action = "error"
            error = f"{type(exc).__name__}: {exc}"
        rows.append(
            {
                "dataset": DATASET,
                "experiment": experiment,
                "download_url": url,
                "local_path": rel(dst),
                "local_status": "present" if dst.exists() else "missing",
                "action": action,
                "remote_head_status": head_status,
                "remote_content_length": expected_size or "",
                "local_size": local_size,
                "error": error,
                **validation,
            }
        )
        write_manifest(args.manifest, rows)
        if error:
            print(f"{experiment}: {error}", file=sys.stderr)

    errors = [row for row in rows if row["error"]]
    print(f"Wrote {rel(args.manifest)}")
    print(f"Experiments: {len(rows)}")
    print(f"Present: {sum(row['local_status'] == 'present' for row in rows)}")
    print(f"Errors: {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
