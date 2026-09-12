"""Deterministic online task-boundary decisions for experiment one."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


class ProfileError(ValueError):
    """Raised when an online task profile is unsafe or malformed."""


TASK_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "quality_control": (),
    "spatial_domain_detection": (),
    "spatial_variable_genes": (),
    "cell_type_annotation": ("scrna_reference",),
    "deconvolution": ("scrna_reference",),
    "pathway_enrichment": ("gene_sets",),
    "cell_communication": ("ligand_receptor",),
    "gene_regulatory_network": ("tf_list",),
}

_TASK_ALIASES = {
    "spatially_variable_genes": "spatial_variable_genes",
    "svg_detection": "spatial_variable_genes",
    "cell_cell_communication": "cell_communication",
    "cci": "cell_communication",
}

_TRUTH_KEYS = {
    "annotation",
    "annotations",
    "evaluation",
    "ground_truth",
    "labels",
    "metrics",
    "truth",
    "y_true",
}


@dataclass(frozen=True)
class TaskDecision:
    task: str
    status: str
    required_resources: tuple[str, ...]
    missing_resources: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "status": self.status,
            "required_resources": list(self.required_resources),
            "missing_resources": list(self.missing_resources),
        }


@dataclass(frozen=True)
class TaskProfile:
    schema: str
    dataset_id: str
    platform: str
    tissue: str
    data_path: str | None
    resources: dict[str, str]
    tasks: tuple[str, ...]
    proxy_tasks: frozenset[str]

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "TaskProfile":
        _reject_truth_fields(value)
        if value.get("schema") != "trace-st.task-profile.v1":
            raise ProfileError("schema must be trace-st.task-profile.v1")

        required_strings = ("dataset_id", "platform", "tissue")
        for key in required_strings:
            if not isinstance(value.get(key), str) or not value[key].strip():
                raise ProfileError(f"{key} must be a non-empty string")

        data_path = value.get("data_path")
        if data_path is not None and (
            not isinstance(data_path, str)
            or not data_path.strip()
            or data_path.startswith(("/", "\\"))
        ):
            raise ProfileError("data_path must be a relative string when provided")

        resources = value.get("resources")
        if not isinstance(resources, Mapping):
            raise ProfileError("resources must be an object")
        normalized_resources: dict[str, str] = {}
        for name, state in resources.items():
            if not isinstance(name, str) or state not in {"available", "missing"}:
                raise ProfileError(f"unknown resource state for {name!r}")
            normalized_resources[name] = state

        raw_tasks = value.get("tasks")
        tasks = (
            [_TASK_ALIASES.get(task, task) for task in raw_tasks]
            if isinstance(raw_tasks, list)
            else raw_tasks
        )
        if not isinstance(tasks, list) or not tasks or any(not isinstance(task, str) for task in tasks):
            raise ProfileError("tasks must be a non-empty list of task names")
        unknown = sorted(set(tasks) - TASK_REQUIREMENTS.keys())
        if unknown:
            raise ProfileError(f"unknown task: {unknown[0]}")
        if len(set(tasks)) != len(tasks):
            raise ProfileError("tasks must not contain duplicates")

        raw_proxy_tasks = value.get("proxy_tasks", [])
        proxy_tasks = (
            [_TASK_ALIASES.get(task, task) for task in raw_proxy_tasks]
            if isinstance(raw_proxy_tasks, list)
            else raw_proxy_tasks
        )
        if not isinstance(proxy_tasks, list) or any(not isinstance(task, str) for task in proxy_tasks):
            raise ProfileError("proxy_tasks must be a list of task names")
        if not set(proxy_tasks).issubset(tasks):
            raise ProfileError("proxy_tasks must be included in tasks")

        return cls(
            schema=value["schema"],
            dataset_id=value["dataset_id"],
            platform=value["platform"],
            tissue=value["tissue"],
            data_path=data_path,
            resources=normalized_resources,
            tasks=tuple(tasks),
            proxy_tasks=frozenset(proxy_tasks),
        )

    def decide_tasks(self) -> dict[str, TaskDecision]:
        decisions: dict[str, TaskDecision] = {}
        for task in self.tasks:
            required = TASK_REQUIREMENTS[task]
            missing = tuple(name for name in required if self.resources.get(name) != "available")
            if not missing:
                status = "runnable"
            elif task in self.proxy_tasks:
                status = "proxy"
            else:
                status = "blocked"
            decisions[task] = TaskDecision(task, status, required, missing)
        return decisions


def _reject_truth_fields(value: Any, path: str = "profile") -> None:
    if isinstance(value, Mapping):
        for key, child in value.items():
            if isinstance(key, str) and key.lower() in _TRUTH_KEYS:
                raise ProfileError(f"truth/evaluation field is not allowed online: {path}.{key}")
            _reject_truth_fields(child, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            _reject_truth_fields(child, f"{path}[{index}]")
