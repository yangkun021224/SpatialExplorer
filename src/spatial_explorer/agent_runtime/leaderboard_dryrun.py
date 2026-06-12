"""Build dry-run Agent runtime plans from selected leaderboard manifests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.task_contract import (
    AgentRuntimeDryRunPlan,
    CandidateToolPlan,
    FunctionTaskContract,
    MetricTarget,
    RequiredArtifact,
)
from spatial_explorer.agent_runtime.taxonomy import canonical_function
from spatial_explorer.agent_runtime.selection_policy import (
    REGISTRY_TOOL_ID,
    RUNNER_SUPPORTED_TOOLS,
    select_candidate_tools,
)
from spatial_explorer.agent_runtime.fresh_execution_status import (
    resolve_fresh_execution_status,
)

CONTRACT_RUNNER_TOOL_CHOICES = {
    function_name: set(tool_ids)
    for function_name, tool_ids in RUNNER_SUPPORTED_TOOLS.items()
}

_ARTIFACTS = {
    "spatial_domain_detection": [
        RequiredArtifact(
            artifact_type="prediction",
            relative_path="csv/<tool>_domains.csv",
            validator="sdd_domain_labels",
            description="Per-spot spatial-domain labels from each candidate tool.",
        ),
        RequiredArtifact(
            artifact_type="metrics",
            relative_path="metrics/sdd_metrics.v1.json",
            validator="sdd_metric_table",
            description="ARI/NMI/PAS/CHAOS-style metric output when ground truth is present.",
        ),
    ],
    "spatial_variable_genes": [
        RequiredArtifact(
            artifact_type="prediction",
            relative_path="csv/spatial_variable_genes.csv",
            validator="svg_ranked_gene_table",
            description="Ranked gene table with tool-specific score columns.",
        ),
        RequiredArtifact(
            artifact_type="metrics",
            relative_path="metrics/svg_metrics.v1.json",
            validator="svg_leaderboard_metrics",
            description="Kendall/auPRC metrics joined to paper target genes.",
        ),
    ],
    "cell_type_annotation": [
        RequiredArtifact(
            artifact_type="prediction",
            relative_path="csv/cell_type_predictions.csv",
            validator="cell_type_prediction_table",
            description="Per-cell or per-spot predicted labels with stable IDs.",
        ),
        RequiredArtifact(
            artifact_type="metrics",
            relative_path="metrics/cell_type_metrics.v1.json",
            validator="cell_type_accuracy_metrics",
            description="Accuracy/Macro-F1 style metrics when truth labels exist.",
        ),
    ],
    "deconvolution": [
        RequiredArtifact(
            artifact_type="prediction",
            relative_path="csv/cell_type_proportions.csv",
            validator="deconvolution_composition_matrix",
            description="Spot-level cell-type composition matrix.",
        ),
        RequiredArtifact(
            artifact_type="metrics",
            relative_path="metrics/deconvolution_metrics.v1.json",
            validator="deconvolution_jsd_rmse_metrics",
            description="JSD/RMSE metrics against spot-level composition ground truth.",
        ),
    ],
    "cell_communication": [
        RequiredArtifact(
            artifact_type="prediction",
            relative_path="csv/cell_communication.csv",
            validator="cci_interaction_table",
            description="Ligand-receptor or pathway-level interaction predictions.",
        ),
        RequiredArtifact(
            artifact_type="metrics",
            relative_path="metrics/cci_metrics.v1.json",
            validator="cci_f1_precision_recall_metrics",
            description="F1/precision/recall metrics against paper-aligned pathway truth.",
        ),
    ],
}


def _metric_targets(item: dict[str, Any]) -> list[MetricTarget]:
    paper_best = item.get("paper_best") or []
    targets: list[MetricTarget] = []
    if paper_best:
        for row in paper_best:
            targets.append(
                MetricTarget(
                    name=str(row.get("metric") or "unknown"),
                    direction=str(row.get("direction") or "unknown"),
                    paper_best_method=str(row.get("method") or ""),
                    paper_best_value=row.get("target_value"),
                    target_id=str(row.get("target_id") or ""),
                )
            )
    else:
        metrics = (item.get("target_summary") or {}).get("metrics") or {}
        for name in metrics:
            targets.append(MetricTarget(name=str(name), direction="unknown"))
    return targets


def _fresh_status_and_blockers(
    item: dict[str, Any],
    *,
    root: Path,
) -> tuple[str, list[str]]:
    return resolve_fresh_execution_status(item, root=root)


def _candidate_tools(
    item: dict[str, Any],
    function_name: str,
    status: str,
    top_n: int,
) -> list[CandidateToolPlan]:
    if status == "blocked":
        return []
    selected = select_candidate_tools(
        item,
        fresh_execution_status=status,
        top_n=top_n,
    )
    return [
        CandidateToolPlan(
            tool_id=candidate.tool_id,
            rank=candidate.rank,
            selection_reason=(
                "Agent runtime no-execution selector candidate; final execution "
                "still requires resource readiness and user-approved real run."
            ),
            expected_artifacts=[
                artifact.relative_path.replace("<tool>", candidate.tool_id)
                for artifact in _ARTIFACTS[function_name]
            ],
            runtime_tool_id=candidate.runtime_tool_id,
            registry_tool_id=REGISTRY_TOOL_ID.get(candidate.tool_id, candidate.tool_id),
            selector_score=candidate.selector_score,
            selector_rationale=candidate.selector_rationale,
            selection_source=candidate.selection_source,
            selection_basis=candidate.selection_basis,
            capability_audit=dict(candidate.capability_audit),
        )
        for candidate in selected
    ]


def _task_from_manifest_item(
    item: dict[str, Any],
    top_n: int,
    *,
    root: Path,
) -> FunctionTaskContract:
    function_name = canonical_function(str(item.get("function") or ""))
    fresh_status, blockers = _fresh_status_and_blockers(item, root=root)
    artifacts = list(_ARTIFACTS[function_name])
    return FunctionTaskContract(
        leaderboard_id=str(item.get("leaderboard_id") or ""),
        function=function_name,
        dataset_filter=dict(item.get("target_filter") or {}),
        target_file=str(item.get("target_file") or ""),
        paper_or_source=str(item.get("paper_or_source") or ""),
        metrics=_metric_targets(item),
        required_artifacts=artifacts,
        candidate_tools=_candidate_tools(item, function_name, fresh_status, top_n),
        source_agent_status=str(item.get("agent_status") or ""),
        fresh_execution_status=fresh_status,
        claim_boundary=str(item.get("claim_boundary") or ""),
        blockers=blockers,
        selection_reason=str(item.get("selection_reason") or ""),
    )


def build_leaderboard10_dry_run_plan(
    manifest_path: Path | str,
    *,
    top_n: int = 4,
    root: Path | str = Path("."),
) -> AgentRuntimeDryRunPlan:
    """Build a no-execution plan from `leaderboard10_manifest.v1.json`."""

    path = Path(manifest_path)
    root_path = Path(root)
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("leaderboards") or []
    tasks = [
        _task_from_manifest_item(item, top_n=top_n, root=root_path)
        for item in items
    ]
    return AgentRuntimeDryRunPlan(
        tasks=tasks,
        generated_from=str(path),
        top_n=top_n,
    )
