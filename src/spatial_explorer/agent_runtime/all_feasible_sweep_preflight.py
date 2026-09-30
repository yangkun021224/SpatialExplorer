"""No-execution all-feasible tool sweep preflight planning."""

from __future__ import annotations

from spatial_explorer.env_paths import host_python
import json
from collections import Counter
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.execution_manifest import (
    RUNNER_SCRIPT_BY_FUNCTION,
)
from spatial_explorer.agent_runtime.scorer_dispatch import (
    DISPATCH_PRODUCIBLE_OUTPUT_KEYS,
)
from spatial_explorer.agent_runtime.scorer_preflight import (
    SUPPORTED_METRIC_OUTPUT_KEYS,
)
from spatial_explorer.runtime_tool_ids import runtime_tool_id


ALL_FEASIBLE_SWEEP_PREFLIGHT_SCHEMA_VERSION = (
    "agent_runtime_all_feasible_sweep_preflight.v1"
)

REPRESENTATIVE5_LEADERBOARD_IDS = [
    "sdd_dlpfc_12_slices_crossbenchmark",
    "svg_01_10x_visium_mouse_brain",
    "celltype_merfish_hypothalamic",
    "deconv_seqfish_figure3a",
    "cci_mosta_s37b_detail",
]

DEFAULT_OUTPUT_ROOT = "outputs/agent_runtime_all_feasible_representative5"

FUNCTION_CANDIDATE_POOLS = {
    "spatial_domain_detection": [
        "adept",
        "banksy",
        "bass",
        "bayesspace",
        "bayestme",
        "ccst",
        "const",
        "deepst",
        "graphst",
        "mender",
        "nicheformer",
        "novae",
        "precast",
        "sedr",
        "spaceflow",
        "spacel",
        "spagcn",
        "spatialmgcn",
        "spatialpca",
        "stagate",
        "stlearn",
    ],
    "spatial_variable_genes": [
        "moran_i",
        "nnsvg",
        "scgco",
        "somde",
        "spanve",
        "spark",
        "sparkx",
        "spatialde",
        "spatialexperiment",
        "squidpy",
    ],
    "cell_type_annotation": [
        "azimuth",
        "celldex",
        "celltrek",
        "celltype_proxy_marker_summary",
        "celltypist",
        "rctd",
        "scanpy",
        "scanvi",
        "sctype",
        "seurat",
        "singler",
        "spatialanno",
        "stamapper",
        "tangram",
    ],
    "deconvolution": [
        "berglund",
        "card",
        "cell2location",
        "destvi",
        "dstg",
        "giotto",
        "nmfreg",
        "no_reference_fallback",
        "rctd",
        "scvi",
        "sd2",
        "spatialdecon",
        "spatialdwls",
        "spicemix",
        "spotlight",
        "stdeconvolve",
        "stereoscope",
        "stride",
        "tangram",
    ],
    "cell_communication": [
        "cellchat",
        "cellnest",
        "cellphonedb",
        "commot",
        "commot_lr_coexpression",
        "commot_native_spatial_communication",
        "instant",
        "liana",
        "nichenetr",
        "spacci",
        "spatalk",
        "spatial_contact_proxy_fallback",
        "spatialdm",
    ],
}

RUNNER_SUPPORTED_TOOLS = {
    "spatial_domain_detection": {
        "adept",
        "banksy",
        "bass",
        "bayesspace",
        "ccst",
        "const",
        "deepst",
        "graphst",
        "mender",
        "nicheformer",
        "novae",
        "precast",
        "sedr",
        "spaceflow",
        "spacel",
        "spagcn",
        "spatialmgcn",
        "spatialpca",
        "stagate",
        "stlearn",
    },
    "spatial_variable_genes": {
        "moran_i",
        "nnsvg",
        "scgco",
        "somde",
        "spanve",
        "spark",
        "sparkx",
        "spatialde",
    },
    "cell_type_annotation": {
        "celldex",
        "celltrek",
        "celltypist",
        "rctd",
        "scanpy",
        "scanvi",
        "sctype",
        "seurat",
        "singler",
        "spatialanno",
        "stamapper",
        "tangram",
    },
    "deconvolution": {
        "berglund",
        "card",
        "cell2location",
        "destvi",
        "dstg",
        "nmfreg",
        "rctd",
        "sd2",
        "spatialdecon",
        "spatialdwls",
        "spicemix",
        "spotlight",
        "stdeconvolve",
        "stereoscope",
        "stride",
        "tangram",
    },
    "cell_communication": {
        "cellchat",
        "cellnest",
        "cellphonedb",
        "commot",
        "commot_lr_coexpression",
        "commot_native_spatial_communication",
        "spacci",
        "spatalk",
        "spatialdm",
    },
}

CONTRACT_ADAPTER_NEEDED = {
    "cell_communication": {"instant", "liana", "nichenetr"},
}

BLOCKED_SCIENTIFIC_FIT = {
    "spatial_domain_detection": {
        "bayestme": (
            "BayesTME is installed as deconvolution/spatial transcriptional "
            "program tooling, not native SDD clustering."
        ),
    },
    "spatial_variable_genes": {
        "spatialexperiment": "SpatialExperiment is an R data container/resource.",
        "squidpy": "Squidpy is a support package here; Moran I is the SVG route.",
    },
    "deconvolution": {
        "giotto": "Generic Giotto is a framework row; DWLS is counted as spatialdwls.",
        "scvi": "Generic scvi-tools is a framework row; DestVI is the deconvolution route.",
    },
}

PROXY_OR_ROUTE_ONLY = {
    "cell_type_annotation": {
        "celldex": (
            "Celldex is a reference provider route through SingleR here, not a "
            "standalone paper leaderboard annotation algorithm."
        ),
        "celltrek": (
            "CellTrek maps reference scRNA cells to spatial coordinates; it is "
            "not a spot-label-transfer accuracy route."
        ),
        "celltype_proxy_marker_summary": "Proxy marker summary is not a real Agent tool.",
        "sctype": (
            "scType marker scoring is route/output-contract evidence and not a "
            "reference-atlas transfer leaderboard claim."
        ),
        "spatialanno": (
            "SpatialAnno marker-derived annotation is route/output-contract "
            "evidence and not current paper leaderboard evidence."
        ),
    },
    "deconvolution": {
        "no_reference_fallback": "Proxy/fallback row, not a native deconvolution tool.",
        "stdeconvolve": (
            "Reference-free topic proportions need downstream topic-to-cell-type "
            "annotation before named composition claims."
        ),
    },
    "cell_communication": {
        "cellchat": (
            "Current CellChat route evidence is bounded spatial-probability "
            "evidence and not a claim-ready paper pathway F1 route."
        ),
        "cellnest": (
            "Current CellNEST evidence is route/schema attention evidence and "
            "not a leaderboard-ready pathway F1 claim."
        ),
        "commot_lr_coexpression": (
            "COMMOT LR coexpression is bounded pathway-recovery evidence, not "
            "full COMMOT optimal-transport paper claim evidence."
        ),
        "spatial_contact_proxy_fallback": (
            "Spatial-contact proxy output is not a paper-aligned CCI claim."
        ),
    },
}

RETAINED_PREDICTION_TOOLS = {
    "deconvolution": {
        "berglund",
        "dstg",
        "sd2",
        "spicemix",
    },
}

KNOWN_REPRESENTATIVE_FIX_NEEDED = {
    "cci_mosta_s37b_detail": {
        "cellphonedb": (
            "Representative5 CellPhoneDB candidate failed the current pathway "
            "prediction schema/metric postprocess."
        ),
        "commot": (
            "Representative5 COMMOT candidate produced a schema unsupported by "
            "the current paper pathway scorer."
        ),
        "commot_native_spatial_communication": (
            "Representative5 native COMMOT path produced a schema unsupported "
            "by the current paper pathway scorer."
        ),
    }
}

RESOURCE_BLOCKERS = {
    "spatial_domain_detection": {
        "nicheformer": {
            "resource": "nicheformer.ckpt",
            "path": (
                "baselines/tools_src/nicheformer-main/data/pretrained_models/"
                "nicheformer.ckpt"
            ),
            "env_var": "SE_NICHEFORMER_CHECKPOINT",
            "detail": (
                "Native Nicheformer needs the pretrained checkpoint plus "
                "Ensembl-aligned genes or a reliable gene-symbol mapping."
            ),
        }
    },
    "cell_type_annotation": {
        "azimuth": {
            "resource": "Azimuth reference bundle",
            "path": "<user-provided ref.Rds and idx.annoy>",
            "env_var": "",
            "detail": (
                "True RunAzimuth requires a local reference bundle; ordinary "
                "Seurat transfer is counted separately."
            ),
        }
    },
}

HEAVY_RUNTIME_HINTS = {
    "cell2location",
    "destvi",
    "nicheformer",
    "spicemix",
    "stereoscope",
    "cellnest",
    "cellchat",
    "cellphonedb",
    "spacci",
    "spatalk",
    "spatialdm",
    "commot_native_spatial_communication",
}


def _by_leaderboard(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(item.get("leaderboard_id") or ""): dict(item)
        for item in payload.get("leaderboards", []) or payload.get("tasks", []) or []
        if item.get("leaderboard_id")
    }


def _gap_rows_by_function_tool(payload: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (str(row.get("function") or ""), str(row.get("tool") or "")): dict(row)
        for row in payload.get("rows") or []
        if row.get("function") and row.get("tool")
    }


def _existing_top4_tools(execution_manifest: dict[str, Any]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for task in execution_manifest.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        result[leaderboard_id] = {
            str(command.get("tool_id") or "")
            for command in task.get("planned_commands") or []
            if command.get("tool_id")
        }
    return result


def _inputs_present(items: list[dict[str, Any]]) -> bool:
    required = [item for item in items if item.get("required", True)]
    return all(item.get("exists") is True and item.get("status") != "unresolved" for item in required)


def _resource_exists(root: Path, resource: dict[str, str]) -> bool:
    path_text = str(resource.get("path") or "")
    if not path_text or path_text.startswith("<"):
        return False
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    return path.exists()


def _runtime_id(
    *,
    function_name: str,
    leaderboard_id: str,
    tool_id: str,
) -> str:
    if (
        function_name == "cell_communication"
        and leaderboard_id == "cci_mosta_s37b_detail"
        and tool_id == "commot"
    ):
        return "commot_native_spatial_communication"
    return runtime_tool_id(tool_id)


def _candidate_status(
    *,
    root: Path,
    leaderboard_id: str,
    function_name: str,
    tool_id: str,
    runner_inputs: list[dict[str, Any]],
    scorer_inputs: list[dict[str, Any]],
) -> tuple[str, str, list[str], list[dict[str, str]]]:
    blockers: list[str] = []
    resource_requirements: list[dict[str, str]] = []
    claim_feasibility = "claim_scoring_ready"

    scientific_block = BLOCKED_SCIENTIFIC_FIT.get(function_name, {}).get(tool_id)
    if scientific_block:
        return "blocked_scientific_fit", "not_claimable", [scientific_block], []

    resource = RESOURCE_BLOCKERS.get(function_name, {}).get(tool_id)
    if resource and not _resource_exists(root, resource):
        resource_requirements.append(resource)
        return (
            "blocked_resource",
            "blocked_until_resource_available",
            [str(resource.get("detail") or "missing required resource")],
            resource_requirements,
        )

    if tool_id in CONTRACT_ADAPTER_NEEDED.get(function_name, set()):
        return (
            "near_runnable_adapter_or_config_fix",
            "blocked_until_contract_adapter_exists",
            ["Registry row needs a function-specific Agent contract adapter."],
            [],
        )

    if tool_id not in RUNNER_SUPPORTED_TOOLS.get(function_name, set()):
        return (
            "blocked_scientific_fit",
            "not_claimable",
            ["No compatible single-function runner/adapter is currently registered."],
            [],
        )

    if not _inputs_present(runner_inputs):
        blockers.append("Required runner inputs are missing or unresolved.")
    if not scorer_inputs:
        blockers.append("No explicit scorer input is available for post-run metrics.")

    if leaderboard_id in KNOWN_REPRESENTATIVE_FIX_NEEDED:
        note = KNOWN_REPRESENTATIVE_FIX_NEEDED[leaderboard_id].get(tool_id)
        if note:
            return (
                "near_runnable_adapter_or_config_fix",
                "blocked_until_prediction_schema_fix",
                [note],
                [],
            )

    route_only_note = PROXY_OR_ROUTE_ONLY.get(function_name, {}).get(tool_id)
    if route_only_note:
        claim_feasibility = "route_only_or_bounded_not_paper_claim"
        blockers.append(route_only_note)

    if tool_id in RETAINED_PREDICTION_TOOLS.get(function_name, set()):
        claim_feasibility = "retained_prediction_validation_not_fresh_original_execution"
        blockers.append(
            "Current retained evidence may validate prediction tables rather than "
            "fresh original-algorithm execution."
        )

    if blockers and claim_feasibility == "claim_scoring_ready":
        return "needs_resource_review", "blocked_until_inputs_or_scorer_fixed", blockers, []
    return "runnable_now", claim_feasibility, blockers, []


def _safe_parallelism(tool_id: str, function_name: str) -> dict[str, Any]:
    runtime_class = "heavy" if tool_id in HEAVY_RUNTIME_HINTS else "standard"
    if function_name == "spatial_domain_detection":
        return {
            "runtime_class": runtime_class,
            "max_workers_within_dataset": 2 if runtime_class == "standard" else 1,
            "notes": "Multi-slice SDD subjobs should avoid oversubscribing CPU/GPU.",
        }
    if function_name in {"cell_communication", "deconvolution"}:
        return {
            "runtime_class": runtime_class,
            "max_workers_within_dataset": 1 if runtime_class == "heavy" else 2,
            "notes": "Prefer one heavy tool per dataset; light tools may run in small batches.",
        }
    return {
        "runtime_class": runtime_class,
        "max_workers_within_dataset": 2 if runtime_class == "standard" else 1,
        "notes": "Increase only after the first full-artifact candidate passes.",
    }


def _planned_argv_template(
    *,
    leaderboard_id: str,
    function_name: str,
    tool_id: str,
    runtime_id: str,
    runner_inputs: list[dict[str, Any]],
    scorer_inputs: list[dict[str, Any]],
    output_root: str,
) -> list[str]:
    runner = RUNNER_SCRIPT_BY_FUNCTION.get(function_name, "")
    if not runner:
        return []
    argv = [
        str(host_python()),
        runner,
        "--tool",
        runtime_id,
    ]
    for item in runner_inputs:
        argument = str(item.get("argument") or "")
        value = str(item.get("path") or "")
        if argument and value:
            argv.extend([argument, value])
    argv.extend(
        [
            "--out-dir",
            str(Path(output_root) / leaderboard_id / tool_id),
        ]
    )
    if function_name == "cell_communication":
        truth = next(
            (str(item.get("path") or "") for item in scorer_inputs if item.get("name") == "truth_json"),
            "",
        )
        if truth:
            argv.extend(
                [
                    "--truth-json",
                    truth,
                    "--paper-aligned",
                    "--paper-aligned-dataset-id",
                    leaderboard_id,
                ]
            )
    return argv


def _metric_support(function_name: str, metric_counts: dict[str, Any]) -> dict[str, str]:
    supported = DISPATCH_PRODUCIBLE_OUTPUT_KEYS.get(function_name, set())
    output_key_by_metric = SUPPORTED_METRIC_OUTPUT_KEYS.get(function_name, {})
    return {
        metric: (
            "supported"
            if output_key_by_metric.get(metric, metric) in supported
            else "unsupported_by_current_dispatch"
        )
        for metric in sorted(metric_counts)
    }


def _sweep_inclusion_tier(status: str, claim_feasibility: str) -> str:
    if status == "runnable_now" and claim_feasibility == "claim_scoring_ready":
        return "primary_claim_scoring"
    if status == "runnable_now":
        return "secondary_route_or_retained_metric"
    if status == "near_runnable_adapter_or_config_fix":
        return "deferred_until_adapter_or_schema_fix"
    return "blocked_not_scheduled"


def _build_candidate(
    *,
    root: Path,
    leaderboard: dict[str, Any],
    gap_row: dict[str, Any],
    tool_id: str,
    existing_top4: set[str],
    output_root: str,
) -> dict[str, Any]:
    leaderboard_id = str(leaderboard.get("leaderboard_id") or "")
    function_name = str(leaderboard.get("function") or "")
    runner_inputs = [dict(item) for item in leaderboard.get("runner_inputs") or []]
    scorer_inputs = [dict(item) for item in leaderboard.get("scorer_inputs") or []]
    runtime_id = _runtime_id(
        function_name=function_name,
        leaderboard_id=leaderboard_id,
        tool_id=tool_id,
    )
    status, claim_feasibility, blockers, resources = _candidate_status(
        root=root,
        leaderboard_id=leaderboard_id,
        function_name=function_name,
        tool_id=tool_id,
        runner_inputs=runner_inputs,
        scorer_inputs=scorer_inputs,
    )
    sweep_inclusion = _sweep_inclusion_tier(status, claim_feasibility)
    runner_script = (
        RUNNER_SCRIPT_BY_FUNCTION.get(function_name, "")
        if tool_id in RUNNER_SUPPORTED_TOOLS.get(function_name, set())
        else ""
    )
    return {
        "tool_id": tool_id,
        "runtime_tool_id": runtime_id,
        "status": status,
        "claim_feasibility": claim_feasibility,
        "sweep_inclusion": sweep_inclusion,
        "runner_script": runner_script,
        "planned_argv_template": (
            _planned_argv_template(
                leaderboard_id=leaderboard_id,
                function_name=function_name,
                tool_id=tool_id,
                runtime_id=runtime_id,
                runner_inputs=runner_inputs,
                scorer_inputs=scorer_inputs,
                output_root=output_root,
            )
            if runner_script
            else []
        ),
        "required_inputs": runner_inputs,
        "scorer_inputs": scorer_inputs,
        "metric_support": _metric_support(
            function_name,
            dict(leaderboard.get("metric_counts") or {}),
        ),
        "expected_artifacts": [
            "agent_function_result_contract.v1.json",
            "metrics.json",
            "artifact_validation.v1.json",
        ],
        "existing_top4_candidate": tool_id in existing_top4,
        "safe_parallelism": _safe_parallelism(runtime_id, function_name),
        "blockers": blockers,
        "required_resources": resources,
        "gap_matrix_status": str(gap_row.get("status") or ""),
        "gap_matrix_agent_connected": gap_row.get("agent_connected"),
        "gap_matrix_metric_evidence": gap_row.get("metric_evidence_available"),
        "gap_matrix_reason": str(gap_row.get("reason") or ""),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "would_update_selection": False,
    }


def _task_summary(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    status_counts = Counter(str(item.get("status") or "") for item in candidates)
    claim_counts = Counter(str(item.get("claim_feasibility") or "") for item in candidates)
    inclusion_counts = Counter(str(item.get("sweep_inclusion") or "") for item in candidates)
    return {
        "candidate_count": len(candidates),
        "status_counts": dict(sorted(status_counts.items())),
        "claim_feasibility_counts": dict(sorted(claim_counts.items())),
        "sweep_inclusion_counts": dict(sorted(inclusion_counts.items())),
        "runnable_now_count": status_counts.get("runnable_now", 0),
        "claim_scoring_ready_count": claim_counts.get("claim_scoring_ready", 0),
        "primary_claim_scoring_count": inclusion_counts.get("primary_claim_scoring", 0),
        "secondary_route_or_retained_metric_count": inclusion_counts.get(
            "secondary_route_or_retained_metric",
            0,
        ),
    }


def build_all_feasible_sweep_preflight(
    *,
    dataset_metric_audit: dict[str, Any],
    agent_tool_gap_matrix: dict[str, Any],
    execution_manifest: dict[str, Any],
    scope: str = "representative5",
    leaderboard_ids: list[str] | None = None,
    root: Path | str = Path("."),
    output_root: str = DEFAULT_OUTPUT_ROOT,
) -> dict[str, Any]:
    """Build a non-executable all-feasible sweep preflight payload."""

    if dataset_metric_audit.get("schema_version") != "agent_runtime_leaderboard9_dataset_metric_audit.v1":
        raise ValueError("expected agent_runtime_leaderboard9_dataset_metric_audit.v1")
    if agent_tool_gap_matrix.get("schema_version") != "agent_tool_gap_matrix.v1":
        raise ValueError("expected agent_tool_gap_matrix.v1")
    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")

    root_path = Path(root)
    ids = leaderboard_ids or REPRESENTATIVE5_LEADERBOARD_IDS
    audit_by_id = _by_leaderboard(dataset_metric_audit)
    gap_by_key = _gap_rows_by_function_tool(agent_tool_gap_matrix)
    top4_by_id = _existing_top4_tools(execution_manifest)

    tasks: list[dict[str, Any]] = []
    for leaderboard_id in ids:
        leaderboard = audit_by_id.get(leaderboard_id)
        if leaderboard is None:
            raise ValueError(f"missing dataset metric audit row: {leaderboard_id}")
        function_name = str(leaderboard.get("function") or "")
        candidates = [
            _build_candidate(
                root=root_path,
                leaderboard=leaderboard,
                gap_row=gap_by_key.get((function_name, tool_id), {}),
                tool_id=tool_id,
                existing_top4=top4_by_id.get(leaderboard_id, set()),
                output_root=output_root,
            )
            for tool_id in FUNCTION_CANDIDATE_POOLS[function_name]
        ]
        tasks.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": function_name,
                "target_row_count": int(leaderboard.get("target_row_count") or 0),
                "metric_counts": dict(leaderboard.get("metric_counts") or {}),
                "metric_directions": dict(leaderboard.get("metric_directions") or {}),
                "runner_input_status": str(leaderboard.get("runner_input_status") or ""),
                "scorer_input_status": str(leaderboard.get("scorer_input_status") or ""),
                "runner_input_shapes": list(leaderboard.get("runner_input_shapes") or []),
                "cautions": list(leaderboard.get("cautions") or []),
                "summary": _task_summary(candidates),
                "candidates": candidates,
                "executes_tools": False,
                "would_execute": False,
                "would_score": False,
                "would_update_selection": False,
            }
        )

    total_counts = Counter()
    total_claim_counts = Counter()
    total_inclusion_counts = Counter()
    for task in tasks:
        total_counts.update(task["summary"]["status_counts"])
        total_claim_counts.update(task["summary"]["claim_feasibility_counts"])
        total_inclusion_counts.update(task["summary"]["sweep_inclusion_counts"])
    return {
        "schema_version": ALL_FEASIBLE_SWEEP_PREFLIGHT_SCHEMA_VERSION,
        "scope": scope,
        "leaderboard_ids": list(ids),
        "task_count": len(tasks),
        "candidate_count": sum(task["summary"]["candidate_count"] for task in tasks),
        "status_counts": dict(sorted(total_counts.items())),
        "claim_feasibility_counts": dict(sorted(total_claim_counts.items())),
        "sweep_inclusion_counts": dict(sorted(total_inclusion_counts.items())),
        "execution_policy": (
            "No tools are executed by this preflight. Real execution requires a "
            "separate reviewed manifest, explicit user confirmation, dependency "
            "audit, claim/scorer gates, and the controlled executor."
        ),
        "sweep_inclusion_policy": (
            "A reviewed execution manifest should include primary_claim_scoring "
            "rows first and may include secondary_route_or_retained_metric rows "
            "as separate route/bounded evidence. Secondary rows must not be mixed "
            "into paper-best win claims."
        ),
        "claim_boundary_note": (
            "claim_scoring_ready means the current runner/scorer path appears "
            "eligible for post-run claim gates; it is not a paper-best win."
        ),
        "paper_target_leakage_policy": (
            "Paper target values remain post-run evaluation data and must not be "
            "used for a priori tool selection or parameter search."
        ),
        "recommended_safe_parallelism": {
            "representative5_initial": (
                "Run at most 2 datasets in parallel after approval; within each "
                "dataset run one heavy tool at a time and at most two standard "
                "tools at a time."
            ),
            "rtx4090_note": (
                "GPU-heavy tools should reserve the RTX4090 exclusively until "
                "their memory behavior is observed on the full dataset."
            ),
        },
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "would_update_selection": False,
        "tasks": tasks,
    }


def render_all_feasible_sweep_preflight_markdown(payload: dict[str, Any]) -> str:
    """Render a compact review document for the all-feasible preflight."""

    lines = [
        "# Agent Runtime All-Feasible Sweep Preflight",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- scope: `{payload['scope']}`",
        f"- tasks: `{payload['task_count']}`",
        f"- candidates: `{payload['candidate_count']}`",
        f"- status counts: `{payload['status_counts']}`",
        f"- claim feasibility counts: `{payload['claim_feasibility_counts']}`",
        f"- sweep inclusion counts: `{payload['sweep_inclusion_counts']}`",
        f"- execution policy: {payload['execution_policy']}",
        f"- sweep inclusion policy: {payload['sweep_inclusion_policy']}",
        f"- claim boundary: {payload['claim_boundary_note']}",
        f"- leakage policy: {payload['paper_target_leakage_policy']}",
        "",
        "## Task Summary",
        "",
        "| leaderboard | function | candidates | runnable now | primary claim | secondary route/retained | status counts |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for task in payload.get("tasks") or []:
        summary = task["summary"]
        lines.append(
            "| `{leaderboard}` | `{function}` | {candidates} | {runnable} | {primary} | {secondary} | `{counts}` |".format(
                leaderboard=task["leaderboard_id"],
                function=task["function"],
                candidates=summary["candidate_count"],
                runnable=summary["runnable_now_count"],
                primary=summary["primary_claim_scoring_count"],
                secondary=summary["secondary_route_or_retained_metric_count"],
                counts=summary["status_counts"],
            )
        )

    lines.extend(["", "## Candidate Matrix", ""])
    for task in payload.get("tasks") or []:
        lines.extend(
            [
                f"### {task['leaderboard_id']}",
                "",
                "| tool | runtime tool | status | sweep inclusion | claim feasibility | top4 | blocker summary |",
                "|---|---|---|---|---|---:|---|",
            ]
        )
        for candidate in task.get("candidates") or []:
            blockers = "; ".join(candidate.get("blockers") or [])
            resources = candidate.get("required_resources") or []
            if resources:
                blockers = blockers + ("; " if blockers else "") + "; ".join(
                    f"requires {item.get('resource')} at {item.get('path')}"
                    for item in resources
                )
            lines.append(
                "| `{tool}` | `{runtime}` | `{status}` | `{inclusion}` | `{claim}` | {top4} | {blockers} |".format(
                    tool=candidate["tool_id"],
                    runtime=candidate["runtime_tool_id"],
                    status=candidate["status"],
                    inclusion=candidate["sweep_inclusion"],
                    claim=candidate["claim_feasibility"],
                    top4=str(candidate["existing_top4_candidate"]).lower(),
                    blockers=blockers or "",
                )
            )
        lines.append("")

    lines.extend(
        [
            "## Execution Notes",
            "",
            "- This file is not an execution manifest and must not be passed directly to the executor.",
            "- This file does not update selector order, retained manifests, or paper-claim gates.",
            "- Build a reviewed execution manifest from `runnable_now` rows only, then run the normal dependency/preflight gates.",
            "- Keep route-only, retained-prediction, proxy, and paper-claim-ready rows separate in all reports.",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def write_all_feasible_sweep_preflight(
    *,
    dataset_metric_audit: dict[str, Any],
    agent_tool_gap_matrix: dict[str, Any],
    execution_manifest: dict[str, Any],
    out_json: str | Path,
    out_md: str | Path,
    scope: str = "representative5",
    leaderboard_ids: list[str] | None = None,
    root: Path | str = Path("."),
    output_root: str = DEFAULT_OUTPUT_ROOT,
) -> dict[str, Any]:
    payload = build_all_feasible_sweep_preflight(
        dataset_metric_audit=dataset_metric_audit,
        agent_tool_gap_matrix=agent_tool_gap_matrix,
        execution_manifest=execution_manifest,
        scope=scope,
        leaderboard_ids=leaderboard_ids,
        root=root,
        output_root=output_root,
    )
    json_path = Path(out_json)
    md_path = Path(out_md)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    md_path.write_text(
        render_all_feasible_sweep_preflight_markdown(payload),
        encoding="utf-8",
    )
    return payload
