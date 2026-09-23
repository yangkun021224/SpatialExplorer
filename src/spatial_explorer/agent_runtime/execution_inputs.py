"""No-execution resolution of concrete inputs for planned Agent commands."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.selection_policy import (
    SELECTION_POLICY_VERSION,
)
from spatial_explorer.agent_runtime.taxonomy import canonical_function

EXECUTION_INPUTS_SCHEMA_VERSION = "agent_runtime_execution_inputs.v1"


@dataclass(frozen=True)
class ExecutionInput:
    name: str
    path: str
    status: str
    required: bool = True
    source: str = ""
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ExcludedResource:
    path: str
    reason: str
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ExecutionInputResolution:
    leaderboard_id: str
    function: str
    fresh_execution_status: str
    inputs: dict[str, ExecutionInput]
    excluded_resources: list[ExcludedResource] = field(default_factory=list)
    selection_policy_version: str = SELECTION_POLICY_VERSION
    executes_tools: bool = False
    would_execute: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": EXECUTION_INPUTS_SCHEMA_VERSION,
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "fresh_execution_status": self.fresh_execution_status,
            "inputs": {
                name: execution_input.to_dict()
                for name, execution_input in self.inputs.items()
            },
            "excluded_resources": [
                resource.to_dict() for resource in self.excluded_resources
            ],
            "selection_policy_version": self.selection_policy_version,
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
        }


def _placeholder(leaderboard_id: str, name: str) -> str:
    return f"<REQUIRED:{leaderboard_id}:{name}>"


def _status_from_manifest(item: dict[str, Any]) -> str:
    status = str(item.get("agent_status") or "")
    text = f"{status} {item.get('claim_boundary') or ''} {item.get('agent_result_summary') or ''}".lower()
    if "missing_gt" in status or "missing gt" in text or "gtspot" in text:
        return "blocked"
    if status == "not_run_for_selected_leaderboard":
        return "needs_resource_review"
    return "planned"


def _resolve_path(path_text: str, root: Path) -> Path:
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    return path


def _input(
    *,
    leaderboard_id: str,
    name: str,
    path: str = "",
    required: bool = True,
    source: str = "",
    detail: str = "",
) -> ExecutionInput:
    if path:
        return ExecutionInput(
            name=name,
            path=path,
            status="resolved",
            required=required,
            source=source,
            detail=detail,
        )
    return ExecutionInput(
        name=name,
        path=_placeholder(leaderboard_id, name),
        status="unresolved_placeholder",
        required=required,
        source="placeholder",
        detail=detail,
    )


def _excluded_local_resources(
    item: dict[str, Any],
    root: Path,
) -> list[ExcludedResource]:
    excluded: list[ExcludedResource] = []
    for path_text in item.get("local_data_or_evidence", []) or []:
        path = _resolve_path(str(path_text), root)
        parts = {part.lower() for part in path.parts}
        suffix = path.suffix.lower()
        if "outputs" in parts or "docs" in parts:
            excluded.append(
                ExcludedResource(
                    path=str(path_text),
                    reason="historical_output_or_documentation",
                    detail="retained evidence, not a fresh execution input",
                )
            )
        elif suffix == ".zip":
            excluded.append(
                ExcludedResource(
                    path=str(path_text),
                    reason="compressed_dataset_requires_loader_or_extraction",
                    detail="available resource but not a direct runner input",
                )
            )
        elif suffix in {".xlsx", ".json"}:
            excluded.append(
                ExcludedResource(
                    path=str(path_text),
                    reason="scoring_or_metadata_resource",
                    detail="scoring/evidence file, not direct expression input",
                )
            )
    return excluded


def _first_existing(paths: list[Path], root: Path) -> str:
    for path in paths:
        candidate = path if path.is_absolute() else root / path
        if candidate.exists():
            return path.as_posix()
    return ""


def _local_h5ad_from_manifest(item: dict[str, Any], root: Path) -> str:
    for path_text in item.get("local_data_or_evidence", []) or []:
        path = Path(str(path_text))
        if path.suffix.lower() == ".h5ad" and _resolve_path(str(path_text), root).exists():
            return path.as_posix()
    return ""


def _cell_type_inputs(item: dict[str, Any], root: Path) -> dict[str, ExecutionInput]:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    scope = str((item.get("target_filter") or {}).get("dataset_scope") or "")
    base = Path("data/derived/cell_type_annotation_trial_assets") / scope
    truth_base = Path("data/derived/_audits/cell_type_annotation_trials/truth")
    if scope == "MERFISH_hypothalamic":
        spatial = base / "spatial/MERFISH_hypothalamic_1.h5ad"
        reference = base / "scRNA/hypothalamic_sc.h5ad"
        truth = truth_base / "MERFISH_hypothalamic_MERFISH_hypothalamic_1_truth.csv"
    elif scope == "MERFISH_retina":
        spatial = base / "spatial/DV1.h5ad"
        reference = base / "scRNA/mouse_LD_P60.h5ad"
        truth = truth_base / "MERFISH_retina_DV1_truth.csv"
    else:
        spatial = Path()
        reference = Path()
        truth = Path()
    return {
        "spatial_h5ad": _input(
            leaderboard_id=leaderboard_id,
            name="spatial_h5ad",
            path=_first_existing([spatial], root),
            source="derived_cell_type_trial_assets",
        ),
        "reference_h5ad": _input(
            leaderboard_id=leaderboard_id,
            name="reference_h5ad",
            path=_first_existing([reference], root),
            source="derived_cell_type_trial_assets",
        ),
        "truth_csv": _input(
            leaderboard_id=leaderboard_id,
            name="truth_csv",
            path=_first_existing([truth], root),
            required=False,
            source="derived_cell_type_truth",
        ),
    }


def _cci_inputs(item: dict[str, Any], root: Path) -> dict[str, ExecutionInput]:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    scope = str((item.get("target_filter") or {}).get("dataset_scope") or "")
    expression = ""
    h5ad = ""
    truth = ""
    if "DLPFC" in scope:
        expression = _first_existing(
            [Path("data/functions/cci/raw/DLPFC_151507_exprsn_df.csv")],
            root,
        )
        h5ad = _first_existing(
            [Path("data/derived/agent_runtime_prepared_inputs/cci/DLPFC_151507_exprsn_df.h5ad")],
            root,
        )
        truth = _first_existing(
            [Path("data/derived/_audits/cell_communication_trials/table_s2_pathway_truth.v1.json")],
            root,
        )
    elif "MOSTA" in scope:
        expression = _first_existing(
            [Path("data/functions/cci/raw/E10.5_E2S1.MOSTA_exprsn_df.csv")],
            root,
        )
        h5ad = _first_existing(
            [Path("data/derived/agent_runtime_prepared_inputs/cci/E10.5_E2S1.MOSTA_exprsn_df.h5ad")],
            root,
        )
        truth = _first_existing(
            [Path("data/derived/_audits/cell_communication_trials/table_s3_pathway_truth.v1.json")],
            root,
        )
    return {
        "h5ad_path": _input(
            leaderboard_id=leaderboard_id,
            name="h5ad_path",
            path=h5ad,
            source="prepared_cci_expression_h5ad" if h5ad else "requires_h5ad_conversion_or_loader",
        ),
        "expression_csv": _input(
            leaderboard_id=leaderboard_id,
            name="expression_csv",
            path=expression,
            required=False,
            source="paper_dataset_expression_csv",
        ),
        "truth_json": _input(
            leaderboard_id=leaderboard_id,
            name="truth_json",
            path=truth,
            required=False,
            source="derived_cci_pathway_truth",
        ),
    }


def _svg_inputs(item: dict[str, Any], root: Path) -> dict[str, ExecutionInput]:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    dataset_id = str((item.get("target_filter") or {}).get("dataset_id") or "")
    truth_csv = Path(
        "data/derived/svg_expansion_assets_20260604_full50_sparkx_moran"
    ) / "benchmark_outputs" / "MoranI" / f"{dataset_id}.csv"
    return {
        "h5ad_path": _input(
            leaderboard_id=leaderboard_id,
            name="h5ad_path",
            path=_local_h5ad_from_manifest(item, root),
            source="manifest_local_data",
        ),
        "truth_csv": _input(
            leaderboard_id=leaderboard_id,
            name="truth_csv",
            path=_first_existing([truth_csv], root),
            required=False,
            source="derived_svg_benchmark_truth",
            detail="prediction-level truth CSV for post-run SVG scorer dispatch",
        ),
    }


def _sdd_inputs(item: dict[str, Any], root: Path) -> dict[str, ExecutionInput]:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    truth = Path("docs/leaderboard10_20260609/truth/sdd") / f"{leaderboard_id}_truth.csv"
    return {
        "h5ad_path": _input(
            leaderboard_id=leaderboard_id,
            name="h5ad_path",
            path=_local_h5ad_from_manifest(item, root),
            source="manifest_local_data",
        ),
        "truth_csv": _input(
            leaderboard_id=leaderboard_id,
            name="truth_csv",
            path=_first_existing([truth], root),
            required=False,
            source="agent_runtime_sdd_truth_export",
        ),
    }


def _deconvolution_inputs(item: dict[str, Any], root: Path) -> dict[str, ExecutionInput]:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    scope = str((item.get("target_filter") or {}).get("dataset_scope") or "")
    if "seqFISH+" in scope or "seqfish" in leaderboard_id.lower():
        spatial = _first_existing(
            [
                Path("data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4tangram/st.h5ad"),
                Path("data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4DestVI/ST_10000.h5ad"),
            ],
            root,
        )
        reference = _first_existing(
            [
                Path("data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4tangram/sc.h5ad"),
                Path("data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4DestVI/scRNA.h5ad"),
            ],
            root,
        )
        row_alignment_csv = _first_existing(
            [
                Path(
                    "data/derived/_audits/deconvolution_trials/seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv"
                )
            ],
            root,
        )
        return {
            "spatial_h5ad": _input(
                leaderboard_id=leaderboard_id,
                name="spatial_h5ad",
                path=spatial,
                source="seqfish_deconvolution_h5ad_assets",
                detail="seqFISH+ 10000-gene spatial AnnData for future deconvolution runner input.",
            ),
            "reference_h5ad": _input(
                leaderboard_id=leaderboard_id,
                name="reference_h5ad",
                path=reference,
                source="seqfish_deconvolution_h5ad_assets",
                detail="seqFISH+ scRNA AnnData reference for future deconvolution runner input.",
            ),
            "label_column": _input(
                leaderboard_id=leaderboard_id,
                name="label_column",
                path="celltype" if "data4tangram/sc.h5ad" in reference else "cell_types",
                required=False,
                source=(
                    "seqfish_tangram_reference_obs_schema"
                    if "data4tangram/sc.h5ad" in reference
                    else "seqfish_destvi_reference_obs_schema"
                ),
                detail=(
                    "seqFISH+ Tangram scRNA reference stores cell-type labels in "
                    "obs['celltype']; DestVI fallback stores labels in obs['cell_types']."
                ),
            ),
            "truth_csv": _input(
                leaderboard_id=leaderboard_id,
                name="truth_csv",
                path=_first_existing(
                    [
                        Path(
                            "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv"
                        )
                    ],
                    root,
                ),
                required=False,
                source="derived_seqfish_deconvolution_truth",
                detail="seqFISH+ spot-level composition truth for post-run JSD/RMSE scoring.",
            ),
            "row_alignment_csv": _input(
                leaderboard_id=leaderboard_id,
                name="row_alignment_csv",
                path=row_alignment_csv,
                required=False,
                source="derived_seqfish_rectindex_truth_alignment",
                detail=(
                    "Maps prediction Rect_index rows to spatialDWLS truth spot IDs; "
                    "required for paper-aligned deconvolution scoring."
                ),
            ),
        }
    return {
        "spatial_h5ad": _input(
            leaderboard_id=leaderboard_id,
            name="spatial_h5ad",
            path=_local_h5ad_from_manifest(item, root),
            source="manifest_local_data",
        ),
        "reference_h5ad": _input(
            leaderboard_id=leaderboard_id,
            name="reference_h5ad",
            source="reference_resource",
        ),
    }


def resolve_execution_inputs(
    item: dict[str, Any],
    *,
    root: Path | str = Path("."),
) -> ExecutionInputResolution:
    """Resolve planned runner inputs without reading large resources or executing tools."""

    root_path = Path(root)
    function_name = canonical_function(str(item.get("function") or ""))
    leaderboard_id = str(item.get("leaderboard_id") or "")
    if function_name == "spatial_domain_detection":
        inputs = _sdd_inputs(item, root_path)
    elif function_name == "spatial_variable_genes":
        inputs = _svg_inputs(item, root_path)
    elif function_name == "cell_type_annotation":
        inputs = _cell_type_inputs(item, root_path)
    elif function_name == "deconvolution":
        inputs = _deconvolution_inputs(item, root_path)
    elif function_name == "cell_communication":
        inputs = _cci_inputs(item, root_path)
    else:
        raise ValueError(f"unsupported function: {function_name!r}")
    return ExecutionInputResolution(
        leaderboard_id=leaderboard_id,
        function=function_name,
        fresh_execution_status=_status_from_manifest(item),
        inputs=inputs,
        excluded_resources=_excluded_local_resources(item, root_path),
    )
