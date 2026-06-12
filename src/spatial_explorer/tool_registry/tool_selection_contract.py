"""Validated contract for DataProfile-backed tool selection reports.

This module intentionally does not execute tools and does not alter Planner
runtime behavior. It provides a small, typed boundary that future Planner
integration can consume safely.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

from spatial_explorer.runtime_tool_ids import runtime_tool_id


SUPPORTED_SCHEMA_VERSION = "tool_selection_report.dry_run.v1"

FUNCTION_REPORT_ALIASES: dict[str, tuple[str, ...]] = {
    "spatial_variable_genes": ("svg_detection",),
    "svg_detection": ("spatial_variable_genes",),
    "quality_control": ("preprocessing",),
    "preprocessing": ("quality_control",),
}


class ToolSelectionContractError(ValueError):
    """Raised when a tool_selection_report cannot be consumed safely."""


CORE5_DOCKER_ROUTES: dict[str, dict[str, str]] = {
    # Modern Python Core5 tools. This image intentionally keeps NumPy 1.26.x
    # because commot currently depends on removed NumPy 1.x aliases.
    "anndata": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "scanpy": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "squidpy": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "scrublet": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "gseapy": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "decoupler": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "tangram": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "cellphonedb": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "commot": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "spatialdm": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    "spanve": {"type": "docker", "image": "spatialexplorer/core5-python:latest"},
    # Legacy SVG tools need their own old Python/NumPy/SciPy stack.
    "spatialde": {
        "type": "docker",
        "image": "spatialexplorer/core5-python-legacy-svg:latest",
    },
    "somde": {
        "type": "docker",
        "image": "spatialexplorer/core5-python-legacy-svg:latest",
    },
    "scgco": {
        "type": "docker",
        "image": "spatialexplorer/core5-python-legacy-svg:latest",
    },
    "pygco": {
        "type": "docker",
        "image": "spatialexplorer/core5-python-legacy-svg:latest",
    },
    # R/Bioconductor plus CARD image.
    "gsva": {"type": "docker", "image": "spatialexplorer/core5-r-apt:latest"},
    "spatialexperiment": {
        "type": "docker",
        "image": "spatialexplorer/core5-r-apt:latest",
    },
    "nnsvg": {"type": "docker", "image": "spatialexplorer/core5-r-apt:latest"},
    "card": {"type": "docker", "image": "spatialexplorer/core5-r-apt:latest"},
    # Local Giotto suite image. The available main Giotto archive is 1.1.2.
    "giotto": {"type": "docker", "image": "spatialexplorer/core5-r-giotto:latest"},
    "giottoutils": {
        "type": "docker",
        "image": "spatialexplorer/core5-r-giotto:latest",
    },
    "giottoclass": {
        "type": "docker",
        "image": "spatialexplorer/core5-r-giotto:latest",
    },
    "giottovisuals": {
        "type": "docker",
        "image": "spatialexplorer/core5-r-giotto:latest",
    },
}


def core5_execution_route(tool_id: str) -> dict[str, str] | None:
    """Return the verified Core5 Docker route for a tool when known."""
    return CORE5_DOCKER_ROUTES.get(tool_id.strip().lower())


@dataclass(frozen=True)
class ToolSelectionCandidate:
    tool_id: str
    rank: int
    selector_score: float
    confidence: str
    expected_output_contract: str
    runtime_tool_id: str = ""
    rationale: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ToolSelectionCandidate":
        tool_id = str(data.get("tool_id") or "").strip()
        if not tool_id:
            raise ToolSelectionContractError("candidate missing tool_id")
        return cls(
            tool_id=tool_id,
            rank=int(data.get("rank") or 0),
            selector_score=float(data.get("selector_score") or 0.0),
            confidence=str(data.get("confidence") or ""),
            expected_output_contract=str(data.get("expected_output_contract") or ""),
            runtime_tool_id=runtime_tool_id(
                tool_id,
                data.get("runtime_tool_id"),
            ),
            rationale=[str(item) for item in data.get("rationale", []) or []],
            risks=[str(item) for item in data.get("risks", []) or []],
        )

    def to_scout_match_dict(self) -> dict[str, Any]:
        match = {
            "tool_id": self.tool_id,
            "id": self.tool_id,
            "runtime_tool_id": self.runtime_tool_id,
            "score": self.selector_score,
            "rank": self.rank,
            "confidence": self.confidence,
            "expected_output_contract": self.expected_output_contract,
            "rationale": self.rationale,
            "warnings": self.risks,
            "source": "tool_selection_report",
        }
        route = core5_execution_route(self.tool_id)
        if route is not None:
            match["execution_route"] = dict(route)
        return match


@dataclass(frozen=True)
class ToolSelectionFunctionReport:
    function: str
    status: str
    candidates: list[ToolSelectionCandidate] = field(default_factory=list)
    manual_review_tools: list[dict[str, Any]] = field(default_factory=list)
    blocked_tools: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ToolSelectionFunctionReport":
        function = str(data.get("function") or "").strip()
        if not function:
            raise ToolSelectionContractError("function_report missing function")
        candidates = [
            ToolSelectionCandidate.from_dict(item)
            for item in data.get("candidate_tools", []) or []
        ]
        candidates.sort(key=lambda item: (item.rank, -item.selector_score, item.tool_id))
        return cls(
            function=function,
            status=str(data.get("status") or "unknown"),
            candidates=candidates,
            manual_review_tools=list(data.get("manual_review_tools", []) or []),
            blocked_tools=list(data.get("blocked_tools", []) or []),
            warnings=[str(item) for item in data.get("warnings", []) or []],
        )

    def top_tool_ids(self, limit: int | None = None) -> list[str]:
        candidates = self.candidates if limit is None else self.candidates[:limit]
        return [candidate.tool_id for candidate in candidates]

    def top_runtime_tool_ids(self, limit: int | None = None) -> list[str]:
        candidates = self.candidates if limit is None else self.candidates[:limit]
        return [candidate.runtime_tool_id for candidate in candidates]


@dataclass(frozen=True)
class ToolSelectionContract:
    schema_version: str
    dataset_id: str
    data_profile: dict[str, Any]
    task_requests: list[str]
    function_reports: dict[str, ToolSelectionFunctionReport]
    global_warnings: list[str] = field(default_factory=list)

    @classmethod
    def from_path(cls, path: Path | str) -> "ToolSelectionContract":
        with Path(path).open(encoding="utf-8") as fh:
            return cls.from_dict(json.load(fh))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ToolSelectionContract":
        schema_version = str(data.get("schema_version") or "")
        if schema_version != SUPPORTED_SCHEMA_VERSION:
            raise ToolSelectionContractError(
                f"unsupported schema_version: {schema_version!r}; "
                f"expected {SUPPORTED_SCHEMA_VERSION!r}"
            )
        dataset_id = str(data.get("dataset_id") or "").strip()
        if not dataset_id:
            raise ToolSelectionContractError("report missing dataset_id")
        reports = [
            ToolSelectionFunctionReport.from_dict(item)
            for item in data.get("function_reports", []) or []
        ]
        return cls(
            schema_version=schema_version,
            dataset_id=dataset_id,
            data_profile=dict(data.get("data_profile") or {}),
            task_requests=[str(item) for item in data.get("task_requests", []) or []],
            function_reports={report.function: report for report in reports},
            global_warnings=[str(item) for item in data.get("global_warnings", []) or []],
        )

    def function(self, function_name: str) -> ToolSelectionFunctionReport:
        normalized = str(function_name or "").strip()
        lookup_names = [normalized, *FUNCTION_REPORT_ALIASES.get(normalized, ())]
        try:
            return next(
                self.function_reports[name]
                for name in lookup_names
                if name in self.function_reports
            )
        except StopIteration as exc:
            raise ToolSelectionContractError(
                f"missing function report: {function_name}"
            ) from exc

    def top_tool_ids(self, function_name: str, limit: int | None = None) -> list[str]:
        return self.function(function_name).top_tool_ids(limit=limit)

    def top_runtime_tool_ids(
        self,
        function_name: str,
        limit: int | None = None,
    ) -> list[str]:
        return self.function(function_name).top_runtime_tool_ids(limit=limit)

    def to_scout_recommendations(self) -> dict[str, list[dict[str, Any]]]:
        recommendations: dict[str, list[dict[str, Any]]] = {}
        for function_name, report in self.function_reports.items():
            if report.status != "ready" or not report.candidates:
                continue
            recommendations[function_name] = [
                candidate.to_scout_match_dict()
                for candidate in report.candidates
            ]
        return recommendations

    def summary_for_planner(self, max_candidates: int = 3) -> str:
        lines = [
            "ToolSelectionReport",
            f"- dataset={self.dataset_id}",
            f"- schema={self.schema_version}",
        ]
        for function_name in self.task_requests:
            report = self.function_reports.get(function_name)
            if report is None:
                lines.append(f"- {function_name}: missing report")
                continue
            if report.candidates:
                candidates = ", ".join(
                    (
                        f"{candidate.tool_id}({candidate.selector_score:g}"
                        f"->{candidate.runtime_tool_id})"
                        if candidate.runtime_tool_id != candidate.tool_id
                        else f"{candidate.tool_id}({candidate.selector_score:g})"
                    )
                    for candidate in report.candidates[:max_candidates]
                )
                lines.append(f"- {function_name}: {report.status} -> {candidates}")
            else:
                lines.append(f"- {function_name}: {report.status} -> no auto candidates")
        if self.global_warnings:
            lines.append("- warnings=" + "; ".join(self.global_warnings))
        return "\n".join(lines)
