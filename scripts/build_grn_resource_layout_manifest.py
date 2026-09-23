#!/usr/bin/env python3
"""Build a GRN resource-layout manifest for Docker and test reproducibility.

This script is intentionally non-destructive. It does not download, move, or
delete resources. It records the current canonical paths used by the codebase
so Docker configuration and future cleanup can be done without breaking Agent
contracts.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_JSON = ROOT / "docs/grn_resource_layout_manifest.v1.json"
DEFAULT_OUT_MD = ROOT / "docs/GRN_RESOURCE_LAYOUT.md"

GRN_DATASET_DIR = ROOT / "data/functions/grn"
GRN_SOURCE_ARCHIVE_DIR = GRN_DATASET_DIR / "tools" / "source_archives"
GRN_RUNTIME_RESOURCE_DIR = GRN_DATASET_DIR / "tools" / "runtime_resources"
GRN_TEST_INPUT_DIR = GRN_DATASET_DIR / "raw" / "test_inputs"
GRN_DATASET_DOCS_DIR = GRN_DATASET_DIR / "paper"
GRN_DERIVED_SOURCE_DIR = ROOT / "vendor/core5_tools/GRN"
GRN_OUTPUT_PREFIX = ROOT / "outputs"

SCENICPLUS_RANKINGS = (
    GRN_RUNTIME_RESOURCE_DIR
    / "scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather"
)

SOURCE_ARCHIVES = [
    ("arboreto_grnboost2", "arboreto-master.zip", "arboreto-master/arboreto-master"),
    ("pyscenic_grnboost2", "pySCENIC-master.zip", "pySCENIC-master/pySCENIC-master"),
    ("genie3", "GENIE3-master.zip", "GENIE3-master/GENIE3-master"),
    ("celloracle", "CellOracle-master.zip", "CellOracle-master/CellOracle-master"),
    ("scing", "SCING-main.zip", "SCING-main/SCING-main"),
    ("dictys", "dictys-master.zip", "dictys-master/dictys-master"),
    ("scripro", "SCRIPro-main.zip", "SCRIPro-main/SCRIPro-main"),
    ("scenicplus", "scenicplus-main.zip", "scenicplus-main/scenicplus-main"),
]

RUNTIME_RESOURCES = [
    (
        "scripro",
        "hg38_scripro.h5",
        "SCRIPro_references/hg38_scripro.h5",
        "about 11.28 GB; required for human SCRIPro/LISA runs",
        True,
        "scripro_references",
    ),
    (
        "scripro",
        "mm10_scripro.h5",
        "SCRIPro_references/mm10_scripro.h5",
        "about 7.07 GB; required for mouse SCRIPro/LISA runs",
        True,
        "scripro_references",
    ),
    (
        "scripro",
        "TF_target_RP.h5",
        "SCRIPro_references/TF_target_RP.h5",
        "about 67 MB; required by SCRIPro reference installation",
        True,
        "scripro_references",
    ),
    (
        "scenicplus",
        "cbust",
        "scenicplus_resources/programs/cbust",
        "about 3.1 MB; cisTarget helper binary",
        True,
        "scenicplus_resources",
    ),
    (
        "scenicplus",
        "v10nr_clust_public.zip",
        "scenicplus_resources/aertslab_motif_collection/v10nr_clust_public.zip",
        "about 89 MB; motif collection archive",
        True,
        "scenicplus_resources",
    ),
    (
        "scenicplus",
        "hg38_screen_v10_clust.regions_vs_motifs.scores.feather",
        "scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.scores.feather",
        "about 13.88 GB; hg38 region-based scores database",
        True,
        "scenicplus_resources",
    ),
    (
        "scenicplus",
        "hg38_screen_v10_clust.regions_vs_motifs.rankings.feather",
        "scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather",
        "33-35 GB; hg38 region-based rankings database required for retained bounded SCENIC+ execution",
        True,
        "scenicplus_resources",
    ),
]

TEST_INPUTS = [
    (
        "dictys",
        "inference-test.tar.xz",
        "dictys_inputs/inference-test.tar.xz",
        "official Dictys tutorial inference-test tarball",
        True,
        "dictys_inputs",
    ),
    (
        "dictys",
        "inference-test",
        "dictys_inputs/inference-test",
        "extracted Dictys tutorial inference-test directory",
        True,
        "dictys_inputs",
    ),
    (
        "scenicplus",
        "human_brain_3k_atac_fragments",
        "scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz",
        "10x human brain 3k ATAC fragments",
        True,
        "scenicplus_inputs",
    ),
    (
        "scenicplus",
        "human_brain_3k_atac_fragments_index",
        "scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz.tbi",
        "tabix index for 10x ATAC fragments",
        True,
        "scenicplus_inputs",
    ),
    (
        "scenicplus",
        "human_brain_3k_filtered_feature_bc_matrix",
        "scenicplus_inputs/human_brain_3k/filtered_feature_bc_matrix.tar.gz",
        "10x human brain 3k filtered feature matrix tarball",
        True,
        "scenicplus_inputs",
    ),
    (
        "scenicplus",
        "human_cerebellum_cell_annotations",
        "scenicplus_inputs/human_brain_3k/cell_data_human_cerebellum.tsv",
        "Aerts lab tutorial cell annotations",
        True,
        "scenicplus_inputs",
    ),
]

RETAINED_GRN_CONTRACTS = [
    ("arboreto_grnboost2", "outputs/grn_agent_lightcheck_20260607_arboreto_fresh2/agent_function_result_contract.v1.json"),
    ("pyscenic_grnboost2", "outputs/grn_agent_lightcheck_20260607_pyscenic_fresh2/agent_function_result_contract.v1.json"),
    ("genie3", "outputs/grn_agent_lightcheck_20260607_genie3_fresh2/agent_function_result_contract.v1.json"),
    ("celloracle", "outputs/grn_agent_lightcheck_20260607_celloracle_fresh3/agent_function_result_contract.v1.json"),
    ("scing", "outputs/grn_agent_lightcheck_20260607_scing_fresh2/agent_function_result_contract.v1.json"),
    ("dictys", "outputs/grn_agent_lightcheck_20260607_dictys_fresh_executable_osmfish2/agent_function_result_contract.v1.json"),
    ("scripro", "outputs/grn_agent_lightcheck_20260607_scripro_fresh_executable/agent_function_result_contract.v1.json"),
    ("scenicplus", "outputs/grn_agent_lightcheck_20260607_scenicplus_fresh_executable/agent_function_result_contract.v1.json"),
]

HISTORICAL_BLOCKED_GRN_CONTRACTS = [
    ("scenicplus", "outputs/grn_agent_lightcheck_20260607_scenicplus/agent_function_result_contract.v1.json"),
]

DOCKER_MOUNTS = [
    {
        "group": "scripro_references",
        "host_path": "data/functions/grn/tools/runtime_resources/SCRIPro_references",
        "container_path": "/opt/spatialexplorer/resources/grn/scripro_references",
        "mode": "ro",
        "reason": "large SCRIPro/LISA reference h5 files; mount, do not bake into image",
    },
    {
        "group": "dictys_inputs",
        "host_path": "data/functions/grn/raw/test_inputs/dictys_inputs",
        "container_path": "/opt/spatialexplorer/resources/grn/dictys_inputs",
        "mode": "ro",
        "reason": "official Dictys tutorial/input bundle used by bounded and future chromatin-aware routes",
    },
    {
        "group": "scenicplus_inputs",
        "host_path": "data/functions/grn/raw/test_inputs/scenicplus_inputs",
        "container_path": "/opt/spatialexplorer/resources/grn/scenicplus_inputs",
        "mode": "ro",
        "reason": "10x multiome input files for SCENIC+ validation",
    },
    {
        "group": "scenicplus_resources",
        "host_path": "data/functions/grn/tools/runtime_resources/scenicplus_resources",
        "container_path": "/opt/spatialexplorer/resources/grn/scenicplus_resources",
        "mode": "ro",
        "reason": "large cisTarget feather databases and motif resources; mount, do not bake into image",
    },
    {
        "group": "grn_contract_outputs",
        "host_path": "outputs",
        "container_path": "/opt/spatialexplorer/outputs",
        "mode": "rw",
        "reason": "retained Agent contracts and future Docker-generated contract outputs",
    },
]

COMPATIBILITY_ALIASES = [
    ("data/functions/grn/tools/runtime_resources/SCRIPro_references", "runtime_resources/SCRIPro_references"),
    ("data/functions/grn/tools/runtime_resources/scenicplus_resources", "runtime_resources/scenicplus_resources"),
    ("data/functions/grn/raw/test_inputs/dictys_inputs", "test_inputs/dictys_inputs"),
    ("data/functions/grn/raw/test_inputs/scenicplus_inputs", "test_inputs/scenicplus_inputs"),
    ("data/functions/grn/paper/GRN_FINAL_CLEAN.md", "docs/GRN_FINAL_CLEAN.md"),
    ("data/functions/grn/tools/source_archives/arboreto-master.zip", "source_archives/arboreto-master.zip"),
    ("data/functions/grn/tools/source_archives/pySCENIC-master.zip", "source_archives/pySCENIC-master.zip"),
    ("data/functions/grn/tools/source_archives/GENIE3-master.zip", "source_archives/GENIE3-master.zip"),
    ("data/functions/grn/tools/source_archives/CellOracle-master.zip", "source_archives/CellOracle-master.zip"),
    ("data/functions/grn/tools/source_archives/SCING-main.zip", "source_archives/SCING-main.zip"),
    ("data/functions/grn/tools/source_archives/dictys-master.zip", "source_archives/dictys-master.zip"),
    ("data/functions/grn/tools/source_archives/SCRIPro-main.zip", "source_archives/SCRIPro-main.zip"),
    ("data/functions/grn/tools/source_archives/scenicplus-main.zip", "source_archives/scenicplus-main.zip"),
]


def _rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _path_record(path: Path) -> dict[str, Any]:
    exists = path.exists()
    return {
        "path": _rel(path),
        "exists": exists,
        "is_file": path.is_file() if exists else False,
        "is_dir": path.is_dir() if exists else False,
        "size_bytes": path.stat().st_size if exists and path.is_file() else None,
    }


def _csv_row_count(path: Path) -> int | None:
    if not path.exists() or not path.is_file():
        return None
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        row_count = sum(1 for _ in reader)
    return max(0, row_count - 1)


def _source_archive_records() -> list[dict[str, Any]]:
    records = []
    for tool, archive_name, derived_rel in SOURCE_ARCHIVES:
        archive = GRN_SOURCE_ARCHIVE_DIR / archive_name
        derived = GRN_DERIVED_SOURCE_DIR / derived_rel
        records.append(
            {
                "tool": tool,
                "role": "source_archive",
                "archive": _path_record(archive),
                "derived_source_dir": _path_record(derived),
                "docker_policy": "not mounted at runtime; use only when rebuilding/installing tool sources",
                "cleanup_policy": "canonical source archive shelf; old root-level archive paths are compatibility symlinks only",
            }
        )
    return records


def _resource_records() -> list[dict[str, Any]]:
    records = []
    for tool, name, rel_path, description, required_for_current_stage, mount_group in RUNTIME_RESOURCES:
        path = GRN_RUNTIME_RESOURCE_DIR / rel_path
        may_be_absent = path == SCENICPLUS_RANKINGS and not path.exists()
        records.append(
            {
                "tool": tool,
                "name": name,
                "role": "runtime_resource",
                "description": description,
                "mount_group": mount_group,
                "required_for_current_bounded_stage": required_for_current_stage,
                "may_be_absent_until_manual_download": may_be_absent,
                "manual_download_note": (
                    "User has started downloading this file manually; do not start duplicate downloads."
                    if may_be_absent and not path.exists()
                    else None
                ),
                "path_status": _path_record(path),
            }
        )
    return records


def _test_input_records() -> list[dict[str, Any]]:
    records = []
    for tool, name, rel_path, description, required_for_current_stage, mount_group in TEST_INPUTS:
        path = GRN_TEST_INPUT_DIR / rel_path
        records.append(
            {
                "tool": tool,
                "name": name,
                "role": "test_input",
                "description": description,
                "mount_group": mount_group,
                "required_for_current_bounded_stage": required_for_current_stage,
                "path_status": _path_record(path),
            }
        )
    return records


def _contract_record(tool: str, contract_rel: str, *, expected_status: str) -> dict[str, Any]:
    contract = ROOT / contract_rel
    record: dict[str, Any] = {
        "tool": tool,
                "role": "retained_agent_contract" if expected_status == "passed" else "historical_blocked_agent_contract",
        "expected_status": expected_status,
        "contract": _path_record(contract),
        "status": None,
        "metrics": None,
        "result_json": None,
        "result_csv": None,
        "valid": False,
    }
    if not contract.exists():
        return record

    payload = json.loads(contract.read_text(encoding="utf-8"))
    result_json = contract.parent / payload.get("result_json", "")
    result_csv = contract.parent / payload.get("result_csv", "")
    result_json_record = _path_record(result_json)
    result_csv_record = _path_record(result_csv)
    record.update(
        {
            "status": payload.get("status"),
            "metrics": payload.get("metrics"),
            "result_json": result_json_record,
            "result_csv": result_csv_record,
            "csv_rows": _csv_row_count(result_csv),
            "benchmark_claim_ready": payload.get("benchmark_claim_ready"),
            "leaderboard_claim_ready": payload.get("leaderboard_claim_ready"),
            "valid": (
                payload.get("status") == expected_status
                and result_json_record["exists"]
                and result_csv_record["exists"]
            )
            if expected_status == "passed"
            else payload.get("status") == expected_status,
        }
    )
    return record


def _contract_records() -> list[dict[str, Any]]:
    return [
        _contract_record(tool, contract_rel, expected_status="passed")
        for tool, contract_rel in RETAINED_GRN_CONTRACTS
    ]


def _historical_blocked_contract_records() -> list[dict[str, Any]]:
    return [
        _contract_record(tool, contract_rel, expected_status="blocked")
        for tool, contract_rel in HISTORICAL_BLOCKED_GRN_CONTRACTS
    ]


def _compatibility_alias_records() -> list[dict[str, Any]]:
    records = []
    for alias_rel, target_rel in COMPATIBILITY_ALIASES:
        alias = ROOT / alias_rel
        records.append(
            {
                "alias": _path_record(alias),
                "target": target_rel,
                "is_symlink": alias.is_symlink(),
                "resolved_exists": alias.exists(),
            }
        )
    return records


def validate_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    for directory in manifest["canonical_directories"]:
        status = directory["path_status"]
        if directory["required"] and not status["is_dir"]:
            errors.append(f"Required directory missing: {status['path']}")

    for resource in manifest["runtime_resources"]:
        status = resource["path_status"]
        if resource["required_for_current_bounded_stage"] and not status["exists"]:
            if resource["may_be_absent_until_manual_download"]:
                warnings.append(f"Manual download pending: {status['path']}")
            else:
                errors.append(f"Required runtime resource missing: {status['path']}")

    for test_input in manifest["test_inputs"]:
        status = test_input["path_status"]
        if test_input["required_for_current_bounded_stage"] and not status["exists"]:
            errors.append(f"Required test input missing: {status['path']}")

    for contract in manifest["retained_agent_contracts"]:
        if not contract["valid"]:
            errors.append(f"Retained GRN contract is not valid: {contract['contract']['path']}")

    mount_groups = {mount["group"] for mount in manifest["docker_mounts"]}
    for expected in {"scripro_references", "dictys_inputs", "scenicplus_inputs", "scenicplus_resources"}:
        if expected not in mount_groups:
            errors.append(f"Docker mount group missing: {expected}")

    for alias in manifest["compatibility_aliases"]:
        if not alias["resolved_exists"]:
            errors.append(f"Compatibility alias does not resolve: {alias['alias']['path']}")

    return {"passed": not errors, "errors": errors, "warnings": warnings}


def build_manifest() -> dict[str, Any]:
    manifest: dict[str, Any] = {
        "schema_version": "grn_resource_layout_manifest.v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "root": ROOT.as_posix(),
        "policy": {
            "do_not_move_large_resources_during_active_download": True,
            "canonical_paths_are_code_referenced": True,
            "source_archives_are_not_runtime_mounts": True,
            "large_resources_are_mounted_read_only": True,
            "scenicplus_rankings_download_in_progress": not SCENICPLUS_RANKINGS.exists(),
            "old_root_paths_are_compatibility_aliases": True,
        },
        "canonical_directories": [
            {
                "name": "grn_dataset_root",
                "path_status": _path_record(GRN_DATASET_DIR),
                "required": True,
                "responsibility": "source archives, runtime resources, and test inputs for GRN tools",
            },
            {
                "name": "grn_source_archives",
                "path_status": _path_record(GRN_SOURCE_ARCHIVE_DIR),
                "required": True,
                "responsibility": "canonical shelf for downloaded GRN tool source archives",
            },
            {
                "name": "grn_runtime_resources",
                "path_status": _path_record(GRN_RUNTIME_RESOURCE_DIR),
                "required": True,
                "responsibility": "canonical shelf for mounted heavyweight runtime resources",
            },
            {
                "name": "grn_test_inputs",
                "path_status": _path_record(GRN_TEST_INPUT_DIR),
                "required": True,
                "responsibility": "canonical shelf for lightweight and tutorial validation inputs",
            },
            {
                "name": "grn_dataset_docs",
                "path_status": _path_record(GRN_DATASET_DOCS_DIR),
                "required": True,
                "responsibility": "GRN-specific dataset and tool notes",
            },
            {
                "name": "grn_derived_sources",
                "path_status": _path_record(GRN_DERIVED_SOURCE_DIR),
                "required": True,
                "responsibility": "extracted source trees and local source patches",
            },
            {
                "name": "scripro_references",
                "path_status": _path_record(GRN_RUNTIME_RESOURCE_DIR / "SCRIPro_references"),
                "required": True,
                "responsibility": "SCRIPro/LISA h5 reference files",
            },
            {
                "name": "dictys_inputs",
                "path_status": _path_record(GRN_TEST_INPUT_DIR / "dictys_inputs"),
                "required": True,
                "responsibility": "Dictys official tutorial and future chromatin-aware inputs",
            },
            {
                "name": "scenicplus_inputs",
                "path_status": _path_record(GRN_TEST_INPUT_DIR / "scenicplus_inputs"),
                "required": True,
                "responsibility": "SCENIC+ multiome test inputs",
            },
            {
                "name": "scenicplus_resources",
                "path_status": _path_record(GRN_RUNTIME_RESOURCE_DIR / "scenicplus_resources"),
                "required": True,
                "responsibility": "SCENIC+ cisTarget/motif/runtime resources",
            },
        ],
        "docker_mounts": DOCKER_MOUNTS,
        "source_archives": _source_archive_records(),
        "runtime_resources": _resource_records(),
        "test_inputs": _test_input_records(),
        "compatibility_aliases": _compatibility_alias_records(),
        "retained_agent_contracts": _contract_records(),
        "historical_blocked_agent_contracts": _historical_blocked_contract_records(),
    }
    manifest["summary"] = {
        "source_archive_count": len(manifest["source_archives"]),
        "runtime_resource_count": len(manifest["runtime_resources"]),
        "test_input_count": len(manifest["test_inputs"]),
        "retained_contract_count": len(manifest["retained_agent_contracts"]),
        "retained_contract_valid_count": sum(1 for item in manifest["retained_agent_contracts"] if item["valid"]),
        "historical_blocked_contract_count": len(manifest["historical_blocked_agent_contracts"]),
        "compatibility_alias_count": len(manifest["compatibility_aliases"]),
        "scenicplus_rankings_exists": SCENICPLUS_RANKINGS.exists(),
    }
    manifest["validation"] = validate_manifest(manifest)
    return manifest


def _human_size(size_bytes: int | None) -> str:
    if size_bytes is None:
        return "-"
    size = float(size_bytes)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size_bytes} B"


def _status_text(path_status: dict[str, Any]) -> str:
    if path_status["exists"]:
        return f"present ({_human_size(path_status['size_bytes'])})"
    return "missing"


def render_markdown(manifest: dict[str, Any]) -> str:
    lines = [
        "# GRN Resource Layout",
        "",
        "Generated from `scripts/build_grn_resource_layout_manifest.py`.",
        "",
        "## Policy",
        "",
        "- Keep the current canonical paths stable until code, tests, Docker mounts, and docs are updated together.",
        "- Do not bake large `.h5`, `.feather`, `.tar.gz`, or `.tsv.gz` resources into Docker images.",
        "- Mount large runtime resources read-only into Docker containers.",
        "- Keep retained Agent contract outputs under `outputs/` and write future Docker outputs there.",
        "- SCENIC+ rankings feather is present, and a retained bounded SCENIC+ Agent contract now exists.",
        "",
        "## Canonical Directory Roles",
        "",
        "| Directory | Role | Status |",
        "|---|---|---|",
    ]
    for directory in manifest["canonical_directories"]:
        status = directory["path_status"]
        lines.append(
            f"| `{status['path']}` | {directory['responsibility']} | {_status_text(status)} |"
        )

    lines += [
        "",
        "## Docker Mount Groups",
        "",
        "| Group | Host path | Container path | Mode |",
        "|---|---|---|---|",
    ]
    for mount in manifest["docker_mounts"]:
        lines.append(
            f"| `{mount['group']}` | `{mount['host_path']}` | `{mount['container_path']}` | `{mount['mode']}` |"
        )

    lines += [
        "",
        "## Compatibility Aliases",
        "",
        "Old root-level paths are retained as compatibility aliases so existing docs, user muscle memory, and active manual downloads do not immediately break. New code and Docker mounts should use the canonical paths above.",
        "",
        "| Alias | Target | Symlink | Resolves |",
        "|---|---|---|---|",
    ]
    for alias in manifest["compatibility_aliases"]:
        lines.append(
            f"| `{alias['alias']['path']}` | `{alias['target']}` | {alias['is_symlink']} | {alias['resolved_exists']} |"
        )

    lines += [
        "",
        "## Runtime Resources",
        "",
        "| Tool | Resource | Path | Status | Mount group |",
        "|---|---|---|---|---|",
    ]
    for resource in manifest["runtime_resources"]:
        status = resource["path_status"]
        lines.append(
            f"| {resource['tool']} | `{resource['name']}` | `{status['path']}` | {_status_text(status)} | `{resource['mount_group']}` |"
        )

    lines += [
        "",
        "## Test Inputs",
        "",
        "| Tool | Input | Path | Status | Mount group |",
        "|---|---|---|---|---|",
    ]
    for item in manifest["test_inputs"]:
        status = item["path_status"]
        lines.append(
            f"| {item['tool']} | `{item['name']}` | `{status['path']}` | {_status_text(status)} | `{item['mount_group']}` |"
        )

    lines += [
        "",
        "## Retained GRN Agent Contracts",
        "",
        "| Tool | Contract | Status | Edges | CSV rows | Valid |",
        "|---|---|---|---:|---:|---|",
    ]
    for contract in manifest["retained_agent_contracts"]:
        metrics = contract.get("metrics") or {}
        lines.append(
            f"| {contract['tool']} | `{contract['contract']['path']}` | {contract['status']} | "
            f"{metrics.get('n_edges', '-')} | {contract.get('csv_rows', '-')} | {contract['valid']} |"
        )

    lines += [
        "",
        "## Source Archives",
        "",
        "Source archives now live in `data/functions/grn/tools/source_archives/`. Root-level archive names are compatibility symlinks only. Source archives are not runtime Docker mounts.",
        "",
        "| Tool | Archive | Derived source | Archive status | Derived status |",
        "|---|---|---|---|---|",
    ]
    for source in manifest["source_archives"]:
        archive = source["archive"]
        derived = source["derived_source_dir"]
        lines.append(
            f"| {source['tool']} | `{archive['path']}` | `{derived['path']}` | "
            f"{_status_text(archive)} | {_status_text(derived)} |"
        )

    validation = manifest["validation"]
    lines += [
        "",
        "## Validation",
        "",
        f"- passed: `{validation['passed']}`",
        f"- errors: `{len(validation['errors'])}`",
        f"- warnings: `{len(validation['warnings'])}`",
    ]
    if validation["warnings"]:
        lines.append("")
        lines.append("Warnings:")
        for warning in validation["warnings"]:
            lines.append(f"- {warning}")
    if validation["errors"]:
        lines.append("")
        lines.append("Errors:")
        for error in validation["errors"]:
            lines.append(f"- {error}")
    lines.append("")
    return "\n".join(lines)


def write_outputs(manifest: dict[str, Any], out_json: Path, out_md: Path) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render_markdown(manifest), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write manifest JSON and Markdown outputs")
    parser.add_argument("--check", action="store_true", help="exit non-zero if validation has errors")
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    manifest = build_manifest()
    if args.write:
        write_outputs(manifest, args.out_json, args.out_md)

    print(json.dumps(manifest["summary"], indent=2, sort_keys=True))
    if manifest["validation"]["warnings"]:
        print("warnings:")
        for warning in manifest["validation"]["warnings"]:
            print(f"- {warning}")
    if manifest["validation"]["errors"]:
        print("errors:")
        for error in manifest["validation"]["errors"]:
            print(f"- {error}")
    return 1 if args.check and not manifest["validation"]["passed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
