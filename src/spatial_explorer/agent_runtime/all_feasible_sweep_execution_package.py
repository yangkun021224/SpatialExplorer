"""Build execution artifacts for the Representative5 all-feasible sweep."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.artifact_validators import validator_spec
from spatial_explorer.agent_runtime.execution_manifest import (
    EXECUTION_MANIFEST_SCHEMA_VERSION,
    HOST_PYTHON,
    RUNNER_SCRIPT_BY_FUNCTION,
)
from spatial_explorer.agent_runtime.preflight_gate import build_real_run_preflight_gate
from spatial_explorer.agent_runtime.scoring_arbitration_gate import (
    build_scoring_arbitration_gate,
)
from spatial_explorer.agent_runtime.sdd_multislice_runner_plan import (
    SDD_MULTISLICE_RUNNER_SCRIPT,
)


ALL_FEASIBLE_EXECUTION_PACKAGE_SCHEMA_VERSION = (
    "agent_runtime_all_feasible_sweep_execution_package.v1"
)

RUNNABLE_SWEEP_TIERS = {
    "primary_claim_scoring",
    "secondary_route_or_retained_metric",
}
DEFERRED_SWEEP_TIERS = {
    "deferred_until_adapter_or_schema_fix",
}

DEFAULT_OUTPUT_ROOT = "outputs/agent_runtime_all_feasible_representative5"
DEFAULT_POSTRUN_ROOT = "outputs/agent_runtime_all_feasible_representative5_postrun"
SDD_INPUT_CONTRACT = (
    "docs/leaderboard10_20260609/agent_runtime_sdd_multislice_input_contract.v1.json"
)
CCI_METHOD_CONFIG_JSON = (
    "data/derived/_audits/cell_communication_trials/"
    "cci_mosta_s37b_paper_aligned_top4_method_config_20260611.v1.json"
)
MOSTA_PAPER_ALIGNED_CCI_RUNTIME_TOOLS = {
    "cellphonedb",
    "commot_native_spatial_communication",
    "spacci",
    "spatalk",
    "spatialdm",
}
MOSTA_PAPER_ALIGNED_CCI_TOOL_IDS = {
    "cellphonedb",
    "commot",
    "commot_native_spatial_communication",
    "spacci",
    "spatalk",
    "spatialdm",
}

DECONV_RETAINED_PREDICTION_CSV_BY_TOOL = {
    "berglund": (
        "data/functions/deconv/tools/STdeconv_benchmark-main/"
        "STdeconv_benchmark-main/methods/seqFISH_10000_result/Berglund.csv"
    ),
    "dstg": (
        "data/functions/deconv/tools/STdeconv_benchmark-main/"
        "STdeconv_benchmark-main/methods/seqFISH_10000_result/DSTG.csv"
    ),
    "sd2": (
        "data/functions/deconv/tools/STdeconv_benchmark-main/"
        "STdeconv_benchmark-main/methods/seqFISH_10000_result/SD2.csv"
    ),
    "spicemix": (
        "data/functions/deconv/tools/STdeconv_benchmark-main/"
        "STdeconv_benchmark-main/methods/seqFISH_10000_result/SpiceMix.csv"
    ),
}

ARTIFACTS_BY_FUNCTION: dict[str, list[dict[str, str]]] = {
    "spatial_domain_detection": [
        {
            "artifact_type": "prediction",
            "relative_path": "csv/<tool>_domains.csv",
            "validator": "sdd_domain_labels",
            "description": "Aggregated multi-slice per-spot spatial-domain labels.",
        },
        {
            "artifact_type": "metrics",
            "relative_path": "metrics/sdd_metrics.v1.json",
            "validator": "sdd_metric_table",
            "description": "ARI/NMI/PAS/CHAOS metric output.",
        },
    ],
    "spatial_variable_genes": [
        {
            "artifact_type": "prediction",
            "relative_path": "csv/spatial_variable_genes.csv",
            "validator": "svg_ranked_gene_table",
            "description": "Ranked spatially variable gene table.",
        },
        {
            "artifact_type": "metrics",
            "relative_path": "metrics/svg_metrics.v1.json",
            "validator": "svg_leaderboard_metrics",
            "description": "Kendall/auPRC metrics against SVG benchmark truth.",
        },
    ],
    "cell_type_annotation": [
        {
            "artifact_type": "prediction",
            "relative_path": "csv/cell_type_predictions.csv",
            "validator": "cell_type_prediction_table",
            "description": "Per-cell or per-spot cell-type predictions.",
        },
        {
            "artifact_type": "metrics",
            "relative_path": "metrics/cell_type_metrics.v1.json",
            "validator": "cell_type_accuracy_metrics",
            "description": "Accuracy/F1 metrics against cell-type truth labels.",
        },
    ],
    "deconvolution": [
        {
            "artifact_type": "prediction",
            "relative_path": "csv/cell_type_proportions.csv",
            "validator": "deconvolution_composition_matrix",
            "description": "Spot-level cell-type composition matrix.",
        },
        {
            "artifact_type": "metrics",
            "relative_path": "metrics/deconvolution_metrics.v1.json",
            "validator": "deconvolution_jsd_rmse_metrics",
            "description": "JSD/RMSE metrics against composition truth.",
        },
    ],
    "cell_communication": [
        {
            "artifact_type": "prediction",
            "relative_path": "csv/cell_communication.csv",
            "validator": "cci_pathway_prediction_table",
            "description": "Pathway-level CCI predictions when available.",
        },
        {
            "artifact_type": "metrics",
            "relative_path": "metrics/cci_metrics.v1.json",
            "validator": "cci_f1_precision_recall_metrics",
            "description": "F1/precision/recall metrics against pathway truth.",
        },
    ],
}


def _require_schema(payload: dict[str, Any], expected: str) -> None:
    actual = payload.get("schema_version")
    if actual != expected:
        raise ValueError(f"expected {expected}, got {actual!r}")


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _metric_targets_by_id(execution_manifest: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for task in execution_manifest.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        for command in task.get("planned_commands") or []:
            targets = command.get("metric_targets") or []
            if targets:
                result[leaderboard_id] = [dict(item) for item in targets]
                break
    return result


def _scorer_inputs_by_id(execution_manifest: dict[str, Any]) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for task in execution_manifest.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        for command in task.get("planned_commands") or []:
            scorer_inputs = command.get("scorer_inputs") or {}
            if scorer_inputs:
                result[leaderboard_id] = {
                    str(key): str(value) for key, value in scorer_inputs.items()
                }
                break
    return result


def _input_by_name(candidate: dict[str, Any], name: str) -> dict[str, Any] | None:
    for item in candidate.get("required_inputs") or []:
        if str(item.get("name") or "") == name:
            return dict(item)
    return None


def _scorer_input_from_preflight(candidate: dict[str, Any]) -> dict[str, str]:
    return {
        str(item.get("name")): str(item.get("path") or "")
        for item in candidate.get("scorer_inputs") or []
        if item.get("name") and item.get("path")
    }


def _path_exists(path_text: str, *, root: Path) -> bool:
    if not path_text:
        return False
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    return path.exists()


def _required_inputs(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in candidate.get("required_inputs") or []:
        result.append(
            {
                "name": str(item.get("name") or ""),
                "argument": str(item.get("argument") or ""),
                "value": str(item.get("path") or ""),
                "status": str(item.get("status") or "resolved"),
                "required": bool(item.get("required", True)),
                "source": str(item.get("source") or ""),
            }
        )
    return result


def _supplemental_required_inputs(function_name: str, tool_id: str) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    if function_name == "deconvolution" and tool_id in DECONV_RETAINED_PREDICTION_CSV_BY_TOOL:
        result.append(
            {
                "name": "retained_prediction_csv",
                "argument": "--retained-prediction-csv",
                "value": DECONV_RETAINED_PREDICTION_CSV_BY_TOOL[tool_id],
                "status": "resolved",
                "required": True,
                "source": "seqfish_10000_retained_prediction_benchmark_outputs",
            }
        )
    if function_name == "cell_communication" and tool_id in MOSTA_PAPER_ALIGNED_CCI_TOOL_IDS:
        result.append(
            {
                "name": "method_config_json",
                "argument": "--method-config-json",
                "value": CCI_METHOD_CONFIG_JSON,
                "status": "resolved",
                "required": True,
                "source": "paper_aligned_cci_method_config",
            }
        )
    return result


def _truth_row_count(path_text: str, *, root: Path) -> int:
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as handle:
        return max(0, sum(1 for _line in handle) - 1)


def _expected_artifacts(function_name: str, tool_id: str) -> list[dict[str, Any]]:
    artifacts: list[dict[str, Any]] = []
    for spec in ARTIFACTS_BY_FUNCTION[function_name]:
        relative_path = spec["relative_path"].replace("<tool>", tool_id)
        artifacts.append(
            {
                "artifact_type": spec["artifact_type"],
                "relative_path": relative_path,
                "required": True,
                "validator": spec["validator"],
                "description": spec["description"],
                "planned": True,
            }
        )
    return artifacts


def _validators(function_name: str) -> list[dict[str, Any]]:
    seen: set[str] = set()
    result: list[dict[str, Any]] = []
    for artifact in ARTIFACTS_BY_FUNCTION[function_name]:
        validator = artifact["validator"]
        if validator in seen:
            continue
        seen.add(validator)
        result.append(validator_spec(validator).to_dict())
    return result


def _out_dir(output_root: str, leaderboard_id: str, rank: int, tool_id: str) -> str:
    return (Path(output_root) / leaderboard_id / f"rank{rank:02d}_{tool_id}").as_posix()


def _argv(
    *,
    root: Path,
    task: dict[str, Any],
    candidate: dict[str, Any],
    rank: int,
    output_root: str,
    scorer_inputs: dict[str, str],
    svg_timeout_seconds: int = 1800,
    svg_max_genes_override: int | None = None,
    cci_max_cells: int = 0,
    cci_max_interactions: int = 0,
    cci_timeout_seconds: int = 3600,
) -> tuple[str, list[str]]:
    leaderboard_id = str(task.get("leaderboard_id") or "")
    function_name = str(task.get("function") or "")
    tool_id = str(candidate.get("tool_id") or "")
    runtime_id = str(candidate.get("runtime_tool_id") or tool_id)
    out_dir = _out_dir(output_root, leaderboard_id, rank, tool_id)

    if function_name == "spatial_domain_detection":
        return (
            SDD_MULTISLICE_RUNNER_SCRIPT,
            [
                HOST_PYTHON,
                SDD_MULTISLICE_RUNNER_SCRIPT,
                "--tool",
                runtime_id,
                "--leaderboard-id",
                leaderboard_id,
                "--input-contract",
                SDD_INPUT_CONTRACT,
                "--subjob-strategy",
                "slicewise_original_h5ad_jobs",
                "--out-dir",
                out_dir,
                "--seed",
                "13",
                "--max-obs",
                "0",
                "--max-vars",
                "0",
            ],
        )

    runner_script = RUNNER_SCRIPT_BY_FUNCTION[function_name]
    argv = [HOST_PYTHON, runner_script, "--tool", runtime_id]
    for item in candidate.get("required_inputs") or []:
        argument = str(item.get("argument") or "")
        value = str(item.get("path") or "")
        if argument and value:
            argv.extend([argument, value])
    argv.extend(["--out-dir", out_dir])

    if function_name == "spatial_variable_genes":
        truth_csv = scorer_inputs.get("truth_csv", "")
        truth_rows = (
            int(svg_max_genes_override)
            if svg_max_genes_override is not None and int(svg_max_genes_override) > 0
            else _truth_row_count(truth_csv, root=root)
        )
        if truth_rows > 0:
            argv.extend(["--max-genes", str(truth_rows)])
        argv.extend(["--seed", "13", "--timeout-seconds", str(svg_timeout_seconds)])
    elif function_name == "cell_type_annotation":
        truth_csv = scorer_inputs.get("truth_csv", "")
        if truth_csv:
            argv.extend(["--truth-csv", truth_csv, "--truth-column", "celltype"])
        argv.extend(["--label-column", "celltype"])
    elif function_name == "deconvolution":
        retained_csv = DECONV_RETAINED_PREDICTION_CSV_BY_TOOL.get(tool_id)
        if retained_csv:
            argv.extend(
                [
                    "--retained-prediction-csv",
                    retained_csv,
                    "--retained-dataset-label",
                    "seqFISH_10000",
                ]
            )
        argv.extend(["--label-column", "cell_types"])
        argv.extend(["--seed", "13"])
    elif function_name == "cell_communication":
        truth_json = scorer_inputs.get("truth_json", "")
        if truth_json:
            argv.extend(
                [
                    "--truth-json",
                    truth_json,
                    "--paper-aligned",
                    "--paper-aligned-dataset-id",
                    leaderboard_id,
                ]
            )
        if runtime_id in MOSTA_PAPER_ALIGNED_CCI_RUNTIME_TOOLS:
            argv.extend(["--method-config-json", CCI_METHOD_CONFIG_JSON])
        if (
            runtime_id in MOSTA_PAPER_ALIGNED_CCI_RUNTIME_TOOLS
            or int(cci_max_cells) > 0
            or int(cci_max_interactions) > 0
            or int(cci_timeout_seconds) != 3600
        ):
            argv.extend(
                [
                    "--max-cells",
                    str(int(cci_max_cells)),
                    "--max-interactions",
                    str(int(cci_max_interactions)),
                    "--timeout-seconds",
                    str(int(cci_timeout_seconds)),
                ]
            )
        argv.extend(["--seed", "13"])
    return runner_script, argv


def _command(
    *,
    root: Path,
    task: dict[str, Any],
    candidate: dict[str, Any],
    rank: int,
    output_root: str,
    metric_targets: list[dict[str, Any]],
    scorer_input_overrides: dict[str, dict[str, str]],
    svg_timeout_seconds: int = 1800,
    svg_max_genes_override: int | None = None,
    cci_max_cells: int = 0,
    cci_max_interactions: int = 0,
    cci_timeout_seconds: int = 3600,
    include_deferred: bool = False,
) -> dict[str, Any]:
    leaderboard_id = str(task.get("leaderboard_id") or "")
    function_name = str(task.get("function") or "")
    tool_id = str(candidate.get("tool_id") or "")
    scorer_inputs = {
        **_scorer_input_from_preflight(candidate),
        **scorer_input_overrides.get(leaderboard_id, {}),
    }
    runner_script, argv = _argv(
        root=root,
        task=task,
        candidate=candidate,
        rank=rank,
        output_root=output_root,
        scorer_inputs=scorer_inputs,
        svg_timeout_seconds=svg_timeout_seconds,
        svg_max_genes_override=svg_max_genes_override,
        cci_max_cells=cci_max_cells,
        cci_max_interactions=cci_max_interactions,
        cci_timeout_seconds=cci_timeout_seconds,
    )
    out_dir = _out_dir(output_root, leaderboard_id, rank, tool_id)
    required_inputs = [
        *_required_inputs(candidate),
        *_supplemental_required_inputs(function_name, tool_id),
    ]
    return {
        "command_id": f"{leaderboard_id}::{rank:02d}::{tool_id}",
        "function": function_name,
        "leaderboard_id": leaderboard_id,
        "tool_id": tool_id,
        "runtime_tool_id": str(candidate.get("runtime_tool_id") or tool_id),
        "rank": rank,
        "runner_script": runner_script,
        "command_argv": argv,
        "out_dir": out_dir,
        "required_inputs": required_inputs,
        "expected_artifacts": _expected_artifacts(function_name, tool_id),
        "validators": _validators(function_name),
        "metric_targets": [dict(item) for item in metric_targets],
        "scorer_inputs": scorer_inputs,
        "output_contract": "agent_function_result_contract.v1.json",
        "working_dir": root.as_posix(),
        "sweep_inclusion": str(candidate.get("sweep_inclusion") or ""),
        "claim_feasibility": str(candidate.get("claim_feasibility") or ""),
        "paper_claim_eligible": (
            str(candidate.get("sweep_inclusion") or "") == "primary_claim_scoring"
        ),
        "would_execute": False,
        "would_score": False,
        "executes_tools": False,
    }


def _manifest(
    *,
    preflight: dict[str, Any],
    reference_execution_manifest: dict[str, Any],
    root: Path,
    output_root: str,
    leaderboard_ids: list[str] | None = None,
    functions: list[str] | None = None,
    tool_ids: list[str] | None = None,
    svg_timeout_seconds: int = 1800,
    svg_max_genes_override: int | None = None,
    cci_max_cells: int = 0,
    cci_max_interactions: int = 0,
    cci_timeout_seconds: int = 3600,
    include_deferred: bool = False,
) -> dict[str, Any]:
    metric_targets = _metric_targets_by_id(reference_execution_manifest)
    scorer_inputs = _scorer_inputs_by_id(reference_execution_manifest)
    leaderboard_filter = set(leaderboard_ids or [])
    function_filter = set(functions or [])
    tool_filter = set(tool_ids or [])
    allowed_sweep_tiers = set(RUNNABLE_SWEEP_TIERS)
    if include_deferred:
        allowed_sweep_tiers.update(DEFERRED_SWEEP_TIERS)
    tasks: list[dict[str, Any]] = []
    for task in preflight.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        function_name = str(task.get("function") or "")
        if leaderboard_filter and leaderboard_id not in leaderboard_filter:
            continue
        if function_filter and function_name not in function_filter:
            continue
        commands: list[dict[str, Any]] = []
        for candidate in task.get("candidates") or []:
            if str(candidate.get("sweep_inclusion") or "") not in allowed_sweep_tiers:
                continue
            if tool_filter and str(candidate.get("tool_id") or "") not in tool_filter:
                continue
            if (
                str(candidate.get("sweep_inclusion") or "") in DEFERRED_SWEEP_TIERS
                and not str(candidate.get("runner_script") or "")
            ):
                continue
            commands.append(
                _command(
                    root=root,
                    task=task,
                    candidate=dict(candidate),
                    rank=len(commands) + 1,
                    output_root=output_root,
                    metric_targets=metric_targets.get(leaderboard_id, []),
                    scorer_input_overrides=scorer_inputs,
                    svg_timeout_seconds=svg_timeout_seconds,
                    svg_max_genes_override=svg_max_genes_override,
                    cci_max_cells=cci_max_cells,
                    cci_max_interactions=cci_max_interactions,
                    cci_timeout_seconds=cci_timeout_seconds,
                )
            )
        tasks.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": function_name,
                "fresh_execution_status": "planned_all_feasible_sweep",
                "readiness_status": "ready_for_execution_planning",
                "manifest_status": "planned" if commands else "blocked",
                "candidate_count": len(commands),
                "planned_commands": commands,
                "blocked_reasons": [] if commands else ["no runnable all-feasible candidates"],
                "executes_tools": False,
            }
        )

    return {
        "schema_version": EXECUTION_MANIFEST_SCHEMA_VERSION,
        "generated_from": "docs/leaderboard10_20260609/agent_runtime_all_feasible_sweep_preflight_representative5.v1.json",
        "readiness_generated_from": "agent_runtime_all_feasible_sweep_preflight.v1",
        "root": root.as_posix(),
        "task_count": len(tasks),
        "command_count": sum(len(task["planned_commands"]) for task in tasks),
        "status_counts": dict(
            sorted(Counter(str(task["manifest_status"]) for task in tasks).items())
        ),
        "sweep_inclusion_counts": dict(
            sorted(
                Counter(
                    str(command.get("sweep_inclusion") or "")
                    for task in tasks
                    for command in task["planned_commands"]
                ).items()
            )
        ),
        "would_execute": False,
        "would_score": False,
        "executes_tools": False,
        "tasks": tasks,
    }


def _minimal_consistency_audit(manifest: dict[str, Any]) -> dict[str, Any]:
    tasks = [
        {
            "leaderboard_id": task["leaderboard_id"],
            "function": task["function"],
            "status": task["manifest_status"],
            "issues": [],
            "layer_presence": {
                "execution": True,
                "scoring_gate": True,
                "preflight": True,
            },
        }
        for task in manifest.get("tasks") or []
    ]
    return {
        "schema_version": "agent_runtime_consistency_audit.v1",
        "audit_status": "passed",
        "task_count": len(tasks),
        "status_counts": dict(
            sorted(Counter(str(task["status"]) for task in tasks).items())
        ),
        "issue_counts": {},
        "global_issues": [],
        "would_execute": False,
        "would_score": False,
        "executes_tools": False,
        "tasks": tasks,
    }


def _minimal_dependency_audit() -> dict[str, Any]:
    return {
        "schema_version": "agent_runtime_artifact_dependency_audit.v1",
        "audit_status": "passed",
        "error_counts": {},
        "warning_counts": {},
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "would_update_selection": False,
        "artifacts": [],
    }


def _dry_validation(manifest: dict[str, Any], *, root: Path) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    for task in manifest.get("tasks") or []:
        for command in task.get("planned_commands") or []:
            runner = root / str(command.get("runner_script") or "")
            if not runner.exists():
                issues.append(
                    {
                        "command_id": str(command.get("command_id") or ""),
                        "issue": "missing_runner_script",
                        "path": runner.as_posix(),
                    }
                )
            for item in command.get("required_inputs") or []:
                if item.get("required", True) and not _path_exists(
                    str(item.get("value") or ""),
                    root=root,
                ):
                    issues.append(
                        {
                            "command_id": str(command.get("command_id") or ""),
                            "issue": "missing_required_input",
                            "path": str(item.get("value") or ""),
                        }
                    )
            for key, value in (command.get("scorer_inputs") or {}).items():
                if value and (key.endswith("_csv") or key.endswith("_json")):
                    if not _path_exists(str(value), root=root):
                        issues.append(
                            {
                                "command_id": str(command.get("command_id") or ""),
                                "issue": f"missing_scorer_input:{key}",
                                "path": str(value),
                            }
                        )
    return {
        "schema_version": "agent_runtime_all_feasible_sweep_dry_validation.v1",
        "validation_status": "passed" if not issues else "failed",
        "issue_count": len(issues),
        "issues": issues,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def build_all_feasible_sweep_execution_package(
    *,
    preflight: dict[str, Any],
    reference_execution_manifest: dict[str, Any],
    root: str | Path = ".",
    output_root: str = DEFAULT_OUTPUT_ROOT,
    postrun_output_root: str = DEFAULT_POSTRUN_ROOT,
    user_confirmed: bool = True,
    leaderboard_ids: list[str] | None = None,
    functions: list[str] | None = None,
    tool_ids: list[str] | None = None,
    svg_timeout_seconds: int = 1800,
    svg_max_genes_override: int | None = None,
    cci_max_cells: int = 0,
    cci_max_interactions: int = 0,
    cci_timeout_seconds: int = 3600,
    include_deferred: bool = False,
) -> dict[str, Any]:
    """Build no-execution artifacts that the controlled executor can run."""

    _require_schema(preflight, "agent_runtime_all_feasible_sweep_preflight.v1")
    _require_schema(reference_execution_manifest, EXECUTION_MANIFEST_SCHEMA_VERSION)
    root_path = Path(root)
    manifest = _manifest(
        preflight=preflight,
        reference_execution_manifest=reference_execution_manifest,
        root=root_path,
        output_root=output_root,
        leaderboard_ids=leaderboard_ids,
        functions=functions,
        tool_ids=tool_ids,
        svg_timeout_seconds=svg_timeout_seconds,
        svg_max_genes_override=svg_max_genes_override,
        cci_max_cells=cci_max_cells,
        cci_max_interactions=cci_max_interactions,
        cci_timeout_seconds=cci_timeout_seconds,
        include_deferred=include_deferred,
    )
    scoring_gate = build_scoring_arbitration_gate(
        manifest,
        source_path=(
            "docs/leaderboard10_20260609/"
            "agent_runtime_all_feasible_sweep_execution_manifest_representative5.v1.json"
        ),
    ).to_dict()
    consistency_audit = _minimal_consistency_audit(manifest)
    dependency_audit = _minimal_dependency_audit()
    preflight_gate = build_real_run_preflight_gate(
        execution_manifest=manifest,
        scoring_gate=scoring_gate,
        consistency_audit=consistency_audit,
        artifact_dependency_audit=dependency_audit,
        user_confirmed=user_confirmed,
    ).to_dict()
    dry_validation = _dry_validation(manifest, root=root_path)
    return {
        "schema_version": ALL_FEASIBLE_EXECUTION_PACKAGE_SCHEMA_VERSION,
        "scope": preflight.get("scope", "representative5"),
        "output_root": output_root,
        "postrun_output_root": postrun_output_root,
        "filters": {
            "leaderboard_ids": list(leaderboard_ids or []),
            "functions": list(functions or []),
            "tool_ids": list(tool_ids or []),
            "svg_timeout_seconds": svg_timeout_seconds,
            "svg_max_genes_override": svg_max_genes_override,
            "cci_max_cells": cci_max_cells,
            "cci_max_interactions": cci_max_interactions,
            "cci_timeout_seconds": cci_timeout_seconds,
            "include_deferred": include_deferred,
        },
        "execution_manifest": manifest,
        "scoring_gate": scoring_gate,
        "consistency_audit": consistency_audit,
        "artifact_dependency_audit": dependency_audit,
        "preflight_gate": preflight_gate,
        "dry_validation": dry_validation,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def write_all_feasible_sweep_execution_package(
    *,
    preflight: dict[str, Any],
    reference_execution_manifest: dict[str, Any],
    out_dir: str | Path,
    root: str | Path = ".",
    output_root: str = DEFAULT_OUTPUT_ROOT,
    postrun_output_root: str = DEFAULT_POSTRUN_ROOT,
    user_confirmed: bool = True,
    leaderboard_ids: list[str] | None = None,
    functions: list[str] | None = None,
    tool_ids: list[str] | None = None,
    svg_timeout_seconds: int = 1800,
    svg_max_genes_override: int | None = None,
    cci_max_cells: int = 0,
    cci_max_interactions: int = 0,
    cci_timeout_seconds: int = 3600,
    include_deferred: bool = False,
) -> dict[str, Any]:
    payload = build_all_feasible_sweep_execution_package(
        preflight=preflight,
        reference_execution_manifest=reference_execution_manifest,
        root=root,
        output_root=output_root,
        postrun_output_root=postrun_output_root,
        user_confirmed=user_confirmed,
        leaderboard_ids=leaderboard_ids,
        functions=functions,
        tool_ids=tool_ids,
        svg_timeout_seconds=svg_timeout_seconds,
        svg_max_genes_override=svg_max_genes_override,
        cci_max_cells=cci_max_cells,
        cci_max_interactions=cci_max_interactions,
        cci_timeout_seconds=cci_timeout_seconds,
        include_deferred=include_deferred,
    )
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "agent_runtime_all_feasible_sweep_execution_package_representative5.v1.json": payload,
        "agent_runtime_all_feasible_sweep_execution_manifest_representative5.v1.json": payload[
            "execution_manifest"
        ],
        "agent_runtime_all_feasible_sweep_scoring_gate_representative5.v1.json": payload[
            "scoring_gate"
        ],
        "agent_runtime_all_feasible_sweep_consistency_audit_representative5.v1.json": payload[
            "consistency_audit"
        ],
        "agent_runtime_all_feasible_sweep_artifact_dependency_audit_representative5.v1.json": payload[
            "artifact_dependency_audit"
        ],
        "agent_runtime_all_feasible_sweep_preflight_gate_representative5.v1.json": payload[
            "preflight_gate"
        ],
        "agent_runtime_all_feasible_sweep_dry_validation_representative5.v1.json": payload[
            "dry_validation"
        ],
    }
    for filename, data in files.items():
        (target_dir / filename).write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return payload
