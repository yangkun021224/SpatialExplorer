#!/usr/bin/env python3
"""Probe runtime requirements for heavyweight GRN tools.

This script intentionally does not download resources or run the full tools.
It reports whether SCRIPro, Dictys, and SCENIC+ have the environment, runtime
reference files, and input modalities required before an Agent route can be
counted as executable.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_JSON = ROOT / "docs/heavy_grn_runtime_requirements.v1.json"
DEFAULT_OUT_MD = ROOT / "docs/HEAVY_GRN_RUNTIME_REQUIREMENTS.md"
PROJECT_PYTHON = Path(
    os.environ.get("SPATIAL_EXPLORER_PYTHON", "/home/indulge/envs/spatial-explorer/bin/python")
)

SCRIPRO_SOURCE = ROOT / "vendor/core5_tools/GRN/SCRIPro-main/SCRIPro-main"
GRN_DATASET_ROOT = ROOT / "data/functions/grn"
GRN_RUNTIME_RESOURCES = GRN_DATASET_ROOT / "tools" / "runtime_resources"
GRN_TEST_INPUTS = GRN_DATASET_ROOT / "raw" / "test_inputs"

SCRIPRO_REFS = GRN_RUNTIME_RESOURCES / "SCRIPro_references"
SCRIPRO_PYTHON = Path(
    os.environ.get("SPATIAL_EXPLORER_SCRIPRO_PYTHON", ROOT / ".venvs/scripro_uv310/bin/python")
)
DICTYS_INPUTS = GRN_TEST_INPUTS / "dictys_inputs"
SCENICPLUS_RESOURCES = GRN_RUNTIME_RESOURCES / "scenicplus_resources"
SCENICPLUS_INPUTS = GRN_TEST_INPUTS / "scenicplus_inputs"
SCENICPLUS_PYTHON = Path(
    os.environ.get("SPATIAL_EXPLORER_SCENICPLUS_PYTHON", ROOT / ".venvs/scenicplus/bin/python")
)


def _path_status(path: Path) -> dict[str, Any]:
    exists = path.exists()
    size_bytes = path.stat().st_size if exists and path.is_file() else None
    return {
        "path": path.as_posix(),
        "exists": exists,
        "is_file": path.is_file() if exists else False,
        "is_dir": path.is_dir() if exists else False,
        "size_bytes": size_bytes,
    }


def _directory_has_any(path: Path, patterns: list[str]) -> bool:
    if not path.exists():
        return False
    for pattern in patterns:
        if any(path.rglob(pattern)):
            return True
    return False


def _run_python_import(python: Path | str, module: str, *, extra_path: Path | None = None) -> dict[str, Any]:
    code = ""
    if extra_path is not None:
        code += f"import sys; sys.path.insert(0, {extra_path.as_posix()!r}); "
    code += (
        f"import {module}; "
        "import json; "
        f"print(json.dumps({{'importable': True, 'module': {module!r}, "
        f"'version': getattr({module}, '__version__', 'unknown'), "
        f"'module_file': getattr({module}, '__file__', '')}}))"
    )
    try:
        completed = subprocess.run(
            [str(python), "-c", code],
            check=True,
            text=True,
            capture_output=True,
            timeout=120,
        )
        return json.loads(completed.stdout.strip().splitlines()[-1])
    except FileNotFoundError as exc:
        return {"importable": False, "module": module, "error_type": "FileNotFoundError", "error": str(exc)}
    except subprocess.TimeoutExpired:
        return {"importable": False, "module": module, "error_type": "TimeoutExpired", "error": "import timed out"}
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or exc.stdout or "").strip()
        return {
            "importable": False,
            "module": module,
            "error_type": "CalledProcessError",
            "error": stderr[-1000:],
        }
    except Exception as exc:  # noqa: BLE001
        return {"importable": False, "module": module, "error_type": type(exc).__name__, "error": str(exc)}


def _scripro_requirements() -> dict[str, Any]:
    refs = {
        "hg38_scripro.h5": SCRIPRO_REFS / "hg38_scripro.h5",
        "TF_target_RP.h5": SCRIPRO_REFS / "TF_target_RP.h5",
        "mm10_scripro.h5": SCRIPRO_REFS / "mm10_scripro.h5",
    }
    reference_status = {name: _path_status(path) for name, path in refs.items()}
    import_status = _run_python_import(SCRIPRO_PYTHON, "scripro", extra_path=SCRIPRO_SOURCE)
    required = ["TF_target_RP.h5"]
    species_reference_available = any(reference_status[name]["exists"] for name in ["hg38_scripro.h5", "mm10_scripro.h5"])
    references_ready = species_reference_available and all(reference_status[name]["exists"] for name in required)
    ready = import_status["importable"] and references_ready
    return {
        "tool": "scripro",
        "status": "ready_bounded_rna_lisa_reference_stage" if ready else "missing_runtime_requirements",
        "default_agent_policy": (
            "auto_select_for_bounded_rna_lisa_reference_stage_only"
            if ready
            else "do_not_auto_select_until_ready"
        ),
        "source_dir": _path_status(SCRIPRO_SOURCE),
        "environment": {
            "recommended": "isolated conda/venv env, python=3.8-3.10, lisa2 installed from liulab-dfci/PyPI",
            "probe_python": SCRIPRO_PYTHON.as_posix(),
            "import_status": import_status,
        },
        "required_resources": [
            {
                "name": "hg38_scripro.h5",
                "url": "https://zenodo.org/api/records/11343637/files/hg38_scripro.h5/content",
                "target_path": refs["hg38_scripro.h5"].as_posix(),
                "size_note": "about 11.28 GB; required for human runs",
                "manual_download_required": not refs["hg38_scripro.h5"].exists(),
            },
            {
                "name": "TF_target_RP.h5",
                "url": "https://zenodo.org/api/records/11343637/files/TF_target_RP.h5/content",
                "target_path": refs["TF_target_RP.h5"].as_posix(),
                "size_note": "about 67 MB; required by SCRIPro reference installation",
                "manual_download_required": not refs["TF_target_RP.h5"].exists(),
            },
            {
                "name": "mm10_scripro.h5",
                "url": "https://zenodo.org/api/records/11343637/files/mm10_scripro.h5/content",
                "target_path": refs["mm10_scripro.h5"].as_posix(),
                "size_note": "about 7.07 GB; required for mouse runs",
                "manual_download_required": not refs["mm10_scripro.h5"].exists(),
            },
        ],
        "reference_status": reference_status,
        "references_ready": references_ready,
        "agent_stage_status": (
            "bounded_rna_lisa_reference_stage_executable; full_metacell_isd_or_multiome_workflow_not_claimed"
            if ready
            else "blocked_until_scripro_lisa_runtime_imports"
        ),
        "retained_agent_contract_example": (
            "outputs/grn_agent_lightcheck_20260607_scripro_fresh_executable/"
            "agent_function_result_contract.v1.json"
            if ready
            else None
        ),
        "required_to_execute_tool": True,
        "benchmark_only_resources": False,
    }


def _dictys_requirements() -> dict[str, Any]:
    import_status = _run_python_import(PROJECT_PYTHON, "dictys")
    input_patterns = [
        "*.h5ad",
        "*.h5",
        "*.mtx",
        "*.mtx.gz",
        "*.bam",
        "*.bai",
        "*.bed",
        "*.tsv",
        "*.tsv.gz",
        "*.csv",
        "*.fragments.tsv.gz",
        "*_fragments.tsv.gz",
        "atac_fragments.tsv.gz",
    ]
    has_multiome_inputs = _directory_has_any(DICTYS_INPUTS, input_patterns)
    inference_test = DICTYS_INPUTS / "inference-test.tar.xz"
    inference_test_unpacked = DICTYS_INPUTS / "inference-test"
    analysis_skin = DICTYS_INPUTS / "analysis-skin.tar.xz"
    official_inference_ready = inference_test.exists() and inference_test_unpacked.is_dir()
    ready = import_status["importable"] and has_multiome_inputs
    return {
        "tool": "dictys",
        "status": "ready_bounded_network_reconstruct" if ready else "missing_runtime_requirements",
        "default_agent_policy": "auto_select_for_bounded_network_reconstruct_only",
        "environment": {
            "recommended": "isolated conda env, python=3.9, dictys with PyTorch CPU/GPU and non-Python dependencies",
            "probe_python": PROJECT_PYTHON.as_posix(),
            "import_status": import_status,
        },
        "required_inputs": [
            {
                "name": "dictys_inference_test_tarball",
                "url": "https://zenodo.org/api/records/7226859/files/inference-test.tar.xz/content",
                "target_path": inference_test.as_posix(),
                "size_note": "about 1.1 GB; official Dictys tutorial inference-test data",
                "manual_download_required": not inference_test.exists(),
                "post_download_action": f"extract under {inference_test_unpacked.as_posix()} before counting Dictys ready",
            },
            {
                "name": "dictys_optional_analysis_skin_tarball",
                "url": "https://zenodo.org/api/records/7226859/files/analysis-skin.tar.xz/content",
                "target_path": analysis_skin.as_posix(),
                "size_note": "about 72 MB; downstream analysis tutorial data, useful for parser/output checks but not a full inference substitute",
                "manual_download_required": False,
                "post_download_action": "optional; extract only if validating downstream tutorial analysis outputs",
            }
        ],
        "input_dir": _path_status(DICTYS_INPUTS),
        "recommended_inference_tarball": _path_status(inference_test),
        "recommended_inference_unpacked_dir": _path_status(inference_test_unpacked),
        "has_candidate_input_files": has_multiome_inputs,
        "official_inference_test_ready": official_inference_ready,
        "agent_stage_status": (
            "bounded_network_reconstruct_stage_executable; full_chromatin_pipeline_not_claimed"
            if import_status["importable"]
            else "blocked_until_dictys_imports"
        ),
        "retained_agent_contract_example": (
            "outputs/grn_agent_lightcheck_20260607_dictys_fresh_executable_osmfish2/"
            "agent_function_result_contract.v1.json"
        ),
        "required_to_execute_tool": True,
        "benchmark_only_resources": False,
    }


def _scenicplus_requirements() -> dict[str, Any]:
    import_status = _run_python_import(SCENICPLUS_PYTHON, "scenicplus")
    resource_patterns = [
        "*.regions_vs_motifs.rankings.feather",
        "*.regions_vs_motifs.scores.feather",
        "*.motifs_vs_regions.*",
        "*.h5",
        "motifs-v10-nr.*.tbl",
    ]
    input_patterns = [
        "*.h5mu",
        "*.h5ad",
        "*.loom",
        "*.fragments.tsv.gz",
        "*_fragments.tsv.gz",
        "atac_fragments.tsv.gz",
        "*.bed",
        "*.mtx",
        "*.mtx.gz",
        "*.h5",
    ]
    has_any_resources = _directory_has_any(SCENICPLUS_RESOURCES, resource_patterns)
    has_inputs = _directory_has_any(SCENICPLUS_INPUTS, input_patterns)
    human_brain_dir = SCENICPLUS_INPUTS / "human_brain_3k"
    hg38_rankings = SCENICPLUS_RESOURCES / "hg38_screen_v10_clust.regions_vs_motifs.rankings.feather"
    hg38_scores = SCENICPLUS_RESOURCES / "hg38_screen_v10_clust.regions_vs_motifs.scores.feather"
    has_rankings = hg38_rankings.exists()
    has_scores = hg38_scores.exists()
    ready = import_status["importable"] and has_rankings and has_scores and has_inputs
    if ready:
        status = "ready"
        default_agent_policy = "auto_select_for_bounded_tf_to_gene_eregulon_stage_only"
        agent_stage_status = "bounded_tf_to_gene_eregulon_stage_executable; full_enhancer_cistrome_dem_workflow_not_claimed"
    elif import_status["importable"] and has_scores and has_inputs and not has_rankings:
        status = "missing_hg38_rankings_feather"
        default_agent_policy = "do_not_auto_select_until_hg38_rankings_feather_exists"
        agent_stage_status = "blocked_until_rankings_feather_present"
    else:
        status = "missing_runtime_requirements"
        default_agent_policy = "do_not_auto_select_until_scenicplus_runtime_requirements_exist"
        agent_stage_status = "blocked_until_scenicplus_runtime_requirements_exist"
    return {
        "tool": "scenicplus",
        "status": status,
        "default_agent_policy": default_agent_policy,
        "environment": {
            "recommended": "isolated conda env or Docker image spatialexplorer/baselines-scenicplus",
            "python": SCENICPLUS_PYTHON.as_posix(),
            "import_status": import_status,
        },
        "required_resources": [
            {
                "name": "cbust_binary",
                "url": "https://resources.aertslab.org/cistarget/programs/cbust",
                "target_path": (SCENICPLUS_RESOURCES / "programs/cbust").as_posix(),
                "size_note": "about 3.1 MB; required for custom cisTarget database generation",
                "manual_download_required": False,
                "post_download_action": "make executable on Linux/WSL with chmod +x",
            },
            {
                "name": "v10nr_clust_public_motif_collection",
                "url": "https://resources.aertslab.org/cistarget/motif_collections/v10nr_clust_public/v10nr_clust_public.zip",
                "target_path": (SCENICPLUS_RESOURCES / "aertslab_motif_collection/v10nr_clust_public.zip").as_posix(),
                "size_note": "about 86 MB; contains human and mouse motif-to-TF annotation tables",
                "manual_download_required": not (SCENICPLUS_RESOURCES / "aertslab_motif_collection/v10nr_clust_public.zip").exists(),
                "post_download_action": "unzip under scenicplus_resources/aertslab_motif_collection",
            },
            {
                "name": "hg38_screen_region_based_rankings_direct_db",
                "url": "https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/screen/mc_v10_clust/region_based/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather",
                "target_path": hg38_rankings.as_posix(),
                "size_note": "about 35.19 GB; direct precomputed human hg38 region-based ranking database for cisTarget",
                "manual_download_required": not hg38_rankings.exists(),
                "post_download_action": "preferred short-term route for reproducible Agent execution; keep mounted, not baked into Docker",
            },
            {
                "name": "hg38_screen_region_based_scores_direct_db",
                "url": "https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/screen/mc_v10_clust/region_based/hg38_screen_v10_clust.regions_vs_motifs.scores.feather",
                "target_path": hg38_scores.as_posix(),
                "size_note": "about 13.88 GB; direct precomputed human hg38 region-based score database for DEM",
                "manual_download_required": not hg38_scores.exists(),
                "post_download_action": "needed if the selected SCENIC+ route runs DEM in addition to cisTarget",
            },
        ],
        "required_inputs": [
            {
                "name": "human_brain_3k_atac_fragments",
                "url": "https://cf.10xgenomics.com/samples/cell-arc/1.0.0/human_brain_3k/human_brain_3k_atac_fragments.tsv.gz",
                "target_path": (human_brain_dir / "atac_fragments.tsv.gz").as_posix(),
                "size_note": "about 1.5 GB; official 10x human brain 3k multiome ATAC fragments",
                "manual_download_required": not (human_brain_dir / "atac_fragments.tsv.gz").exists(),
                "post_download_action": "keep compressed and colocate the .tbi index",
            },
            {
                "name": "human_brain_3k_atac_fragments_index",
                "url": "https://cf.10xgenomics.com/samples/cell-arc/1.0.0/human_brain_3k/human_brain_3k_atac_fragments.tsv.gz.tbi",
                "target_path": (human_brain_dir / "atac_fragments.tsv.gz.tbi").as_posix(),
                "size_note": "about 922 KB",
                "manual_download_required": False,
                "post_download_action": "must remain next to atac_fragments.tsv.gz",
            },
            {
                "name": "human_brain_3k_filtered_feature_bc_matrix",
                "url": "https://cf.10xgenomics.com/samples/cell-arc/2.0.0/human_brain_3k/human_brain_3k_filtered_feature_bc_matrix.tar.gz",
                "target_path": (human_brain_dir / "filtered_feature_bc_matrix.tar.gz").as_posix(),
                "size_note": "about 162 MB; official 10x human brain 3k GEX matrix",
                "manual_download_required": not (human_brain_dir / "filtered_feature_bc_matrix.tar.gz").exists(),
                "post_download_action": "extract under human_brain_3k/filtered_feature_bc_matrix before full SCENIC+ route",
            },
            {
                "name": "human_cerebellum_cell_annotations",
                "url": "https://raw.githubusercontent.com/aertslab/pycisTopic/polars/data/cell_data_human_cerebellum.tsv",
                "target_path": (human_brain_dir / "cell_data_human_cerebellum.tsv").as_posix(),
                "size_note": "about 302 KB; Aerts lab tutorial cell annotations",
                "manual_download_required": not (human_brain_dir / "cell_data_human_cerebellum.tsv").exists(),
                "post_download_action": "use only with matching tutorial route; not a substitute for modality input",
            }
        ],
        "resource_dir": _path_status(SCENICPLUS_RESOURCES),
        "input_dir": _path_status(SCENICPLUS_INPUTS),
        "recommended_hg38_rankings": _path_status(hg38_rankings),
        "recommended_hg38_scores": _path_status(hg38_scores),
        "has_cistarget_resources": has_rankings and has_scores,
        "has_any_cistarget_resource_files": has_any_resources,
        "has_hg38_rankings": has_rankings,
        "has_hg38_scores": has_scores,
        "has_multiome_inputs": has_inputs,
        "agent_stage_status": agent_stage_status,
        "required_to_execute_tool": True,
        "benchmark_only_resources": False,
    }


def build_probe() -> dict[str, Any]:
    tools = [_scripro_requirements(), _dictys_requirements(), _scenicplus_requirements()]
    return {
        "schema_version": "heavy_grn_runtime_requirements.v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "policy": {
            "goal": "SCRIPro, Dictys, and SCENIC+ must be deployable and eventually produce real Agent GRN contracts.",
            "default_environment": "Do not install these heavy stacks into the default SpatialExplorer environment.",
            "docker_reproducibility": "Document independent Docker/conda routes, required resources, mount paths, and validation commands.",
        },
        "tools": {item["tool"]: item for item in tools},
        "all_ready": all(item["status"] == "ready" for item in tools),
    }


def write_outputs(payload: dict[str, Any], out_json: Path, out_md: Path) -> tuple[Path, Path]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [
        "# Heavy GRN Runtime Requirements",
        "",
        f"Generated: {payload['generated_at']}",
        "",
        "This is a runtime-readiness probe for SCRIPro, Dictys, and SCENIC+.",
        "It is not a benchmark audit and it does not download large resources.",
        "",
        "## Policy",
        "",
        "- These tools must be run in isolated Docker/conda environments.",
        "- Missing resources listed here are required to execute the tools themselves, not just to run benchmark tests.",
        "- The Agent must not silently replace these tools with coexpression, GRNBoost, or import smoke under the original tool name.",
        "",
        "## Summary",
        "",
        "| tool | status | import/env | runtime resources/input ready | default Agent policy |",
        "|---|---|---:|---:|---|",
    ]
    for tool, item in payload["tools"].items():
        env = item.get("environment", {}).get("import_status", {})
        importable = bool(env.get("importable"))
        if tool == "scripro":
            resource_ready = item.get("references_ready", False)
        elif tool == "dictys":
            resource_ready = item.get("official_inference_test_ready", False)
        elif tool == "scenicplus":
            if item.get("has_hg38_rankings") and item.get("has_hg38_scores") and item.get("has_multiome_inputs"):
                resource_ready = True
            elif item.get("has_hg38_scores") or item.get("has_multiome_inputs"):
                resource_ready = "partial"
            else:
                resource_ready = False
        else:
            resource_ready = item["status"] == "ready"
        lines.append(
            f"| `{tool}` | `{item['status']}` | {importable} | {resource_ready} | `{item['default_agent_policy']}` |"
        )
    lines.extend(["", "## Required Manual Downloads", ""])
    for tool, item in payload["tools"].items():
        lines.extend([f"### {tool}", ""])
        for section in ["required_resources", "required_inputs"]:
            for resource in item.get(section, []):
                url = resource.get("url", "user-provided")
                lines.append(f"- `{resource['name']}`")
                lines.append(f"  - URL/source: {url}")
                lines.append(f"  - target path: `{resource['target_path']}`")
                lines.append(f"  - size: {resource.get('size_note', 'unknown')}")
                if resource.get("post_download_action"):
                    lines.append(f"  - after download: {resource['post_download_action']}")
        lines.append("")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return out_json, out_md


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()
    out_json, out_md = write_outputs(build_probe(), args.out_json, args.out_md)
    print(out_json)
    print(out_md)


if __name__ == "__main__":
    main()
