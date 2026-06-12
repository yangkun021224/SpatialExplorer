"""Build an isolated representative top-N real-run input package."""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.partial_run_command_audit import (
    build_partial_run_command_audit,
)
from spatial_explorer.agent_runtime.partial_run_readiness import (
    build_partial_run_readiness_preview,
)
from spatial_explorer.agent_runtime.preflight_gate import build_real_run_preflight_gate
from spatial_explorer.agent_runtime.scoring_arbitration_gate import (
    build_scoring_arbitration_gate,
)


REPRESENTATIVE_TOPN_PACKAGE_SCHEMA_VERSION = "agent_runtime_representative_topn_package.v1"
DEFAULT_REPRESENTATIVE_LEADERBOARD_IDS = (
    "sdd_dlpfc_12_slices_crossbenchmark",
    "svg_01_10x_visium_mouse_brain",
    "celltype_merfish_hypothalamic",
    "deconv_seqfish_figure3a",
    "cci_mosta_s37b_detail",
)
DEFAULT_REPRESENTATIVE_OUTPUT_ROOT = (
    "outputs/agent_runtime_representative_top4_20260611/candidate_outputs"
)


@dataclass(frozen=True)
class RepresentativeTopNPackage:
    package_id: str
    representative_ids: list[str]
    output_root: str
    execution_manifest: dict[str, Any]
    scoring_gate: dict[str, Any]
    confirmed_preflight_gate: dict[str, Any]
    partial_run_readiness: dict[str, Any]
    partial_run_command_audit: dict[str, Any]
    consistency_audit: dict[str, Any]
    source_paths: dict[str, str]
    top_n: int = 4
    source_scope: str = "active9_subset"
    selection_source: str = "static_prior"
    formal_active9_execution: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": REPRESENTATIVE_TOPN_PACKAGE_SCHEMA_VERSION,
            "package_id": self.package_id,
            "source_scope": self.source_scope,
            "selection_source": self.selection_source,
            "formal_active9_execution": self.formal_active9_execution,
            "top_n": self.top_n,
            "representative_ids": list(self.representative_ids),
            "task_count": len(self.execution_manifest.get("tasks") or []),
            "command_count": sum(
                len(task.get("planned_commands") or [])
                for task in self.execution_manifest.get("tasks") or []
            ),
            "candidate_count": sum(
                int(task.get("candidate_count") or 0)
                for task in self.execution_manifest.get("tasks") or []
            ),
            "output_root": self.output_root,
            "source_paths": dict(self.source_paths),
            "execution_manifest": copy.deepcopy(self.execution_manifest),
            "scoring_gate": copy.deepcopy(self.scoring_gate),
            "confirmed_preflight_gate": copy.deepcopy(self.confirmed_preflight_gate),
            "partial_run_readiness": copy.deepcopy(self.partial_run_readiness),
            "partial_run_command_audit": copy.deepcopy(self.partial_run_command_audit),
            "consistency_audit": copy.deepcopy(self.consistency_audit),
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
        }


def _schema(payload: dict[str, Any], expected: str, *, label: str) -> None:
    actual = payload.get("schema_version")
    if actual != expected:
        raise ValueError(f"{label} schema_version={actual!r}; expected {expected!r}")


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _status_counts(tasks: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for task in tasks:
        status = str(task.get(key) or "")
        if status:
            counts[status] = counts.get(status, 0) + 1
    return dict(sorted(counts.items()))


def _execution_signatures(task: dict[str, Any]) -> list[tuple[int, str, str]]:
    return [
        (
            int(command.get("rank") or 0),
            str(command.get("tool_id") or ""),
            str(command.get("runtime_tool_id") or ""),
        )
        for command in task.get("planned_commands") or []
    ]


def _scoring_signatures(task: dict[str, Any]) -> list[tuple[int, str, str]]:
    return [
        (
            int(candidate.get("rank") or 0),
            str(candidate.get("tool_id") or ""),
            str(candidate.get("runtime_tool_id") or ""),
        )
        for candidate in task.get("scoring_candidates") or []
    ]


def _replace_out_dir(argv: list[Any], out_dir: str) -> list[Any]:
    updated: list[str] = []
    skip_next = False
    for item in [str(value) for value in argv]:
        if skip_next:
            skip_next = False
            continue
        if item == "--out-dir":
            skip_next = True
            continue
        updated.append(item)
    updated.extend(["--out-dir", out_dir])
    return updated


def _rewrite_command_out_dir(
    command: dict[str, Any],
    *,
    leaderboard_id: str,
    output_root: str,
) -> dict[str, Any]:
    updated = copy.deepcopy(command)
    rank = int(updated.get("rank") or 0)
    tool_id = str(updated.get("tool_id") or "")
    out_dir = (Path(output_root) / leaderboard_id / f"rank{rank:02d}_{tool_id}").as_posix()
    updated["out_dir"] = out_dir
    updated["command_argv"] = _replace_out_dir(updated.get("command_argv") or [], out_dir)
    updated["would_execute"] = False
    updated["executes_tools"] = False
    return updated


def _filter_execution_manifest(
    execution_manifest: dict[str, Any],
    *,
    representative_ids: list[str],
    output_root: str,
    top_n: int,
    source_execution_path: str | Path,
) -> dict[str, Any]:
    tasks_by_id = _tasks_by_id(execution_manifest)
    missing = [leaderboard_id for leaderboard_id in representative_ids if leaderboard_id not in tasks_by_id]
    if missing:
        raise ValueError(f"representative task(s) missing from execution manifest: {missing}")

    tasks: list[dict[str, Any]] = []
    for leaderboard_id in representative_ids:
        task = copy.deepcopy(tasks_by_id[leaderboard_id])
        commands = [
            _rewrite_command_out_dir(
                command,
                leaderboard_id=leaderboard_id,
                output_root=output_root,
            )
            for command in task.get("planned_commands") or []
            if int(command.get("rank") or 0) <= top_n
        ]
        if len(commands) != top_n:
            raise ValueError(
                f"{leaderboard_id} has {len(commands)} planned commands in top{top_n}; expected {top_n}"
            )
        task["planned_commands"] = commands
        task["candidate_count"] = len(commands)
        task["executes_tools"] = False
        tasks.append(task)

    filtered = {
        **copy.deepcopy(execution_manifest),
        "generated_from": Path(source_execution_path).as_posix(),
        "task_count": len(tasks),
        "command_count": sum(len(task.get("planned_commands") or []) for task in tasks),
        "status_counts": _status_counts(tasks, "manifest_status"),
        "would_execute": False,
        "executes_tools": False,
        "tasks": tasks,
    }
    return filtered


def _assert_source_scoring_matches_execution(
    execution_manifest: dict[str, Any],
    scoring_gate: dict[str, Any],
    *,
    representative_ids: list[str],
    top_n: int,
) -> None:
    execution_by_id = _tasks_by_id(execution_manifest)
    scoring_by_id = _tasks_by_id(scoring_gate)
    for leaderboard_id in representative_ids:
        scoring_task = scoring_by_id.get(leaderboard_id)
        if scoring_task is None:
            raise ValueError(f"{leaderboard_id} missing from scoring gate")
        execution_signatures = [
            signature
            for signature in _execution_signatures(execution_by_id[leaderboard_id])
            if signature[0] <= top_n
        ]
        scoring_signatures = [
            signature
            for signature in _scoring_signatures(scoring_task)
            if signature[0] <= top_n
        ]
        if execution_signatures != scoring_signatures:
            raise ValueError(
                f"{leaderboard_id} execution/scoring candidate mismatch: "
                f"{execution_signatures!r} != {scoring_signatures!r}"
            )


def _filter_consistency_audit(
    consistency_audit: dict[str, Any],
    *,
    representative_ids: list[str],
    source_consistency_path: str | Path,
) -> dict[str, Any]:
    tasks_by_id = _tasks_by_id(consistency_audit)
    tasks = [copy.deepcopy(tasks_by_id[leaderboard_id]) for leaderboard_id in representative_ids]
    issue_counts: dict[str, int] = {}
    for issue in consistency_audit.get("global_issues") or []:
        issue_type = str(issue.get("issue_type") or "")
        if issue_type:
            issue_counts[issue_type] = issue_counts.get(issue_type, 0) + 1
    for task in tasks:
        for issue in task.get("issues") or []:
            issue_type = str(issue.get("issue_type") or "")
            if issue_type:
                issue_counts[issue_type] = issue_counts.get(issue_type, 0) + 1
    failed = any(
        str(issue.get("severity") or "") == "error"
        for issue in consistency_audit.get("global_issues") or []
    ) or any(
        str(issue.get("severity") or "") == "error"
        for task in tasks
        for issue in task.get("issues") or []
    )
    return {
        **copy.deepcopy(consistency_audit),
        "audit_status": "failed" if failed else "passed",
        "source_paths": {
            **dict(consistency_audit.get("source_paths") or {}),
            "representative_subset_source": Path(source_consistency_path).as_posix(),
        },
        "task_count": len(tasks),
        "status_counts": _status_counts(tasks, "status"),
        "issue_counts": dict(sorted(issue_counts.items())),
        "would_execute": False,
        "would_score": False,
        "executes_tools": False,
        "tasks": tasks,
    }


def _passed_subset_dependency_audit() -> dict[str, Any]:
    return {
        "schema_version": "agent_runtime_artifact_dependency_audit.v1",
        "audit_status": "passed",
        "error_counts": {},
        "warning_counts": {},
        "records": [],
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "would_update_selection": False,
    }


def _selection_source(execution_manifest: dict[str, Any]) -> str:
    if execution_manifest.get("llm_ranking_overlay_source"):
        return "llm_overlay"
    return "static_prior"


def build_representative_topn_package(
    *,
    execution_manifest: dict[str, Any],
    scoring_gate: dict[str, Any],
    consistency_audit: dict[str, Any],
    representative_ids: list[str] | tuple[str, ...] = DEFAULT_REPRESENTATIVE_LEADERBOARD_IDS,
    output_root: str | Path = DEFAULT_REPRESENTATIVE_OUTPUT_ROOT,
    top_n: int = 4,
    source_execution_path: str | Path = "docs/leaderboard10_20260609/agent_runtime_execution_manifest.v1.json",
    source_scoring_path: str | Path = "docs/leaderboard10_20260609/agent_runtime_scoring_arbitration_gate.v1.json",
    source_consistency_path: str | Path = "docs/leaderboard10_20260609/agent_runtime_consistency_audit.v1.json",
    repo_root: str | Path | None = None,
) -> RepresentativeTopNPackage:
    """Create an isolated representative top-N package without running tools."""

    _schema(
        execution_manifest,
        "agent_runtime_execution_manifest.v1",
        label="execution_manifest",
    )
    _schema(
        scoring_gate,
        "agent_runtime_scoring_arbitration_gate.v1",
        label="scoring_gate",
    )
    _schema(
        consistency_audit,
        "agent_runtime_consistency_audit.v1",
        label="consistency_audit",
    )
    ids = [str(item) for item in representative_ids]
    if not ids:
        raise ValueError("representative_ids must not be empty")
    if top_n < 1:
        raise ValueError("top_n must be >= 1")

    _assert_source_scoring_matches_execution(
        execution_manifest,
        scoring_gate,
        representative_ids=ids,
        top_n=top_n,
    )
    output_root_text = Path(output_root).as_posix()
    selection_source = _selection_source(execution_manifest)
    filtered_execution = _filter_execution_manifest(
        execution_manifest,
        representative_ids=ids,
        output_root=output_root_text,
        top_n=top_n,
        source_execution_path=source_execution_path,
    )
    filtered_execution["selection_source"] = selection_source
    rebuilt_scoring = build_scoring_arbitration_gate(
        filtered_execution,
        source_path=source_execution_path,
    ).to_dict()
    filtered_consistency = _filter_consistency_audit(
        consistency_audit,
        representative_ids=ids,
        source_consistency_path=source_consistency_path,
    )
    preflight = build_real_run_preflight_gate(
        execution_manifest=filtered_execution,
        scoring_gate=rebuilt_scoring,
        consistency_audit=filtered_consistency,
        artifact_dependency_audit=_passed_subset_dependency_audit(),
        user_confirmed=True,
    ).to_dict()
    readiness = build_partial_run_readiness_preview(
        execution_manifest=filtered_execution,
        preflight_gate=preflight,
    ).to_dict()
    command_audit = build_partial_run_command_audit(
        execution_manifest=filtered_execution,
        preflight_gate=preflight,
        repo_root=repo_root,
        output_root=output_root_text,
    ).to_dict()

    return RepresentativeTopNPackage(
        package_id=f"representative_top{top_n}",
        top_n=top_n,
        selection_source=selection_source,
        representative_ids=ids,
        output_root=output_root_text,
        execution_manifest=filtered_execution,
        scoring_gate=rebuilt_scoring,
        confirmed_preflight_gate=preflight,
        partial_run_readiness=readiness,
        partial_run_command_audit=command_audit,
        consistency_audit=filtered_consistency,
        source_paths={
            "execution_manifest": Path(source_execution_path).as_posix(),
            "scoring_gate": Path(source_scoring_path).as_posix(),
            "consistency_audit": Path(source_consistency_path).as_posix(),
            "selection_source": selection_source,
            "llm_ranking_overlay_source": str(
                execution_manifest.get("llm_ranking_overlay_source") or ""
            ),
        },
    )
