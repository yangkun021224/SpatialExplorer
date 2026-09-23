#!/usr/bin/env python
"""Read-only audit for deconvolution supplementary dataset resources."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import tarfile
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import h5py


SCHEMA_VERSION = "deconvolution_supplement_resource_audit.v1"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SUPPLEMENT_ROOT = ROOT / "data/functions/deconv/raw/supplementary"
DEFAULT_OUT_ROOT = ROOT / "data/derived/_audits/deconvolution_supplement_audit_20260610"
DEFAULT_OUT_JSON = DEFAULT_OUT_ROOT / "deconvolution_supplement_resource_audit.v1.json"
DEFAULT_OUT_MD = DEFAULT_OUT_ROOT / "DECONVOLUTION_SUPPLEMENT_RESOURCE_AUDIT.md"

DRYAD_MERFISH_ZIP = "doi_10_5061_dryad_8t8s248__v20181103.zip"
DRYAD_MERFISH_MEMBER = "Moffitt_and_Bambah-Mukku_et_al_merfish_all_cells.csv"
SPATIALDWLS_ZIP = "spatialDWLS_dataset-main.zip"
SPATIALDWLS_SEQFISH_GT_MEMBER = (
    "spatialDWLS_dataset-main/datasets/simulate_data_seqFISH_plus/"
    "groudtruth_cell_percentage.txt"
)
SEQFISH_LOCATION = Path("seqFISH+/datasets/seqFISH+/Out_rect_locations.csv")
EXPECTED_MERFISH_METADATA = [
    "Cell_ID",
    "Animal_ID",
    "Animal_sex",
    "Behavior",
    "Bregma",
    "Centroid_X",
    "Centroid_Y",
    "Cell_class",
    "Neuron_cluster_ID",
]


def build_audit(root: Path = DEFAULT_SUPPLEMENT_ROOT) -> dict[str, Any]:
    root = Path(root)
    files = sorted(path for path in root.rglob("*") if path.is_file()) if root.exists() else []
    inventory = [_file_inventory_item(root, path) for path in files]
    archive_audits = _audit_archives(root, files)
    h5ad_audits = [_audit_h5ad(root, path) for path in files if path.suffix.lower() == ".h5ad"]
    gzip_audits = [_audit_gzip_table(root, path) for path in files if path.suffix.lower() == ".gz"]

    dryad_zip = root / DRYAD_MERFISH_ZIP
    spatialdwls_zip = root / SPATIALDWLS_ZIP
    seqfish_location = root / SEQFISH_LOCATION

    seqfish_gt = _audit_spatialdwls_seqfish_gt(spatialdwls_zip)
    seqfish_location_audit = _audit_csv_table(seqfish_location)
    merfish_dryad = _audit_dryad_merfish_csv(dryad_zip)
    paper_exact_gate = _paper_exact_merfish_gate(root, archive_audits)

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "root": root.as_posix(),
        "root_exists": root.exists(),
        "total_size_bytes": sum(item["size_bytes"] for item in inventory),
        "file_count": len(files),
        "directory_count": len([path for path in root.rglob("*") if path.is_dir()])
        if root.exists()
        else 0,
        "extension_counts": dict(
            sorted(Counter(item["extension"] for item in inventory).items())
        ),
        "top_level_resources": {
            "dryad_merfish_zip": _resource_presence(root / DRYAD_MERFISH_ZIP),
            "spatialdwls_zip": _resource_presence(root / SPATIALDWLS_ZIP),
            "seqfish_plus_zip": _resource_presence(root / "seqFISH-PLUS-master.zip"),
            "cell2location_zip": _resource_presence(root / "cell2location-master.zip"),
            "gse111672_raw_tar": _resource_presence(root / "GSE111672/GSE111672_RAW.tar"),
        },
        "inventory": inventory,
        "archive_audits": archive_audits,
        "h5ad_audits": h5ad_audits,
        "gzip_table_audits": gzip_audits,
        "seqfish_plus": {
            "status": "spot_level_gt_available"
            if seqfish_gt.get("member_present") and seqfish_location_audit.get("exists")
            else "incomplete",
            "spatialdwls_gt": seqfish_gt,
            "location_csv": seqfish_location_audit,
            "interpretation": (
                "The supplemental spatialDWLS zip contains a 71-spot seqFISH+ "
                "cell-composition truth table, and the local seqFISH+ directory "
                "contains the matching 71-row location table."
            ),
        },
        "merfish": {
            "status": "raw_single_cell_available_reconstruction_required"
            if merfish_dryad.get("exists") and merfish_dryad.get("row_count", 0) > 0
            else "missing_raw_single_cell",
            "dryad_csv": merfish_dryad,
            "paper_exact_gate": paper_exact_gate,
            "interpretation": (
                "The Dryad archive contains raw single-cell MERFISH cells with "
                "Bregma, centroid coordinates, and Cell_class labels. This is "
                "strong source material for reconstructing spot-level composition, "
                "but it is not the paper-exact simMERFISH_20.RDS/gtSpotTopics "
                "artifact required by the current Figure 3B scorer."
            ),
        },
        "resource_interpretation": [
            "Target metric CSV/JSON files under data/targets/deconvolution are paper baseline values only.",
            "Supplement files here are data resources; only seqFISH+ has a directly usable local spot-level GT table today.",
            "MERFISH has raw single-cell material locally, so the blocker should be treated as reconstruction/validation work rather than absent source data.",
            "No formal 10-leaderboard run or benchmark scoring is performed by this audit.",
        ],
    }


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Deconvolution Supplement Resource Audit",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- root: `{payload['root']}`",
        f"- files: `{payload['file_count']}`",
        f"- total_size_bytes: `{payload['total_size_bytes']}`",
        f"- executes_tools: `{payload['executes_tools']}`",
        f"- would_score: `{payload['would_score']}`",
        "",
        "## Summary",
        "",
        f"- seqFISH+ status: `{payload['seqfish_plus']['status']}`",
        f"- MERFISH status: `{payload['merfish']['status']}`",
        f"- MERFISH paper-exact ready: `{payload['merfish']['paper_exact_gate']['ready_for_paper_exact_scoring']}`",
        "",
        "## seqFISH+ Interpretation",
        "",
        payload["seqfish_plus"]["interpretation"],
        "",
        "| resource | value |",
        "|---|---:|",
        f"| spatialDWLS GT present | `{payload['seqfish_plus']['spatialdwls_gt'].get('member_present')}` |",
        f"| spatialDWLS GT rows | `{payload['seqfish_plus']['spatialdwls_gt'].get('row_count')}` |",
        f"| location rows | `{payload['seqfish_plus']['location_csv'].get('row_count')}` |",
        "",
        "## MERFISH 100um Interpretation",
        "",
        payload["merfish"]["interpretation"],
        "",
        "| resource | value |",
        "|---|---:|",
        f"| Dryad CSV rows | `{payload['merfish']['dryad_csv'].get('row_count')}` |",
        f"| Dryad Cell_class count | `{payload['merfish']['dryad_csv'].get('class_count')}` |",
        f"| Bregma slice count | `{payload['merfish']['dryad_csv'].get('bregma_count')}` |",
        f"| 100um Bregma-bin spots | `{payload['merfish']['dryad_csv'].get('bin_summary', {}).get('100', {}).get('spot_count')}` |",
        f"| simMERFISH_20.RDS present | `{payload['merfish']['paper_exact_gate']['simMERFISH_20_RDS_present']}` |",
        f"| gtSpotTopics present | `{payload['merfish']['paper_exact_gate']['gtSpotTopics_present']}` |",
        "",
        "## Top-Level Resources",
        "",
        "| resource | exists | size bytes |",
        "|---|---:|---:|",
    ]
    for name, item in payload["top_level_resources"].items():
        lines.append(f"| `{name}` | `{item['exists']}` | `{item['size_bytes']}` |")

    lines.extend(["", "## File Inventory", "", "| path | size bytes | category |", "|---|---:|---|"])
    for item in payload["inventory"]:
        lines.append(f"| `{item['path']}` | {item['size_bytes']} | `{item['category']}` |")

    lines.extend(["", "## Archive Contents", ""])
    for item in payload["archive_audits"]:
        lines.append(
            f"- `{item['path']}`: entries `{item.get('entry_count')}`, files `{item.get('file_entry_count')}`, dirs `{item.get('dir_entry_count')}`"
        )
        for member in item.get("entries_preview", [])[:20]:
            lines.append(f"  - `{member}`")
        if item.get("entries_omitted", 0):
            lines.append(f"  - ... omitted `{item['entries_omitted']}` entries")

    lines.extend(["", "## H5AD Structures", ""])
    for item in payload["h5ad_audits"]:
        lines.append(
            f"- `{item['path']}`: status `{item['status']}`, X `{item.get('x_shape')}`, obs `{item.get('obs_count')}`, var `{item.get('var_count')}`, obs columns `{item.get('obs_columns_preview')}`"
        )

    lines.extend(["", "## Gzip Table Samples", ""])
    for item in payload["gzip_table_audits"]:
        lines.append(
            f"- `{item['path']}`: status `{item['status']}`, columns `{item.get('column_count')}`, preview `{item.get('columns_preview')}`"
        )

    lines.extend(["", "## Interpretation Rules", ""])
    for note in payload["resource_interpretation"]:
        lines.append(f"- {note}")
    return "\n".join(lines) + "\n"


def _file_inventory_item(root: Path, path: Path) -> dict[str, Any]:
    suffixes = "".join(path.suffixes[-2:]).lower()
    ext = suffixes.lstrip(".") if suffixes in {".tar.gz"} else path.suffix.lower().lstrip(".")
    ext = ext or "<none>"
    return {
        "path": _rel(root, path),
        "size_bytes": path.stat().st_size,
        "extension": ext,
        "category": _category(path),
    }


def _resource_presence(path: Path) -> dict[str, Any]:
    return {
        "path": path.as_posix(),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
    }


def _category(path: Path) -> str:
    name = path.name.lower()
    if name.startswith("._") or "__macosx" in path.as_posix().lower():
        return "appledouble_metadata"
    if path.suffix.lower() == ".h5ad":
        return "h5ad"
    if path.suffix.lower() in {".csv", ".tsv", ".txt"}:
        return "tabular"
    if path.suffix.lower() in {".gz", ".tgz"}:
        return "compressed_table_or_metadata"
    if path.suffix.lower() in {".zip", ".tar"}:
        return "archive"
    if path.suffix.lower() in {".md", ".rtf"}:
        return "documentation"
    return "other"


def _audit_archives(root: Path, files: list[Path]) -> list[dict[str, Any]]:
    rows = []
    for path in files:
        suffix = path.suffix.lower()
        try:
            if suffix == ".zip":
                rows.append(_audit_zip(root, path))
            elif suffix == ".tar" or path.name.lower().endswith(".tar.gz") or suffix == ".tgz":
                rows.append(_audit_tar(root, path))
        except Exception as exc:
            rows.append(
                {
                    "path": _rel(root, path),
                    "status": f"failed:{type(exc).__name__}:{exc}",
                    "entry_count": 0,
                    "file_entry_count": 0,
                    "dir_entry_count": 0,
                    "entries_preview": [],
                    "entries_omitted": 0,
                }
            )
    return rows


def _audit_zip(root: Path, path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(path) as handle:
        infos = handle.infolist()
    entries = [info.filename for info in infos]
    files = [info.filename for info in infos if not info.is_dir()]
    dirs = [info.filename for info in infos if info.is_dir()]
    return {
        "path": _rel(root, path),
        "status": "ok",
        "type": "zip",
        "entry_count": len(entries),
        "file_entry_count": len(files),
        "dir_entry_count": len(dirs),
        "entries": entries,
        "entries_preview": entries[:80],
        "entries_omitted": max(0, len(entries) - 80),
        "key_hits": _archive_key_hits(entries),
    }


def _audit_tar(root: Path, path: Path) -> dict[str, Any]:
    with tarfile.open(path) as handle:
        members = handle.getmembers()
    entries = [member.name for member in members]
    files = [member.name for member in members if member.isfile()]
    dirs = [member.name for member in members if member.isdir()]
    return {
        "path": _rel(root, path),
        "status": "ok",
        "type": "tar",
        "entry_count": len(entries),
        "file_entry_count": len(files),
        "dir_entry_count": len(dirs),
        "entries": entries,
        "entries_preview": entries[:80],
        "entries_omitted": max(0, len(entries) - 80),
        "key_hits": _archive_key_hits(entries),
    }


def _archive_key_hits(entries: list[str]) -> dict[str, list[str]]:
    lowered = [(entry, entry.lower()) for entry in entries]
    keys = {
        "merfish": "merfish",
        "seqfish": "seqfish",
        "ground_truth": "ground",
        "gt_spot_topics": "gtspottopics",
        "sim_merfish_rds": "simmerfish_20.rds",
        "cell_ratio": "out_cell_ratio",
    }
    return {
        key: [entry for entry, lower in lowered if needle in lower][:30]
        for key, needle in keys.items()
    }


def _audit_csv_table(path: Path, *, delimiter: str | None = None) -> dict[str, Any]:
    if not path.exists():
        return {"path": path.as_posix(), "exists": False, "readable": False}
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            sample = handle.read(8192)
            handle.seek(0)
            dialect = csv.Sniffer().sniff(sample) if delimiter is None and sample else None
            reader = csv.reader(handle, dialect=dialect) if dialect else csv.reader(handle, delimiter=delimiter or ",")
            columns = next(reader, [])
            row_count = sum(1 for _ in reader)
        return {
            "path": path.as_posix(),
            "exists": True,
            "readable": True,
            "row_count": row_count,
            "column_count": len(columns),
            "columns": columns,
            "columns_preview": columns[:20],
        }
    except Exception as exc:
        return {
            "path": path.as_posix(),
            "exists": True,
            "readable": False,
            "error": str(exc),
        }


def _audit_spatialdwls_seqfish_gt(zip_path: Path) -> dict[str, Any]:
    if not zip_path.exists():
        return {
            "path": zip_path.as_posix(),
            "exists": False,
            "member": SPATIALDWLS_SEQFISH_GT_MEMBER,
            "member_present": False,
        }
    try:
        with zipfile.ZipFile(zip_path) as handle:
            names = set(handle.namelist())
            if SPATIALDWLS_SEQFISH_GT_MEMBER not in names:
                return {
                    "path": zip_path.as_posix(),
                    "exists": True,
                    "member": SPATIALDWLS_SEQFISH_GT_MEMBER,
                    "member_present": False,
                }
            with handle.open(SPATIALDWLS_SEQFISH_GT_MEMBER) as raw:
                text = (line.decode("utf-8", errors="replace") for line in raw)
                reader = csv.reader(text, delimiter="\t")
                columns = next(reader, [])
                rows = list(reader)
        numeric_columns = columns[1:] if columns else []
        return {
            "path": zip_path.as_posix(),
            "exists": True,
            "member": SPATIALDWLS_SEQFISH_GT_MEMBER,
            "member_present": True,
            "row_count": len(rows),
            "column_count": len(columns),
            "columns": columns,
            "cell_type_columns": numeric_columns,
            "spot_id_preview": [row[0] for row in rows[:5] if row],
        }
    except Exception as exc:
        return {
            "path": zip_path.as_posix(),
            "exists": True,
            "member": SPATIALDWLS_SEQFISH_GT_MEMBER,
            "member_present": False,
            "error": str(exc),
        }


def _audit_dryad_merfish_csv(zip_path: Path) -> dict[str, Any]:
    if not zip_path.exists():
        return {
            "path": zip_path.as_posix(),
            "exists": False,
            "member": DRYAD_MERFISH_MEMBER,
            "member_present": False,
        }
    bins = [20, 50, 100]
    spot_counts: dict[int, Counter[tuple[str, int, int]]] = {bin_size: Counter() for bin_size in bins}
    class_counts: Counter[str] = Counter()
    bregma_counts: Counter[str] = Counter()
    behavior_counts: Counter[str] = Counter()
    sex_counts: Counter[str] = Counter()
    rows = 0
    bad_rows = 0
    columns: list[str] = []
    try:
        with zipfile.ZipFile(zip_path) as handle:
            if DRYAD_MERFISH_MEMBER not in handle.namelist():
                return {
                    "path": zip_path.as_posix(),
                    "exists": True,
                    "member": DRYAD_MERFISH_MEMBER,
                    "member_present": False,
                }
            with handle.open(DRYAD_MERFISH_MEMBER) as raw:
                text = (line.decode("utf-8", errors="replace") for line in raw)
                reader = csv.DictReader(text)
                columns = list(reader.fieldnames or [])
                for row in reader:
                    rows += 1
                    try:
                        bregma = str(row["Bregma"])
                        x = float(row["Centroid_X"])
                        y = float(row["Centroid_Y"])
                        cell_class = str(row["Cell_class"])
                    except Exception:
                        bad_rows += 1
                        continue
                    class_counts[cell_class] += 1
                    bregma_counts[bregma] += 1
                    behavior_counts[str(row.get("Behavior", ""))] += 1
                    sex_counts[str(row.get("Animal_sex", ""))] += 1
                    for bin_size in bins:
                        bx = int(math.floor(x / bin_size) * bin_size)
                        by = int(math.floor(y / bin_size) * bin_size)
                        spot_counts[bin_size][(bregma, bx, by)] += 1
    except Exception as exc:
        return {
            "path": zip_path.as_posix(),
            "exists": True,
            "member": DRYAD_MERFISH_MEMBER,
            "member_present": True,
            "readable": False,
            "error": str(exc),
        }

    return {
        "path": zip_path.as_posix(),
        "exists": True,
        "member": DRYAD_MERFISH_MEMBER,
        "member_present": True,
        "readable": True,
        "row_count": rows,
        "bad_row_count": bad_rows,
        "column_count": len(columns),
        "metadata_columns": columns[:9],
        "gene_column_count": max(0, len(columns) - 9),
        "gene_columns_preview": columns[9:19],
        "metadata_matches_expected": columns[:9] == EXPECTED_MERFISH_METADATA,
        "class_count": len(class_counts),
        "class_counts_top": _counter_top(class_counts, 30),
        "bregma_count": len(bregma_counts),
        "bregma_counts": _counter_top(bregma_counts, 20),
        "behavior_counts": dict(sorted(behavior_counts.items())),
        "sex_counts": dict(sorted(sex_counts.items())),
        "bin_summary": {
            str(bin_size): _spot_counter_summary(counter)
            for bin_size, counter in spot_counts.items()
        },
    }


def _paper_exact_merfish_gate(root: Path, archive_audits: list[dict[str, Any]]) -> dict[str, Any]:
    local_names = {path.name.lower() for path in root.rglob("*") if path.is_file()} if root.exists() else set()
    archive_entries = []
    for audit in archive_audits:
        archive_entries.extend(audit.get("entries_preview", []))
    lower_archive_entries = [entry.lower() for entry in archive_entries]
    has_rds = "simmerfish_20.rds" in local_names or any(
        entry.endswith("simmerfish_20.rds") for entry in lower_archive_entries
    )
    has_gt = any("gtspottopics" in name for name in local_names) or any(
        "gtspottopics" in entry for entry in lower_archive_entries
    )
    return {
        "simMERFISH_20_RDS_present": has_rds,
        "gtSpotTopics_present": has_gt,
        "matching_merfish_prediction_tables_present": False,
        "ready_for_paper_exact_scoring": bool(has_rds and has_gt),
        "status": "blocked_reconstruction_or_original_rds_required",
        "reason": (
            "Paper-exact Figure 3B scoring currently expects the STdeconv "
            "R object with gtSpotTopics and matching MERFISH prediction tables. "
            "The supplement folder has raw Dryad cells but not that exact object."
        ),
    }


def _audit_h5ad(root: Path, path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "path": _rel(root, path),
        "status": "ok",
        "size_bytes": path.stat().st_size,
    }
    try:
        with h5py.File(path, "r") as h5:
            row["top_keys"] = sorted(h5.keys())
            if "X" in h5:
                row["x_shape"] = _hdf5_shape(h5["X"])
            if "obs" in h5:
                keys = sorted(str(key) for key in h5["obs"].keys())
                row["obs_count"] = len(keys)
                row["obs_columns_preview"] = keys[:30]
            if "var" in h5:
                keys = sorted(str(key) for key in h5["var"].keys())
                row["var_count"] = len(keys)
                row["var_columns_preview"] = keys[:30]
            if "obsm" in h5:
                row["obsm_keys"] = sorted(str(key) for key in h5["obsm"].keys())
            if "layers" in h5:
                row["layers"] = sorted(str(key) for key in h5["layers"].keys())
    except Exception as exc:
        row["status"] = f"failed:{type(exc).__name__}:{exc}"
    return row


def _audit_gzip_table(root: Path, path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "path": _rel(root, path),
        "status": "ok",
        "size_bytes": path.stat().st_size,
    }
    try:
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
            first = handle.readline().rstrip("\n")
            second = handle.readline().rstrip("\n")
        delimiter = "\t" if first.count("\t") >= first.count(",") else ","
        columns = first.split(delimiter) if first else []
        row.update(
            {
                "first_line_preview": first[:500],
                "second_line_preview": second[:500],
                "delimiter_guess": "\\t" if delimiter == "\t" else ",",
                "column_count": len(columns),
                "columns_preview": columns[:30],
            }
        )
    except Exception as exc:
        row["status"] = f"failed:{type(exc).__name__}:{exc}"
    return row


def _hdf5_shape(obj: Any) -> list[int] | None:
    shape = getattr(obj, "shape", None)
    if shape:
        return [int(value) for value in shape]
    shape_attr = obj.attrs.get("shape") if hasattr(obj, "attrs") else None
    if shape_attr is not None:
        return [int(value) for value in shape_attr]
    return None


def _spot_counter_summary(counter: Counter[tuple[str, int, int]]) -> dict[str, Any]:
    values = sorted(counter.values())
    if not values:
        return {"spot_count": 0}
    return {
        "spot_count": len(values),
        "cell_count_min": values[0],
        "cell_count_median": values[len(values) // 2],
        "cell_count_max": values[-1],
        "single_cell_spot_count": sum(1 for value in values if value == 1),
    }


def _counter_top(counter: Counter[str], limit: int) -> list[dict[str, Any]]:
    return [{"value": key, "count": int(value)} for key, value in counter.most_common(limit)]


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_SUPPLEMENT_ROOT)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    payload = build_audit(args.root)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(render_markdown(payload), encoding="utf-8")
    print(f"wrote {args.out_json}")
    print(f"wrote {args.out_md}")
    print(
        "status=audited files={files} seqfish={seqfish} merfish={merfish}".format(
            files=payload["file_count"],
            seqfish=payload["seqfish_plus"]["status"],
            merfish=payload["merfish"]["status"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
