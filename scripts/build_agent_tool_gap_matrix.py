#!/usr/bin/env python3
"""Build an Agent tool integration gap matrix from retained artifacts."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "agent_tool_gap_matrix.v1"

SEQFISH_SPATIALDWLS_METRICS_JSON = Path(
    "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json"
)

RETAINED_SEQFISH_DECONVOLUTION_NOTE = (
    "retained prediction CSV contract route; validates/normalizes an existing prediction table "
    "and does not execute the original algorithm; supplemental spatialDWLS seqFISH+ spot-level "
    "GT now supports real JSD/RMSE for the retained seqFISH_10000 scoring table when this method "
    "is one of the 16 scored CSVs; the exact Out_cell_ratio_1x.csv file and MERFISH "
    "simMERFISH_20.RDS/gtSpotTopics remain absent"
)

FUNCTION_ORDER = [
    "quality_control",
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "deconvolution",
    "pathway_enrichment",
    "cell_communication",
    "gene_regulatory_network",
]

FUNCTION_ALIASES = {
    "QC": "quality_control",
    "QC/SVG": "quality_control",
    "QC/Deconvolution": "quality_control",
    "SVG": "spatial_variable_genes",
    "Cell_Communication": "cell_communication",
    "Deconvolution": "deconvolution",
    "Pathway": "pathway_enrichment",
    "Cell_Type_Annotation": "cell_type_annotation",
    "GRN": "gene_regulatory_network",
}

TOOL_ALIASES = {
    "SPARK-X": "sparkx",
    "SPARK": "spark",
    "Spanve": "spanve",
    "SpatialDE": "spatialde",
    "nnSVG": "nnsvg",
    "scGCO": "scgco",
    "somde": "somde",
    "CellChat": "cellchat",
    "SpaCCI": "spacci",
    "CellNEST": "cellnest",
    "cellphonedb": "cellphonedb",
    "commot": "commot",
    "spatialdm": "spatialdm",
    "SingleR": "singler",
    "STAMapper": "stamapper",
    "celltypist": "celltypist",
    "scvi": "scanvi",
    "tangram": "tangram",
    "spacexr": "rctd",
    "SPOTlight": "spotlight",
    "CARD": "card",
    "Giotto": "giotto",
    "AUCell": "aucell",
    "GSVA": "gsva",
    "clusterProfiler": "clusterprofiler",
    "fgsea": "fgsea",
    "gseapy": "gseapy",
    "decoupler": "decoupler",
    "GENIE3": "genie3",
    "arboreto": "arboreto",
    "pyscenic": "pyscenic",
    "celloracle": "celloracle",
    "scenicplus": "scenicplus",
    "dictys": "dictys",
    "SCING": "scing",
    "scing": "scing",
    "SCRIPro": "scripro",
    "scripro": "scripro",
    "scrublet": "scrublet",
    "CellBender": "cellbender",
    "cellbender": "cellbender",
    "DropletUtils": "dropletutils",
    "dropletutils": "dropletutils",
    "scDblFinder": "scdblfinder",
    "scdblfinder": "scdblfinder",
    "singleCellTK": "singlecelltk",
    "singlecelltk": "singlecelltk",
    "SoupX": "soupx",
    "soupx": "soupx",
    "scanpy": "scanpy",
    "squidpy": "squidpy",
    "Seurat": "seurat",
    "SpatialExperiment": "spatialexperiment",
    "BayesSpace": "bayesspace",
    "BayesTME": "bayestme",
    "conST": "const",
    "DeepST": "deepst",
    "MENDER": "mender",
    "Nicheformer": "nicheformer",
    "PRECAST": "precast",
    "SEDR": "sedr",
    "SPACEL": "spacel",
    "SPACEL-Splane": "spacel",
    "SpaGCN": "spagcn",
    "Spatial-MGCN": "spatialmgcn",
    "SpatialPCA": "spatialpca",
    "STAGATE": "stagate",
    "stLearn": "stlearn",
}

FUNCTION_TOOL_ALIASES = {
    ("cell_type_annotation", "scvi"): "scanvi",
    ("deconvolution", "scvi"): "scvi",
    ("cell_type_annotation", "spacexr"): "rctd",
    ("deconvolution", "spacexr"): "rctd",
}

CATALOG: dict[str, dict[str, str]] = {
    "quality_control": {
        "cellbender": "CellBender is a standalone denoising/QC method; retained raw 10x h5 Agent contract evidence exists when qc_cellbender_result.v1 artifacts are present",
        "dropletutils": "DropletUtils emptyDrops/barcode-rank QC method; retained isolated-R Agent contract evidence exists when qc_dropletutils_result.v1 artifacts are present",
        "scdblfinder": "scDblFinder doublet-detection method; retained isolated-R Agent contract evidence exists when qc_scdblfinder_result.v1 artifacts are present",
        "scrublet": "current Core8 QC doublet-detection route",
        "singlecelltk": "singleCellTK integrated per-cell QC route; retained isolated-R Agent contract evidence exists when qc_singlecelltk_result.v1 artifacts are present",
        "soupx": "SoupX ambient-RNA adjustment route with retained Agent evidence when bounded SoupX contracts exist; route/schema evidence only unless ambient GT is available",
    },
    "spatial_domain_detection": {
        "adept": "retained bounded Agent route via ADEPT runner",
        "banksy": "direct SDD route",
        "bass": "retained bounded Agent-style BASS contract through isolated r_spatial runner when bass_domains evidence exists",
        "bayesspace": "retained bounded Agent-style SDD contract evidence exists",
        "bayestme": "registered SDD tool, but installed BayesTME API is deconvolution/spatial transcriptional programs rather than native SDD domain clustering",
        "ccst": "retained bounded Agent-style SDD contract evidence exists",
        "const": "retained bounded Agent-style SDD contract evidence exists",
        "deepst": "retained bounded Agent-style SDD contract evidence exists",
        "graphst": "direct SDD route",
        "mender": "retained bounded Agent-style SDD contract evidence exists; current bounded route uses a leiden_proxy cell-type input caveat",
        "nicheformer": "retained contract is currently Nicheformer-fallback(PCA+KMeans) and must not count as native Nicheformer evidence",
        "novae": "retained bounded Agent-style SDD contract evidence exists",
        "precast": "retained bounded Agent-style SDD contract evidence exists",
        "sedr": "retained bounded Agent-style SDD contract evidence exists",
        "spaceflow": "retained bounded Agent-style SDD contract evidence exists; current bounded route uses fallback KMeans segmentation after embedding",
        "spacel": "retained bounded Agent-style SDD contract evidence exists",
        "spagcn": "retained bounded Agent-style SDD contract evidence exists",
        "spatialmgcn": "retained bounded Agent-style SDD contract evidence exists",
        "spatialpca": "retained bounded Agent-style SDD contract evidence exists",
        "stagate": "Core8/domain route",
        "stlearn": "retained bounded Agent-style SDD contract evidence exists; current bounded route is no-image PCA/KMeans evidence, not full histology stSME",
    },
    "spatial_variable_genes": {
        "moran_i": "fast Agent SVG route",
        "sparkx": "standalone bounded metric leader; should be Agent-routable",
        "spanve": "standalone bounded metric route",
        "nnsvg": "standalone bounded metric route",
        "spatialde": "partial bounded metric route with scalability limitation",
        "spark": "R SVG package; retained single-function Agent direct-template route exists when SPARK contract artifacts are present",
        "scgco": "scGCO Python/source route with retained single-function Agent direct-template evidence when scGCO contract artifacts are present",
        "somde": "SOMDE Python route with retained single-function Agent direct-template evidence when SOMDE contract artifacts are present",
    },
    "cell_type_annotation": {
        "celltypist": "Agent Cell Type route",
        "scanpy": "Scanpy ingest reference label-transfer route with retained Agent direct-template evidence when scanpy contract artifacts are present",
        "scanvi": "Agent Cell Type route",
        "singler": "Agent Cell Type route and accuracy policy leader",
        "stamapper": "Agent Cell Type route with preprocessing caveats",
        "rctd": "Cell Type-like bounded trial and deconvolution route",
        "tangram": "Cell Type-like bounded trial and deconvolution route",
        "seurat": "Seurat FindTransferAnchors/TransferData reference label-transfer route with retained Agent evidence when Seurat contract artifacts are present",
        "azimuth": "R package available; no retained Agent route",
        "celldex": "Celldex reference-provider route with retained single-function Agent evidence when Celldex+SingleR contract artifacts are present; Celldex is a reference provider, not a standalone annotation algorithm",
        "sctype": "scType marker-database scoring route with retained single-function Agent evidence when scType contract artifacts are present; not a reference-atlas label-transfer benchmark",
        "celltrek": "R package available; no retained Agent route",
        "spatialanno": "SpatialAnno marker-derived annotation route with retained single-function Agent evidence when SpatialAnno contract artifacts are present; not a reference-atlas label-transfer benchmark",
    },
    "deconvolution": {
        "tangram": "Agent Deconvolution route",
        "rctd": "Agent Deconvolution route via spacexr",
        "spotlight": "Agent Deconvolution route",
        "card": "CARD R route with retained single-function Agent direct-template evidence when CARD contract artifacts are present",
        "destvi": "scvi-tools DestVI route with retained single-function Agent direct-template evidence when DestVI contract artifacts are present",
        "cell2location": "cell2location route with retained single-function Agent direct-template evidence when cell2location contract artifacts are present",
        "stdeconvolve": "STdeconvolve reference-free LDA topic route with retained single-function Agent evidence; topic_* outputs are not named biological cell types without downstream annotation",
        "berglund": RETAINED_SEQFISH_DECONVOLUTION_NOTE,
        "dstg": RETAINED_SEQFISH_DECONVOLUTION_NOTE,
        "nmfreg": RETAINED_SEQFISH_DECONVOLUTION_NOTE,
        "sd2": RETAINED_SEQFISH_DECONVOLUTION_NOTE,
        "spicemix": RETAINED_SEQFISH_DECONVOLUTION_NOTE,
        "stereoscope": RETAINED_SEQFISH_DECONVOLUTION_NOTE,
        "stride": RETAINED_SEQFISH_DECONVOLUTION_NOTE,
        "giotto": "R package available; no retained deconvolution Agent route",
        "scvi": "Python package available; no retained deconvolution Agent route",
    },
    "pathway_enrichment": {
        "gseapy": "Agent Pathway route",
        "fgsea": "Agent Pathway route",
        "clusterprofiler": "Agent Pathway route",
        "decoupler": "Agent Pathway route",
        "aucell": "Agent Pathway route",
        "gsva": "Agent Pathway route",
        "msigdbr": "gene-set resource package; not a standalone Agent route",
    },
    "cell_communication": {
        "commot": "Agent native/bounded CCI route",
        "commot_lr_coexpression": "Agent LR coexpression bridge route",
        "cellchat": "Agent CCI route",
        "cellphonedb": "Agent CCI route and claim-ready standalone route",
        "spatialdm": "Agent CCI route",
        "spacci": "claim-ready standalone route; retained Agent/Core8 route present when SpaCCI contract artifacts exist",
        "cellnest": "source-ready package; retained bounded Agent route is counted when CellNEST contract artifacts exist; route/schema evidence only, not a leaderboard claim",
    },
    "gene_regulatory_network": {
        "arboreto": "Agent GRN route",
        "genie3": "Agent GRN route",
        "pyscenic": "Agent GRN route",
        "celloracle": "CellOracle bounded Links route with retained single-function Agent direct-template evidence; route/schema interpretation evidence only, not a prior-network leaderboard claim",
        "scenicplus": "SCENIC+ bounded TF-target/eRegulon Agent route is retained; full enhancer-to-gene/cistrome/DEM/leaderboard workflow is not claimed",
        "dictys": "Dictys bounded network reconstruct stage has retained Agent evidence; full chromatin-aware footprint/HOMER/binlinking pipeline is not claimed",
        "scing": "SCING bounded builder-stage Agent adapter route exists; no full bagging/merge consensus claim",
        "scripro": "SCRIPro bounded RNA/LISA reference-stage Agent route exists; full metacell ISD or multiome workflow is not claimed",
    },
}

CANONICAL_QC_TOOLS = set(CATALOG["quality_control"])
DEPENDENCY_ONLY_TOOLS: dict[str, set[str]] = {
    "gene_regulatory_network": {"ctxcore", "dask", "distributed"},
}

AGENT_TOOL_NORMALIZATION = {
    "graphst_domains": "graphst",
    "banksy_domains": "banksy",
    "stagate_domains": "stagate",
    "cellchat_spatial_probability": "cellchat",
    "cellphonedb_statistical": "cellphonedb",
    "spatialdm_global_zscore": "spatialdm",
    "spacci_global_pvalue": "spacci",
    "commot_native_spatial_communication": "commot",
    "commot_import_plus_lr_coexpression_smoke": "commot_lr_coexpression",
    "gseapy_prerank_plus_ora": "gseapy",
    "fgsea_prerank": "fgsea",
    "clusterprofiler_gsea": "clusterprofiler",
    "decoupler_activity_ulm": "decoupler",
    "decoupler_ora": "decoupler",
    "gsva_ssgsea": "gsva",
    "arboreto_grnboost2": "arboreto",
    "pyscenic_grnboost2": "pyscenic",
}

PROXY_MARKERS = ("proxy", "fallback")


def build_agent_tool_gap_matrix(root: Path) -> dict[str, Any]:
    root = Path(root)
    env_tools = _collect_environment_tools(root)
    agent_tools, agent_examples, proxy_tools, proxy_examples, blocked_tools, blocked_examples = _collect_agent_tools(root)
    metric_tools, metric_examples = _collect_metric_tools(root)

    rows: list[dict[str, Any]] = []
    for function in FUNCTION_ORDER:
        tools = set(CATALOG.get(function, {}))
        tools.update(env_tools.get(function, set()))
        tools.update(agent_tools.get(function, set()))
        tools.update(proxy_tools.get(function, set()))
        tools.update(blocked_tools.get(function, set()))
        tools.update(metric_tools.get(function, set()))
        for tool in sorted(tools):
            env_ready = tool in env_tools.get(function, set()) or tool in CATALOG.get(function, {})
            agent_connected = tool in agent_tools.get(function, set())
            agent_route_blocked = tool in blocked_tools.get(function, set())
            proxy_detected = tool in proxy_tools.get(function, set())
            metric_available = tool in metric_tools.get(function, set())
            status, reason = _row_status(
                function=function,
                tool=tool,
                env_ready=env_ready,
                agent_connected=agent_connected,
                agent_route_blocked=agent_route_blocked,
                proxy_detected=proxy_detected,
                metric_available=metric_available,
            )
            rows.append(
                {
                    "function": function,
                    "tool": tool,
                    "environment_ready_or_catalogued": env_ready,
                    "agent_connected": agent_connected,
                    "agent_route_blocked": agent_route_blocked,
                    "proxy_or_fallback_detected": proxy_detected,
                    "metric_evidence_available": metric_available,
                    "status": status,
                    "reason": reason,
                    "agent_evidence": sorted(
                        agent_examples.get((function, tool), set()) | proxy_examples.get((function, tool), set())
                    )[:5],
                    "agent_blocked_evidence": sorted(blocked_examples.get((function, tool), set()))[:5],
                    "metric_evidence": sorted(metric_examples.get((function, tool), []))[:5],
                    "catalog_note": CATALOG.get(function, {}).get(tool, ""),
                }
            )

    summary = _build_summary(rows)
    return {
        "schema_version": SCHEMA_VERSION,
        "scope": "all_8_functions_agent_tool_gap_matrix",
        "summary": summary,
        "functions": _summarize_functions(rows),
        "rows": rows,
        "guardrails": [
            "Agent integration is prioritized over full leaderboard reproduction.",
            "Standalone metric evidence does not count as Agent-connected unless a retained Agent/bridge/contract route exists.",
            "Proxy/fallback rows are tracked but should not be over-read as real tool benchmark evidence.",
        ],
    }


def write_agent_tool_gap_matrix(root: Path, *, out_json: Path, out_md: Path) -> dict[str, Any]:
    matrix = build_agent_tool_gap_matrix(root)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(matrix, indent=2, ensure_ascii=False), encoding="utf-8")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render_markdown(matrix), encoding="utf-8")
    return matrix


def render_markdown(matrix: dict[str, Any]) -> str:
    summary = matrix["summary"]
    lines = [
        "# Agent Tool Gap Matrix",
        "",
        "Generated from retained environment probes, Agent/Core8 contracts, and metric artifacts.",
        "",
        "## Summary",
        "",
        f"- functions: `{summary['function_count']}`",
        f"- tool rows: `{summary['tool_row_count']}`",
        f"- Agent-connected tools: `{summary['agent_connected_count']}`",
        f"- Agent-routed blocked tools: `{summary['agent_route_blocked_count']}`",
        f"- proxy/fallback rows detected: `{summary['proxy_or_fallback_detected_count']}`",
        f"- tools with metric evidence: `{summary['metric_evidence_count']}`",
        f"- tools needing Agent route: `{summary['needs_agent_route_count']}`",
        f"- blocked/environment-only rows: `{summary['blocked_or_environment_only_count']}`",
        "",
        "## Function Summary",
        "",
        "| function | tools | Agent-connected | Agent-blocked | metric evidence | needs route | blocked/env-only |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in matrix["functions"]:
        lines.append(
            "| {function} | {tool_count} | {agent_connected_count} | {agent_route_blocked_count} | {metric_evidence_count} | {needs_agent_route_count} | {blocked_or_environment_only_count} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "## Tool Rows",
            "",
            "| function | tool | Agent | metric | status | reason |",
            "|---|---|---:|---:|---|---|",
        ]
    )
    for row in matrix["rows"]:
        lines.append(
            "| {function} | `{tool}` | {agent} | {metric} | `{status}` | {reason} |".format(
                function=row["function"],
                tool=row["tool"],
                agent="yes" if row["agent_connected"] else "no",
                metric="yes" if row["metric_evidence_available"] else "no",
                status=row["status"],
                reason=(row["reason"] or "").replace("|", "\\|"),
            )
        )
    return "\n".join(lines) + "\n"


def _collect_environment_tools(root: Path) -> dict[str, set[str]]:
    by_function: dict[str, set[str]] = defaultdict(set)
    core5 = _read_json_or_none(root / "docs/core5_environment_status.json")
    if isinstance(core5, list):
        for item in core5:
            if not isinstance(item, dict):
                continue
            if item.get("status") not in {"ready", "source-ready"}:
                continue
            function = str(item.get("function") or "")
            if function in {"environment", "common"}:
                continue
            for part in function.split("/"):
                canonical_function = FUNCTION_ALIASES.get(part)
                if canonical_function:
                    tool = _canonical_tool_for_function(canonical_function, str(item.get("name") or ""))
                    if canonical_function == "quality_control" and tool not in CANONICAL_QC_TOOLS:
                        continue
                    if tool in DEPENDENCY_ONLY_TOOLS.get(canonical_function, set()):
                        continue
                    if tool and not tool.endswith("_repository"):
                        by_function[canonical_function].add(tool)

    new_status = _read_json_or_none(root / "docs/new_function_environment_status.json")
    if isinstance(new_status, dict):
        for section in ("python_modules", "r_packages"):
            groups = new_status.get(section) or {}
            if not isinstance(groups, dict):
                continue
            for function, tools in groups.items():
                canonical_function = FUNCTION_ALIASES.get(str(function))
                if not canonical_function or not isinstance(tools, dict):
                    continue
                for name, available in tools.items():
                    if available:
                        tool = _canonical_tool_for_function(canonical_function, str(name))
                        if canonical_function == "quality_control" and tool not in CANONICAL_QC_TOOLS:
                            continue
                        if tool in DEPENDENCY_ONLY_TOOLS.get(canonical_function, set()):
                            continue
                        by_function[canonical_function].add(tool)
    return by_function


def _collect_agent_tools(
    root: Path,
) -> tuple[
    dict[str, set[str]],
    dict[tuple[str, str], set[str]],
    dict[str, set[str]],
    dict[tuple[str, str], set[str]],
    dict[str, set[str]],
    dict[tuple[str, str], set[str]],
]:
    by_function: dict[str, set[str]] = defaultdict(set)
    examples: dict[tuple[str, str], set[str]] = defaultdict(set)
    proxy_by_function: dict[str, set[str]] = defaultdict(set)
    proxy_examples: dict[tuple[str, str], set[str]] = defaultdict(set)
    blocked_by_function: dict[str, set[str]] = defaultdict(set)
    blocked_examples: dict[tuple[str, str], set[str]] = defaultdict(set)
    for path in _iter_contract_paths(root):
        payload = _read_json_or_none(path)
        if not isinstance(payload, dict) or payload.get("status") != "passed":
            continue
        for result in payload.get("results") or []:
            if not isinstance(result, dict) or result.get("status") != "passed":
                continue
            function = str(result.get("function") or "")
            raw_tool = str(result.get("tool") or "")
            tool = _canonical_tool_for_function(function, _normalize_agent_tool(raw_tool))
            if function not in FUNCTION_ORDER or not tool:
                continue
            if _is_proxy(tool):
                proxy_by_function[function].add(tool)
                proxy_examples[(function, tool)].add(_relative(root, path.parent))
            else:
                by_function[function].add(tool)
                examples[(function, tool)].add(_relative(root, path.parent))
    for path in sorted((root / "outputs").glob("contract_direct_sdd_smoke_*/result.json")):
        payload = _read_json_or_none(path)
        if not isinstance(payload, dict):
            continue
        for tool in _collect_sdd_actual_tools_from_accuracy(payload):
            by_function["spatial_domain_detection"].add(tool)
            examples[("spatial_domain_detection", tool)].add(_relative(root, path.parent))
    for path in _iter_agent_function_contract_paths(root):
        payload = _read_json_or_none(path)
        if not isinstance(payload, dict):
            continue
        if payload.get("schema_version") != "agent_function_result_contract.v1":
            continue
        if payload.get("status") == "blocked" and payload.get("blocked_by_resources") is True:
            function = str(payload.get("function") or "")
            raw_tool = str(payload.get("tool") or "")
            tool = _canonical_tool_for_function(function, _normalize_agent_tool(raw_tool))
            if function in FUNCTION_ORDER and tool:
                blocked_by_function[function].add(tool)
                blocked_examples[(function, tool)].add(_relative(root, path.parent))
            continue
        if payload.get("status") != "passed":
            continue
        function = str(payload.get("function") or "")
        raw_tool = str(payload.get("tool") or "")
        tool = _canonical_tool_for_function(function, _normalize_agent_tool(raw_tool))
        if function not in FUNCTION_ORDER or not tool:
            continue
        if _is_proxy(tool) or _agent_function_contract_uses_tool_fallback(path, payload, function, tool):
            proxy_by_function[function].add(tool)
            proxy_examples[(function, tool)].add(_relative(root, path.parent))
        else:
            by_function[function].add(tool)
            examples[(function, tool)].add(_relative(root, path.parent))
    for function, tools in by_function.items():
        for tool in tools:
            blocked_by_function[function].discard(tool)
            blocked_examples.pop((function, tool), None)
    return by_function, examples, proxy_by_function, proxy_examples, blocked_by_function, blocked_examples


def _collect_metric_tools(root: Path) -> tuple[dict[str, set[str]], dict[tuple[str, str], set[str]]]:
    by_function: dict[str, set[str]] = defaultdict(set)
    examples: dict[tuple[str, str], set[str]] = defaultdict(set)

    _collect_svg_metrics(root, by_function, examples)
    _collect_cell_type_metrics(root, by_function, examples)
    _collect_deconvolution_metrics(root, by_function, examples)
    _collect_cci_metrics(root, by_function, examples)
    _collect_pathway_metrics(root, by_function, examples)
    _collect_grn_metrics(root, by_function, examples)
    _collect_qc_metrics(root, by_function, examples)
    _collect_sdd_metrics(root, by_function, examples)
    return by_function, examples


def _collect_svg_metrics(root: Path, by_function: dict[str, set[str]], examples: dict[tuple[str, str], set[str]]) -> None:
    for path in [
        root / "data/derived/_audits/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json",
        root / "data/derived/_audits/svg_selection_evidence_20260603/svg_selection_evidence.v1.json",
    ]:
        payload = _read_json_or_none(path)
        if not isinstance(payload, dict):
            continue
        for key in ("by_method", "methods"):
            methods = payload.get(key) or {}
            if isinstance(methods, dict):
                for method in methods:
                    tool = _canonical_tool(str(method))
                    by_function["spatial_variable_genes"].add(tool)
                    examples[("spatial_variable_genes", tool)].add(_relative(root, path))
        for run in payload.get("runs") or []:
            if isinstance(run, dict) and run.get("status") in {None, "completed"}:
                tool = _canonical_tool(str(run.get("method") or run.get("tool") or ""))
                if tool:
                    by_function["spatial_variable_genes"].add(tool)
                    examples[("spatial_variable_genes", tool)].add(_relative(root, path))


def _collect_cell_type_metrics(root: Path, by_function: dict[str, set[str]], examples: dict[tuple[str, str], set[str]]) -> None:
    path = root / "outputs/overnight_core8_20260604_2224/cell_type_recommended_v1_all15_summary.v1.json"
    payload = _read_json_or_none(path)
    if isinstance(payload, dict):
        for row in payload.get("by_tool_mean_accuracy") or []:
            if isinstance(row, dict):
                tool = _canonical_tool(str(row.get("tool") or ""))
                if tool:
                    by_function["cell_type_annotation"].add(tool)
                    examples[("cell_type_annotation", tool)].add(_relative(root, path))
    for contract_path in _iter_agent_function_contract_paths(root):
        contract = _read_json_or_none(contract_path)
        if not isinstance(contract, dict):
            continue
        if contract.get("schema_version") != "agent_function_result_contract.v1":
            continue
        if contract.get("status") != "passed" or contract.get("function") != "cell_type_annotation":
            continue
        metrics = contract.get("metrics")
        if not isinstance(metrics, dict):
            continue
        if not any(key in metrics for key in ("accuracy", "macro_f1", "weighted_f1", "n_joined_cells")):
            continue
        tool = _canonical_tool_for_function("cell_type_annotation", str(contract.get("tool") or ""))
        if tool:
            by_function["cell_type_annotation"].add(tool)
            examples[("cell_type_annotation", tool)].add(_relative(root, contract_path))


def _collect_deconvolution_metrics(root: Path, by_function: dict[str, set[str]], examples: dict[tuple[str, str], set[str]]) -> None:
    evidence = root / "data/derived/_audits/deconvolution_trials/deconvolution_adapter_evidence.v1.json"
    payload = _read_json_or_none(evidence)
    if isinstance(payload, dict):
        for row in payload.get("tools") or []:
            if isinstance(row, dict):
                tool = _canonical_tool(str(row.get("tool") or ""))
                if tool:
                    by_function["deconvolution"].add(tool)
                    examples[("deconvolution", tool)].add(_relative(root, evidence))
    for path in sorted((root / "outputs/overnight_core8_20260604_2224").glob("deconv_*/*summary*.json")):
        payload = _read_json_or_none(path)
        if isinstance(payload, dict):
            tool = _canonical_tool(str(payload.get("tool") or ""))
            if tool:
                by_function["deconvolution"].add(tool)
                examples[("deconvolution", tool)].add(_relative(root, path))

    seqfish_metrics = root / SEQFISH_SPATIALDWLS_METRICS_JSON
    seqfish_payload = _read_json_or_none(seqfish_metrics)
    if isinstance(seqfish_payload, dict) and (
        seqfish_payload.get("schema_version") == "deconvolution_seqfish_spatialdwls_gt_metrics.v1"
    ):
        for row in seqfish_payload.get("results") or []:
            if not isinstance(row, dict):
                continue
            tool = _canonical_tool_for_function("deconvolution", str(row.get("method") or ""))
            if not tool:
                continue
            if not {"JSD_median", "total_RMSE", "alignment"}.issubset(row):
                continue
            by_function["deconvolution"].add(tool)
            examples[("deconvolution", tool)].add(_relative(root, seqfish_metrics))


def _collect_cci_metrics(root: Path, by_function: dict[str, set[str]], examples: dict[tuple[str, str], set[str]]) -> None:
    path = root / "data/derived/_audits/cell_communication_trials/cci_claim_readiness_audit.v1.json"
    payload = _read_json_or_none(path)
    if isinstance(payload, dict):
        for row in payload.get("tool_summary") or []:
            if isinstance(row, dict):
                tool = _canonical_tool(str(row.get("tool") or ""))
                if tool:
                    by_function["cell_communication"].add(tool)
                    examples[("cell_communication", tool)].add(_relative(root, path))

    lr_path = root / "data/derived/_audits/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json"
    lr_payload = _read_json_or_none(lr_path)
    if isinstance(lr_payload, dict):
        if (
            lr_payload.get("schema_version") == "commot_lr_coexpression_metric_evidence.v1"
            and _canonical_tool(str(lr_payload.get("tool") or "")) == "commot_lr_coexpression"
            and isinstance(lr_payload.get("metrics"), dict)
        ):
            by_function["cell_communication"].add("commot_lr_coexpression")
            examples[("cell_communication", "commot_lr_coexpression")].add(_relative(root, lr_path))

    cellnest_path = root / "data/derived/_audits/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json"
    cellnest_payload = _read_json_or_none(cellnest_path)
    if isinstance(cellnest_payload, dict):
        if (
            cellnest_payload.get("schema_version") == "cellnest_bounded_metric_evidence.v1"
            and _canonical_tool(str(cellnest_payload.get("tool") or "")) == "cellnest"
            and cellnest_payload.get("evidence_level") == "bounded_route_schema_metric_table"
            and cellnest_payload.get("benchmark_claim_ready") is False
            and cellnest_payload.get("leaderboard_claim_ready") is False
            and cellnest_payload.get("metrics_claim") == "route_schema_evidence_only"
            and isinstance(cellnest_payload.get("route_metrics"), dict)
            and isinstance(cellnest_payload.get("schema_metrics"), dict)
        ):
            by_function["cell_communication"].add("cellnest")
            examples[("cell_communication", "cellnest")].add(_relative(root, cellnest_path))


def _collect_pathway_metrics(root: Path, by_function: dict[str, set[str]], examples: dict[tuple[str, str], set[str]]) -> None:
    patterns = {
        "gseapy": "pathway_gseapy_*/*recovery_metrics.v1.json",
        "fgsea": "pathway_fgsea_*/*recovery_metrics.v1.json",
        "clusterprofiler": "pathway_clusterprofiler_*/*recovery_metrics.v1.json",
        "decoupler": "pathway_decoupler_*/*.json",
        "aucell": "pathway_aucell_*/*.json",
        "gsva": "pathway_gsva_*/*.json",
    }
    output_root = root / "outputs/overnight_core8_20260604_2224"
    for tool, pattern in patterns.items():
        for path in output_root.glob(pattern):
            by_function["pathway_enrichment"].add(tool)
            examples[("pathway_enrichment", tool)].add(_relative(root, path))


def _collect_grn_metrics(root: Path, by_function: dict[str, set[str]], examples: dict[tuple[str, str], set[str]]) -> None:
    for path in [
        root / "outputs/overnight_core8_20260604_2224/grn_genie3_cross_input_summary_20260605.v1.json",
    ]:
        payload = _read_json_or_none(path)
        if isinstance(payload, dict):
            tool = _canonical_tool(str(payload.get("tool") or "genie3"))
            by_function["gene_regulatory_network"].add(tool)
            examples[("gene_regulatory_network", tool)].add(_relative(root, path))


def _collect_qc_metrics(root: Path, by_function: dict[str, set[str]], examples: dict[tuple[str, str], set[str]]) -> None:
    for path in sorted((root / "outputs").glob("qc_*/*scrublet*.json")):
        by_function["quality_control"].add("scrublet")
        examples[("quality_control", "scrublet")].add(_relative(root, path))
    for contract_path in _iter_agent_function_contract_paths(root):
        contract = _read_json_or_none(contract_path)
        if not isinstance(contract, dict):
            continue
        if contract.get("schema_version") != "agent_function_result_contract.v1":
            continue
        if contract.get("status") != "passed" or contract.get("function") != "quality_control":
            continue
        metrics = contract.get("metrics")
        if not isinstance(metrics, dict) or not metrics:
            continue
        tool = _canonical_tool_for_function("quality_control", str(contract.get("tool") or ""))
        if tool:
            by_function["quality_control"].add(tool)
            examples[("quality_control", tool)].add(_relative(root, contract_path))


def _collect_sdd_metrics(root: Path, by_function: dict[str, set[str]], examples: dict[tuple[str, str], set[str]]) -> None:
    stagate_path = root / "data/derived/_audits/sdd_trials/stagate_sdd_metric_evidence.v1.json"
    stagate_payload = _read_json_or_none(stagate_path)
    if (
        isinstance(stagate_payload, dict)
        and stagate_payload.get("schema_version") == "stagate_sdd_metric_evidence.v1"
        and stagate_payload.get("function") == "spatial_domain_detection"
        and _canonical_tool(str(stagate_payload.get("tool") or "")) == "stagate"
        and stagate_payload.get("evidence_level") == "bounded_retained_agent_output_metric_table"
        and stagate_payload.get("benchmark_claim_ready") is False
        and stagate_payload.get("not_full_sdd_leaderboard") is True
        and isinstance(stagate_payload.get("metrics"), dict)
    ):
        metrics = stagate_payload["metrics"]
        if metrics.get("domain_column") == "stagate_domains" and all(key in metrics for key in ("ari", "nmi", "pas")):
            by_function["spatial_domain_detection"].add("stagate")
            examples[("spatial_domain_detection", "stagate")].add(_relative(root, stagate_path))

    for path in sorted((root / "outputs").glob("contract_direct_sdd_smoke_*/result.json")):
        payload = _read_json_or_none(path)
        if not isinstance(payload, dict) or not payload.get("accuracy"):
            continue
        for tool in _collect_sdd_actual_tools_from_accuracy(payload):
            by_function["spatial_domain_detection"].add(tool)
            examples[("spatial_domain_detection", tool)].add(_relative(root, path))
    for contract_path in _iter_agent_function_contract_paths(root):
        contract = _read_json_or_none(contract_path)
        if not isinstance(contract, dict):
            continue
        if contract.get("schema_version") != "agent_function_result_contract.v1":
            continue
        if contract.get("status") != "passed" or contract.get("function") != "spatial_domain_detection":
            continue
        metrics = contract.get("metrics")
        if not isinstance(metrics, dict):
            continue
        if not any(key in metrics for key in ("domain_column", "ari", "nmi", "pas", "n_domains")):
            continue
        tool = _canonical_tool_for_function("spatial_domain_detection", str(contract.get("tool") or ""))
        if _agent_function_contract_uses_tool_fallback(contract_path, contract, "spatial_domain_detection", tool):
            continue
        if tool:
            by_function["spatial_domain_detection"].add(tool)
            examples[("spatial_domain_detection", tool)].add(_relative(root, contract_path))


def _iter_contract_paths(root: Path) -> list[Path]:
    paths = []
    for base in [
        root / "outputs/overnight_core8_20260604_2224",
        root / "outputs/core8_real_chained_wt4_20260605_172802",
        root / "outputs/core8_real_chained_wt4_20260605_173404_rerun",
        root / "outputs/overnight_agent_tool_integration_20260605",
        root / "outputs/core8_combined_bridge_smoke_script_20260604",
    ]:
        if base.is_dir():
            paths.extend(path for path in base.rglob("core8_result_contract.v1.json") if "_dryrun" not in path.as_posix())
    return sorted(paths)


def _iter_agent_function_contract_paths(root: Path) -> list[Path]:
    paths = []
    output_root = root / "outputs"
    if output_root.is_dir():
        paths.extend(
            path
            for path in output_root.rglob("agent_function_result_contract.v1.json")
            if "_dryrun" not in path.as_posix()
        )
    for base in [
        root / "outputs/overnight_agent_tool_integration_20260605",
    ]:
        if base.is_dir():
            paths.extend(path for path in base.rglob("agent_function_result_contract.v1.json") if "_dryrun" not in path.as_posix())
    if output_root.is_dir():
        for base in sorted(output_root.glob("sdd_agent_contract_batch_*")):
            if base.is_dir():
                paths.extend(
                    path
                    for path in base.rglob("agent_function_result_contract.v1.json")
                    if "_dryrun" not in path.as_posix()
                )
    lightcheck_root = root / "outputs"
    if lightcheck_root.is_dir():
        paths.extend(
            path
            for path in lightcheck_root.glob("grn_agent_lightcheck_*/agent_function_result_contract.v1.json")
            if "_dryrun" not in path.as_posix()
        )
    return sorted(set(paths))


def _row_status(
    *,
    function: str,
    tool: str,
    env_ready: bool,
    agent_connected: bool,
    agent_route_blocked: bool,
    proxy_detected: bool,
    metric_available: bool,
) -> tuple[str, str]:
    if agent_route_blocked:
        special = _special_blocker(function, tool)
        if special:
            return "agent_route_blocked_by_runtime_requirements", special
        return (
            "agent_route_blocked_by_runtime_requirements",
            "Agent route was selected and retained a blocked contract, but resources or canonical input modalities required to execute the tool are missing.",
        )
    if proxy_detected:
        return "proxy_or_fallback_not_counted", "Retained contract contains a proxy/fallback route; this is tracked but not counted as a real Agent tool."
    if agent_connected:
        if function == "cell_type_annotation" and tool == "celltrek":
            return (
                "agent_connected_coordinate_mapping_evidence",
                "Retained CellTrek Agent route maps scRNA-seq cells to ST coordinates; this is bounded coordinate-mapping evidence, not ST spot label-transfer Accuracy/Macro F1 evidence.",
            )
        if metric_available:
            return (
                "agent_connected_with_metric_evidence",
                "Agent route and bounded metric/contract evidence are present; this is not a "
                "paper-aligned leaderboard claim unless explicitly marked claim-ready.",
            )
        if function == "gene_regulatory_network":
            return (
                "agent_connected_route_schema_evidence",
                "Retained GRN Agent route writes bounded grn_result.v1 route/schema evidence; no motif/prior-network leaderboard metric is claimed.",
            )
        return "agent_connected_needs_metric_table", "Agent route is present; add bounded metric table only if needed."
    if metric_available:
        return "standalone_metric_needs_agent_route", "Standalone metric evidence exists, but no retained Agent route was found."
    if env_ready:
        special = _special_blocker(function, tool)
        if special:
            return "blocked_or_environment_only", special
        route_gap = _special_route_gap(function, tool)
        if route_gap:
            return "environment_ready_needs_agent_route", route_gap
        return "environment_ready_needs_agent_route", "Environment/catalog entry exists, but no retained Agent route was found."
    return "not_available_or_not_catalogued", "Tool is not currently detected by probes or retained artifacts."


def _special_blocker(function: str, tool: str) -> str:
    if function == "spatial_domain_detection" and tool == "bayestme":
        return (
            "BayesTME is installed, but the local BayesTME 1.0.0 API exposes "
            "reference-free deconvolution and spatial transcriptional program "
            "workflows, not a native spatial-domain clustering output. A forced "
            "cell-type-probability argmax route would be a proxy and must not be "
            "counted as canonical SDD Agent evidence."
        )
    if function == "spatial_domain_detection" and tool == "nicheformer":
        return (
            "Nicheformer has a real Agent route through `nicheformer_env`, and "
            "the local source/vocabulary are present, but native execution is "
            "blocked until the published pretrained checkpoint is supplied at "
            "`baselines/tools_src/nicheformer-main/data/pretrained_models/nicheformer.ckpt` "
            "or via `SE_NICHEFORMER_CHECKPOINT`. The old retained "
            "`Nicheformer-fallback(PCA+KMeans,k=7)` artifact is proxy-only and "
            "must not count as native Nicheformer evidence."
        )
    if function == "spatial_domain_detection" and tool == "bass":
        return (
            "BASS appears in selected_tools/candidate plans, but selected_tools alone is not evidence. "
            "The old Rcpp ABI load failure is caused by default user-level R library pollution; isolated "
            "r_spatial loading can import BASS. Count BASS only when a real retained bass_domains artifact exists."
        )
    if function == "spatial_variable_genes" and tool == "squidpy":
        return "Squidpy is a spatial graph/autocorrelation support package here; the retained standalone SVG route is tracked as moran_i, not a separate squidpy row."
    if function == "spatial_variable_genes" and tool == "spatialexperiment":
        return "SpatialExperiment is an R data container/resource for SVG workflows, not a standalone retained SVG Agent route."
    if function == "deconvolution" and tool == "card":
        return "Environment is ready, but no retained bounded Agent deconvolution route exists yet."
    if function == "deconvolution" and tool == "giotto":
        return (
            "Giotto is a broad spatial framework/support row here; the Giotto DWLS deconvolution "
            "capability is counted under `spatialdwls` only when retained SpatialDWLS Agent contracts "
            "exist. Do not count generic `giotto` as a separate deconvolution route; seqFISH+ "
            "JSD/RMSE metric evidence is attributed to the scored method rows, not this framework row."
        )
    if function == "deconvolution" and tool == "scvi":
        return (
            "scvi-tools is a broad framework/support row here; the scvi-tools deconvolution capability "
            "is counted under `destvi` only when retained DestVI Agent contracts exist. Do not count "
            "generic `scvi` as a separate deconvolution route; seqFISH+ JSD/RMSE metric evidence is "
            "attributed to the scored method rows, not this framework row."
        )
    if function == "gene_regulatory_network" and tool == "celloracle":
        return "Environment is available, but no retained Core8 Agent route or leaderboard truth is present."
    if function == "gene_regulatory_network" and tool == "dictys":
        return (
            "Dictys is importable, but no retained bounded Dictys network-reconstruct Agent contract "
            "was found in this evidence set. A full canonical Dictys chromatin-aware pipeline still "
            "requires scRNA-seq plus scATAC-seq/chromatin or trajectory-compatible inputs and must not "
            "be claimed from import smoke or coexpression fallback."
        )
    if function == "gene_regulatory_network" and tool == "scenicplus":
        return (
            "SCENIC+ has isolated import smoke evidence, but a true Agent route requires runtime-complete "
            "multiomic scRNA/scATAC input plus motif/ranking resources and a retained grn_result.v1 "
            "adapter contract. These are tool-execution requirements, not benchmark-only test data; "
            "import smoke alone must not be counted as SCENIC+ GRN Agent evidence."
        )
    if function == "gene_regulatory_network" and tool == "scripro":
        return (
            "SCRIPro requires an independent SCRIPro/lisa stack plus hg38_scripro.h5/mm10_scripro.h5 "
            "and TF_target_RP.h5. Count only retained SCRIPro grn_result.v1 contracts; import smoke "
            "or coexpression fallback under the SCRIPro name must not count."
        )
    if function == "gene_regulatory_network" and tool in {"ctxcore", "dask", "distributed"}:
        return "GRN dependency/support package only; not a standalone retained GRN Agent route."
    if function == "pathway_enrichment" and tool == "msigdbr":
        return "msigdbr is a gene-set resource package, not a standalone retained Pathway Agent route."
    if function == "cell_type_annotation" and tool == "azimuth":
        return (
            "Azimuth R package is importable, but no local Azimuth reference bundle with ref.Rds/idx.annoy "
            "or AzimuthData is available for a true RunAzimuth route; ordinary Seurat reference transfer is "
            "already tracked as `seurat` and must not be counted again as Azimuth."
        )
    if function == "cell_type_annotation" and tool == "celltrek":
        return (
            "CellTrek R package is importable, but CellTrek is a spatial charting/mapping workflow requiring "
            "a dedicated scRNA-to-ST coordinate contract; it is not a simple reference label-transfer route in "
            "the current Cell Type Agent contract."
        )
    if function == "quality_control" and tool == "cellbender":
        return (
            "CellBender can be counted only when raw 10x h5 inputs are available and retained "
            "Agent contract artifacts show a real CellBender 0.3.0 checkpoint/output route. "
            "Ordinary h5ad QC must not be counted as CellBender."
        )
    if function == "quality_control" and tool in {"dropletutils", "scdblfinder", "singlecelltk"}:
        return f"{tool} must have a retained isolated-R Agent contract artifact; import checks alone must not be counted as QC Agent evidence."
    if function == "quality_control" and tool == "soupx":
        return (
            "SoupX is importable in R, but no retained bounded Agent contract was found. "
            "Count it only when qc_soupx_result.v1 Agent evidence exists; without ambient GT this is route/schema evidence only."
        )
    return ""


def _special_route_gap(function: str, tool: str) -> str:
    if function == "spatial_domain_detection" and tool == "adept":
        return "ADEPT is catalogued as an SDD candidate, but no retained adept_domains or Agent result artifact is present."
    return ""


def _build_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "function_count": len(FUNCTION_ORDER),
        "tool_row_count": len(rows),
        "agent_connected_count": sum(1 for row in rows if row["agent_connected"]),
        "agent_route_blocked_count": sum(1 for row in rows if row.get("agent_route_blocked")),
        "proxy_or_fallback_detected_count": sum(1 for row in rows if row["proxy_or_fallback_detected"]),
        "metric_evidence_count": sum(1 for row in rows if row["metric_evidence_available"]),
        "needs_agent_route_count": sum(
            1 for row in rows if row["status"] in {"standalone_metric_needs_agent_route", "environment_ready_needs_agent_route"}
        ),
        "blocked_or_environment_only_count": sum(
            1
            for row in rows
            if row["status"] in {"blocked_or_environment_only", "agent_route_blocked_by_runtime_requirements"}
        ),
    }


def _summarize_functions(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output = []
    for function in FUNCTION_ORDER:
        subset = [row for row in rows if row["function"] == function]
        output.append(
            {
                "function": function,
                "tool_count": len(subset),
                "agent_connected_count": sum(1 for row in subset if row["agent_connected"]),
                "agent_route_blocked_count": sum(1 for row in subset if row.get("agent_route_blocked")),
                "proxy_or_fallback_detected_count": sum(1 for row in subset if row["proxy_or_fallback_detected"]),
                "metric_evidence_count": sum(1 for row in subset if row["metric_evidence_available"]),
                "needs_agent_route_count": sum(
                    1
                    for row in subset
                    if row["status"] in {"standalone_metric_needs_agent_route", "environment_ready_needs_agent_route"}
                ),
                "blocked_or_environment_only_count": sum(
                    1
                    for row in subset
                    if row["status"] in {"blocked_or_environment_only", "agent_route_blocked_by_runtime_requirements"}
                ),
            }
        )
    return output


def _canonical_tool(name: str) -> str:
    stripped = name.strip()
    if not stripped:
        return ""
    return TOOL_ALIASES.get(stripped, stripped.lower().replace("-", "").replace(" ", "_"))


def _canonical_tool_for_function(function: str, name: str) -> str:
    stripped = name.strip()
    canonical = _canonical_tool(stripped)
    return FUNCTION_TOOL_ALIASES.get((function, stripped), FUNCTION_TOOL_ALIASES.get((function, canonical), canonical))


def _collect_sdd_actual_tools_from_accuracy(payload: dict[str, Any]) -> set[str]:
    tools: set[str] = set()
    accuracy = payload.get("accuracy")
    if not isinstance(accuracy, dict):
        return tools
    for result in accuracy.get("results") or []:
        if not isinstance(result, dict):
            continue
        column = str(result.get("column") or "")
        if not column.endswith("_domains"):
            continue
        tool = _canonical_tool(column.removesuffix("_domains"))
        if tool:
            tools.add(tool)
    return tools


def _normalize_agent_tool(name: str) -> str:
    return AGENT_TOOL_NORMALIZATION.get(name, _canonical_tool(name))


def _agent_function_contract_uses_tool_fallback(
    contract_path: Path,
    payload: dict[str, Any],
    function: str,
    tool: str,
) -> bool:
    if function != "spatial_domain_detection" or not tool:
        return False
    result_json = payload.get("result_json")
    if not isinstance(result_json, str) or not result_json.strip():
        return False
    result_path = Path(result_json)
    if not result_path.is_absolute():
        result_path = contract_path.parent / result_path
    result_payload = _read_json_or_none(result_path)
    if not isinstance(result_payload, dict):
        return False
    method = str(result_payload.get("method") or "")
    compact_method = method.lower().replace("_", "-").replace(" ", "")
    compact_tool = tool.lower().replace("_", "-").replace(" ", "")
    return f"{compact_tool}-fallback" in compact_method or f"{compact_tool}fallback" in compact_method


def _is_proxy(tool: str) -> bool:
    return any(marker in tool for marker in PROXY_MARKERS)


def _read_json_or_none(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def write_csv_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "function",
        "tool",
        "environment_ready_or_catalogued",
        "agent_connected",
        "proxy_or_fallback_detected",
        "metric_evidence_available",
        "status",
        "reason",
        "catalog_note",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out-json", type=Path, default=Path("docs/agent_tool_gap_matrix_20260606.v1.json"))
    parser.add_argument("--out-md", type=Path, default=Path("docs/AGENT_TOOL_GAP_MATRIX_20260606.md"))
    parser.add_argument("--out-csv", type=Path, default=Path("docs/agent_tool_gap_matrix_20260606.csv"))
    args = parser.parse_args()

    matrix = write_agent_tool_gap_matrix(args.root, out_json=args.out_json, out_md=args.out_md)
    write_csv_rows(args.out_csv, matrix["rows"])
    print(args.out_json)
    print(args.out_md)
    print(args.out_csv)
    print(
        "tools={tools} agent_connected={agent} needs_route={needs}".format(
            tools=matrix["summary"]["tool_row_count"],
            agent=matrix["summary"]["agent_connected_count"],
            needs=matrix["summary"]["needs_agent_route_count"],
        )
    )


if __name__ == "__main__":
    main()
