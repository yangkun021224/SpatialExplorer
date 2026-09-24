"""No-execution candidate selection policy for Agent runtime planning."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.taxonomy import (
    canonical_function,
    registry_category_for_function,
)
from spatial_explorer.agent_runtime.runtime_selection_capabilities import (
    runtime_selection_capability_card,
)
from spatial_explorer.agent_runtime.fresh_execution_status import (
    resolve_fresh_execution_status,
)
from spatial_explorer.runtime_tool_ids import RUNTIME_TOOL_ID_ALIASES, runtime_tool_id

SELECTION_POLICY_VERSION = "agent_runtime_selection_policy.v1"
SELECTION_REPORT_SCHEMA_VERSION = "agent_runtime_selection_report.v1"
SELECTION_BASIS = "static_prior_with_capability_audit"
SELECTION_MODE_RETAINED_STATIC = "retained_static_prior"
SELECTION_MODE_HYBRID_POLICY = "hybrid_policy"
HYBRID_SELECTION_REPORT_BUILDER_AVAILABLE = False
_TOOLS_JSON_PATH = Path(__file__).resolve().parents[1] / "tool_registry" / "tools.json"


# Removed from the candidate lists on 2026-09-24 (docs/tier2/tool_pool_review_20260924.md). The adapters stay and
# can still be run through SPATIAL_EXPLORER_<FUNCTION>_TOOL; the default (first) tool of every function is unchanged.
#   deconvolution: spicemix (latent factors, not cell-type proportions), berglund (factors do not separate at the deploy
#     setting), nmfreg (a sklearn re-implementation, not the package), dstg / sd2 (bottom of both external benchmarks)
#   cell_type_annotation: celldex (ignores the user's reference), sctype (reference-free, tissue fixed to "Brain"),
#     celltrek (maps cells to coordinates, returns no spot labels)
#   spatial_variable_genes: spark / spatialde (superseded by SPARK-X / SpatialDE2 from the same groups; 266 / 155 GB)
#   gene_regulatory_network: pyscenic (runs only the GRNBoost2 step, a duplicate of arboreto_grnboost2),
#     dictys / scenicplus (chromatin-based methods run here on RNA only)
RUNNER_SUPPORTED_TOOLS = {
    "quality_control": [
        "scrublet",
        "scdblfinder",
        "dropletutils",
        "soupx",
        "cellbender",
        "singlecelltk",
    ],
    "spatial_domain_detection": [
        "graphst",
        "banksy",
        "stagate",
        "spagcn",
        "bass",
        "sedr",
        "deepst",
        "spatialpca",
        "mender",
        "ccst",
        "stlearn",
        "spatialmgcn",
        "nicheformer",
        "novae",
        "adept",
    ],
    "spatial_variable_genes": [
        "sparkx",
        "moran_i",
        "spanve",
        "nnsvg",
        "somde",
        "scgco",
        "spatialde2",
    ],
    "cell_type_annotation": [
        "stamapper",
        "rctd",
        "tangram",
        "singler",
        "celltypist",
        "scanpy",
        "scanvi",
        "seurat",
        "spatialanno",
    ],
    "deconvolution": [
        "spatialdwls",
        "rctd",
        "card",
        "cell2location",
        "tangram",
        "spotlight",
        "spatialdecon",
        "destvi",
        "stdeconvolve",
        "stereoscope",
        "stride",
    ],
    "cell_communication": [
        "spacci",
        "cellphonedb",
        "commot",
        "spatalk",
        "spatialdm",
        "commot_lr_coexpression",
        "cellchat",
        "cellnest",
        "commot_native_spatial_communication",
    ],
    "pathway_enrichment": [
        "gseapy",
        "decoupler",
        "clusterprofiler",
        "fgsea",
        "aucell",
        "gsva",
        "decoupler_activity",
    ],
    "gene_regulatory_network": [
        "arboreto_grnboost2",
        "genie3",
        "celloracle",
        "scripro",
        "scing",
    ],
}

REGISTRY_TOOL_ID = {
    "sparkx": "spark",
    "moran_i": "squidpy",
    "nnsvg": "",
    "spanve": "",
    "stamapper": "",
    "spatialdwls": "",
    "spacci": "",
    "spatalk": "",
    "decoupler_activity": "decoupler",
}

RUNTIME_TOOL_ID = RUNTIME_TOOL_ID_ALIASES

OUTPUT_CONTRACT_BY_FUNCTION = {
    "quality_control": "qc_metrics+clean_h5ad",
    "spatial_domain_detection": "sdd_domain_labels+sdd_metric_table",
    "spatial_variable_genes": "svg_ranked_gene_table+svg_leaderboard_metrics",
    "cell_type_annotation": "cell_type_prediction_table+cell_type_accuracy_metrics",
    "deconvolution": "deconvolution_composition_matrix+deconvolution_jsd_rmse_metrics",
    "cell_communication": "cci_interaction_table+cci_f1_precision_recall_metrics",
    "pathway_enrichment": "pathway_enrichment_table+pathway_scores",
    "gene_regulatory_network": "grn_edge_table+module_summary",
}

BASE_PRIORS = {
    "quality_control": {
        "scrublet": 7.0,
        "scdblfinder": 6.7,
        "dropletutils": 6.3,
        "soupx": 5.8,
        "cellbender": 5.3,
        "singlecelltk": 4.8,
    },
    "spatial_domain_detection": {
        "graphst": 7.0,
        "banksy": 6.5,
        "stagate": 6.0,
        "spagcn": 5.4,
        "bass": 5.2,
        "sedr": 4.8,
        "deepst": 4.6,
        "spatialpca": 4.2,
        "mender": 4.0,
        "ccst": 3.8,
        "stlearn": 3.2,
        "spatialmgcn": 3.0,
        "nicheformer": 2.0,
        "novae": 1.8,
        "adept": 1.5,
    },
    "spatial_variable_genes": {
        "sparkx": 7.0,
        "moran_i": 6.7,
        "spanve": 6.1,
        "nnsvg": 5.9,
        "somde": 3.7,
        "scgco": 3.5,
        # Added 2026-09-23 once its adapter passed the tool matrix; below every existing
        # prior so the default selection does not move.
        "spatialde2": 3.3,
    },
    "cell_type_annotation": {
        "stamapper": 7.0,
        "rctd": 6.4,
        "tangram": 6.0,
        "singler": 5.5,
        "celltypist": 5.0,
        "scanpy": 4.6,
        "scanvi": 4.4,
        "seurat": 4.0,
        "spatialanno": 3.6,
    },
    "deconvolution": {
        "spatialdwls": 7.0,
        "rctd": 6.6,
        "card": 6.2,
        "cell2location": 5.8,
        "tangram": 5.4,
        "spotlight": 5.0,
        "spatialdecon": 4.6,
        "destvi": 4.2,
        "stdeconvolve": 3.9,
        "stereoscope": 3.4,
        "stride": 3.2,
    },
    "cell_communication": {
        "spacci": 7.0,
        "cellphonedb": 6.4,
        "commot": 6.1,
        "spatalk": 5.5,
        "spatialdm": 5.8,
        "commot_lr_coexpression": 5.4,
        "cellchat": 4.8,
        "cellnest": 4.2,
        "commot_native_spatial_communication": 3.8,
    },
    "pathway_enrichment": {
        "gseapy": 7.0,
        "decoupler": 6.5,
        "clusterprofiler": 6.0,
        "fgsea": 5.7,
        "aucell": 5.2,
        "gsva": 4.8,
        "decoupler_activity": 4.5,  # 2026-09-23, below the existing priors (see spatialde2)
    },
    "gene_regulatory_network": {
        "arboreto_grnboost2": 7.0,
        "genie3": 6.2,
        "celloracle": 5.7,
        "scripro": 4.5,
        "scing": 3.8,  # 2026-09-23, below the existing priors (see spatialde2)
    },
}

DATASET_PRIORS = {
    "dlpfc": {
        "graphst": 1.2,
        "banksy": 0.9,
        "stagate": 0.7,
        "spagcn": 0.3,
        "spacci": 1.0,
        "cellphonedb": 0.6,
    },
    "istbench": {"banksy": 1.0, "mender": 0.8, "graphst": 0.5},
    "visium": {
        "sparkx": 0.7,
        "moran_i": 0.6,
        "spanve": 0.3,
        "nnsvg": 0.2,
    },
    "merfish": {
        "stamapper": 0.9,
        "rctd": 0.6,
        "tangram": 0.4,
        "spatialdwls": 0.5,
    },
    "seqfish": {"spatialdwls": 0.8, "rctd": 0.5, "card": 0.4},
    "mosta": {"commot": 0.8, "spatalk": 0.9, "spatialdm": 0.5, "cellchat": 0.3},
}

OBJECTIVE_PRIORS = {
    "doublet_rate": {"scrublet": 0.5, "scdblfinder": 0.4},
    "ambient_contamination": {"soupx": 0.5, "cellbender": 0.4, "dropletutils": 0.2},
    "ari": {"graphst": 0.3, "banksy": 0.2},
    "nmi": {"graphst": 0.2, "stagate": 0.2},
    "kendall": {"moran_i": 0.5, "spanve": 0.3, "nnsvg": 0.2},
    "auprc": {"sparkx": 0.6, "spark": 0.2},
    "accuracy": {"stamapper": 0.5, "rctd": 0.2},
    "jsd": {"spatialdwls": 0.4, "rctd": 0.2},
    "rmse": {"spatialdwls": 0.4, "card": 0.2},
    "f1": {"spacci": 0.4, "cellphonedb": 0.3, "commot": 0.2},
    "precision": {"cellphonedb": 0.2, "spatialdm": 0.2},
    "recall": {"spatalk": 0.7, "commot": 0.2, "spacci": 0.2},
    "known_pathway_recovery": {"gseapy": 0.5, "decoupler": 0.3},
    "edge_recovery": {"arboreto_grnboost2": 0.4, "genie3": 0.3},
    "motif_support": {"pyscenic": 0.4, "celloracle": 0.2},
}

METRIC_DISPLAY = {
    "doublet_rate": "doublet_rate",
    "ambient_contamination": "ambient_contamination",
    "ari": "ARI",
    "nmi": "NMI",
    "kendall": "Kendall",
    "auprc": "auPRC",
    "accuracy": "Accuracy",
    "jsd": "JSD",
    "rmse": "RMSE",
    "f1": "F1",
    "precision": "Precision",
    "recall": "Recall",
    "known_pathway_recovery": "known_pathway_recovery",
    "edge_recovery": "edge_recovery",
    "motif_support": "motif_support",
}

RESOURCE_RISK_PENALTIES = {
    "nicheformer": -2.0,
    "spatialde": -0.8,
    "spark": -0.5,
    "spicemix": -0.5,
    "dstg": -0.4,
    "berglund": -0.4,
    "sd2": -0.4,
    "cell2location": -0.3,
    "cellbender": -0.3,
    "dictys": -0.5,
    "scripro": -0.4,
    "scenicplus": -0.8,
}


@dataclass(frozen=True)
class SelectionCandidate:
    tool_id: str
    rank: int
    selector_score: float
    selector_rationale: list[str]
    expected_output_contract: str
    runtime_tool_id: str = ""
    registry_tool_id: str = ""
    selection_basis: str = SELECTION_BASIS
    capability_audit: dict[str, Any] = field(default_factory=dict)
    selection_source: str = SELECTION_POLICY_VERSION
    risks: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskSelectionReport:
    leaderboard_id: str
    function: str
    fresh_execution_status: str
    candidate_tools: list[SelectionCandidate]
    blockers: list[str] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "fresh_execution_status": self.fresh_execution_status,
            "candidate_tools": [
                candidate.to_dict() for candidate in self.candidate_tools
            ],
            "blockers": list(self.blockers),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
        }


@dataclass(frozen=True)
class AgentRuntimeSelectionReport:
    tasks: list[TaskSelectionReport]
    top_n: int = 4
    selector_mode: str = SELECTION_MODE_RETAINED_STATIC
    selection_rebuild_guard: dict[str, Any] = field(default_factory=dict)
    executes_tools: bool = False
    would_execute: bool = False
    would_update_selection: bool = False

    def __post_init__(self) -> None:
        if self.executes_tools or self.would_execute or self.would_update_selection:
            raise ValueError("AgentRuntimeSelectionReport must remain non-executable")

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.fresh_execution_status] = (
                counts.get(task.fresh_execution_status, 0) + 1
            )
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SELECTION_REPORT_SCHEMA_VERSION,
            "selection_policy_version": SELECTION_POLICY_VERSION,
            "selector_mode": self.selector_mode,
            "selection_rebuild_guard": dict(self.selection_rebuild_guard),
            "task_count": len(self.tasks),
            "top_n": self.top_n,
            "status_counts": self.status_counts(),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_update_selection": self.would_update_selection,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _text_blob(item: dict[str, Any]) -> str:
    parts = [
        str(item.get("leaderboard_id") or ""),
        str(item.get("function") or ""),
        str(item.get("paper_or_source") or ""),
        str(item.get("target_filter") or {}),
        str(item.get("target_summary") or {}),
    ]
    return " ".join(parts).lower()


def _metrics(item: dict[str, Any]) -> set[str]:
    metrics: set[str] = set()
    summary_metrics = (item.get("target_summary") or {}).get("metrics") or {}
    metrics.update(str(name).strip().lower() for name in summary_metrics)
    return {metric for metric in metrics if metric}


@lru_cache(maxsize=1)
def _registry_tools_by_id() -> dict[str, dict[str, Any]]:
    if not _TOOLS_JSON_PATH.exists():
        return {}
    data = json.loads(_TOOLS_JSON_PATH.read_text(encoding="utf-8"))
    return {
        str(tool.get("id") or "").strip().lower(): dict(tool)
        for tool in data.get("tools", []) or []
        if str(tool.get("id") or "").strip()
    }


def _selection_capability_audit(
    *,
    function_name: str,
    tool_id: str,
) -> dict[str, Any]:
    registry = _registry_tools_by_id()
    normalized_tool_id = str(tool_id or "").strip().lower()
    direct_card = registry.get(normalized_tool_id)
    alias_tool_id = str(REGISTRY_TOOL_ID.get(tool_id, "") or "").strip().lower()
    alias_card = registry.get(alias_tool_id) if alias_tool_id else None
    expected_category = registry_category_for_function(function_name)
    registry_card = direct_card or alias_card
    overlay_card = runtime_selection_capability_card(function_name, tool_id)
    registry_category = str((registry_card or {}).get("category") or "")
    registry_has_data_feature_match = bool(
        (registry_card or {}).get("data_feature_match")
    )
    registry_category_matches = bool(
        registry_category and registry_category == expected_category
    )
    use_overlay = bool(
        overlay_card
        and (
            not registry_card
            or not registry_has_data_feature_match
            or not registry_category_matches
        )
    )
    card = overlay_card if use_overlay else registry_card
    registry_category = str((card or {}).get("category") or "")
    has_data_feature_match = bool((card or {}).get("data_feature_match"))
    category_matches = bool(registry_category and registry_category == expected_category)
    runner_available = tool_id in RUNNER_SUPPORTED_TOOLS.get(function_name, [])

    return {
        "policy_tool_id": tool_id,
        "registry_tool_id": str((card or {}).get("id") or alias_tool_id or normalized_tool_id),
        "registry_source": "runtime_overlay" if use_overlay else "tools_json",
        "registry_tool_found": bool(card),
        "tools_json_tool_found": direct_card is not None,
        "registry_alias_found": alias_card is not None,
        "registry_category": registry_category,
        "expected_registry_category": expected_category,
        "registry_category_matches_function": category_matches,
        "runner_available": runner_available,
        "has_data_feature_match": has_data_feature_match,
        "data_feature_match_ready_for_ranking": bool(
            has_data_feature_match and category_matches
        ),
    }


def _capability_audit_risks(audit: dict[str, Any]) -> list[str]:
    risks: list[str] = []
    if not audit.get("registry_tool_found"):
        risks.append("registry_tool_missing")
    if audit.get("registry_tool_id") and audit.get("registry_alias_found"):
        risks.append("registry_alias_used")
    if not audit.get("registry_category_matches_function"):
        risks.append("registry_category_mismatch")
    if not audit.get("runner_available"):
        risks.append("runner_unavailable")
    if not audit.get("has_data_feature_match"):
        risks.append("data_feature_match_missing")
    return risks


def _fresh_status_and_blockers(
    item: dict[str, Any],
    *,
    root: Path | str = Path("."),
) -> tuple[str, list[str]]:
    return resolve_fresh_execution_status(item, root=root)


def _score_tool(
    *,
    function_name: str,
    tool_id: str,
    item: dict[str, Any],
) -> tuple[float, list[str], list[str]]:
    score = BASE_PRIORS[function_name].get(tool_id, 0.0)
    rationale = [f"base_prior[{function_name}]={score:.2f}"]
    risks: list[str] = []
    text = _text_blob(item)
    # Tier-2 BLIND SELECTION (2026-06-18): the dataset-name priors (DATASET_PRIORS,
    # e.g. dlpfc->graphst) and objective-keyed priors (OBJECTIVE_PRIORS, e.g.
    # ari->graphst) are LEAKAGE — they encode the leaderboard answer keyed on the
    # dataset / metric, so "the Agent autonomously selected the tool" would be
    # invalid. They are DISABLED by default. Only BASE_PRIORS (general per-function
    # method-quality priors, dataset-independent) remain. Re-enable the leaky priors
    # for non-benchmark debugging via SE_ALLOW_SELECTION_LEAKAGE=1.
    if os.getenv("SE_ALLOW_SELECTION_LEAKAGE", "").strip().lower() in {"1", "true", "yes"}:
        for token, priors in DATASET_PRIORS.items():
            if token in text and tool_id in priors:
                bonus = priors[tool_id]
                score += bonus
                rationale.append(f"dataset_hint[{token}]={bonus:+.2f}")
        for metric, priors in OBJECTIVE_PRIORS.items():
            if metric in _metrics(item) and tool_id in priors:
                bonus = priors[tool_id]
                score += bonus
                display_metric = METRIC_DISPLAY.get(metric, metric)
                rationale.append(f"objective_metric[{display_metric}]={bonus:+.2f}")
    else:
        rationale.append("blind_selection=on (dataset/objective priors disabled)")
    penalty = RESOURCE_RISK_PENALTIES.get(tool_id, 0.0)
    if penalty:
        score += penalty
        rationale.append(f"resource_or_runtime_risk={penalty:+.2f}")
        risks.append("resource_or_runtime_risk")
    return round(score, 4), rationale, risks


def _runtime_tool_id_for_candidate(
    *,
    function_name: str,
    tool_id: str,
    item: dict[str, Any],
) -> str:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    if (
        function_name == "cell_communication"
        and leaderboard_id == "cci_mosta_s37b_detail"
        and tool_id == "commot"
    ):
        return "commot_native_spatial_communication"
    return runtime_tool_id(tool_id)


def select_candidate_tools(
    item: dict[str, Any],
    *,
    fresh_execution_status: str | None = None,
    top_n: int = 4,
) -> list[SelectionCandidate]:
    """Select candidate tools for a leaderboard item without executing tools."""

    function_name = canonical_function(str(item.get("function") or ""))
    status = fresh_execution_status or _fresh_status_and_blockers(item)[0]
    if status == "blocked":
        return []
    scored: list[tuple[float, str, list[str], list[str]]] = []
    for tool_id in RUNNER_SUPPORTED_TOOLS[function_name]:
        score, rationale, risks = _score_tool(
            function_name=function_name,
            tool_id=tool_id,
            item=item,
        )
        scored.append((score, tool_id, rationale, risks))
    scored.sort(key=lambda row: (-row[0], row[1]))
    candidates: list[SelectionCandidate] = []
    for rank, (score, tool_id, rationale, risks) in enumerate(scored[:top_n], start=1):
        capability_audit = _selection_capability_audit(
            function_name=function_name,
            tool_id=tool_id,
        )
        candidates.append(
            SelectionCandidate(
                tool_id=tool_id,
                rank=rank,
                selector_score=score,
                selector_rationale=rationale,
                expected_output_contract=OUTPUT_CONTRACT_BY_FUNCTION[function_name],
                runtime_tool_id=_runtime_tool_id_for_candidate(
                    function_name=function_name,
                    tool_id=tool_id,
                    item=item,
                ),
                registry_tool_id=REGISTRY_TOOL_ID.get(tool_id, tool_id),
                capability_audit=capability_audit,
                risks=[
                    *risks,
                    *_capability_audit_risks(capability_audit),
                ],
            ),
        )
    return candidates


def _selection_report_rebuild_guard(
    *,
    hybrid_policy_spec: dict[str, Any] | None,
    hybrid_policy_spec_source: str = "",
) -> dict[str, Any]:
    if hybrid_policy_spec is None:
        return {
            "guard_status": "retained_static_rebuild_allowed",
            "hybrid_policy_spec_status": "not_provided",
            "hybrid_activation_allowed": False,
            "hybrid_policy_spec_allows_rebuild": False,
            "hybrid_selection_report_builder_available": (
                HYBRID_SELECTION_REPORT_BUILDER_AVAILABLE
            ),
            "hybrid_selection_report_rebuild_allowed": False,
            "static_selection_report_rebuild_allowed": True,
            "source_path": "",
        }

    selection_report_policy = dict(
        hybrid_policy_spec.get("selection_report_update_policy") or {}
    )
    rebuild_allowed = bool(
        hybrid_policy_spec.get("activation_allowed") is True
        and selection_report_policy.get("rebuild_selection_report_allowed") is True
    )
    hybrid_builder_allowed = bool(
        rebuild_allowed and HYBRID_SELECTION_REPORT_BUILDER_AVAILABLE
    )
    return {
        "guard_status": (
            "hybrid_rebuild_allowed"
            if hybrid_builder_allowed
            else "retained_static_rebuild_allowed"
        ),
        "hybrid_policy_spec_status": str(
            hybrid_policy_spec.get("spec_status") or "unknown"
        ),
        "hybrid_activation_allowed": bool(
            hybrid_policy_spec.get("activation_allowed") is True
        ),
        "hybrid_policy_spec_allows_rebuild": rebuild_allowed,
        "hybrid_selection_report_builder_available": (
            HYBRID_SELECTION_REPORT_BUILDER_AVAILABLE
        ),
        "hybrid_selection_report_rebuild_allowed": hybrid_builder_allowed,
        "static_selection_report_rebuild_allowed": True,
        "source_path": hybrid_policy_spec_source,
    }


def build_selection_report(
    leaderboards: list[dict[str, Any]],
    *,
    top_n: int = 4,
    root: Path | str = Path("."),
    hybrid_policy_spec: dict[str, Any] | None = None,
    hybrid_policy_spec_source: str = "",
    requested_selector_mode: str = SELECTION_MODE_RETAINED_STATIC,
) -> AgentRuntimeSelectionReport:
    guard = _selection_report_rebuild_guard(
        hybrid_policy_spec=hybrid_policy_spec,
        hybrid_policy_spec_source=hybrid_policy_spec_source,
    )
    if requested_selector_mode == SELECTION_MODE_HYBRID_POLICY and not guard[
        "hybrid_selection_report_rebuild_allowed"
    ]:
        raise ValueError(
            "Hybrid selector requested but hybrid policy spec does not allow "
            "selection report rebuild"
        )
    if requested_selector_mode not in {
        SELECTION_MODE_RETAINED_STATIC,
        SELECTION_MODE_HYBRID_POLICY,
    }:
        raise ValueError(f"Unknown selector mode: {requested_selector_mode}")

    tasks: list[TaskSelectionReport] = []
    root_path = Path(root)
    for item in leaderboards:
        status, blockers = _fresh_status_and_blockers(item, root=root_path)
        function_name = canonical_function(str(item.get("function") or ""))
        tasks.append(
            TaskSelectionReport(
                leaderboard_id=str(item.get("leaderboard_id") or ""),
                function=function_name,
                fresh_execution_status=status,
                candidate_tools=select_candidate_tools(
                    item,
                    fresh_execution_status=status,
                    top_n=top_n,
                ),
                blockers=blockers,
            )
        )
    return AgentRuntimeSelectionReport(
        tasks=tasks,
        top_n=top_n,
        selector_mode=requested_selector_mode,
        selection_rebuild_guard=guard,
    )
