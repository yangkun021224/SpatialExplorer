#!/usr/bin/env python3
"""Build the Core5 per-function trial manifest from curated local resources."""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "derived" / "_audits" / "core5_trials"
JSON_OUT = OUT_DIR / "core5_trial_manifest.json"
CSV_OUT = OUT_DIR / "core5_trial_manifest.csv"
MD_OUT = ROOT / "docs" / "CORE5_TRIAL_MANIFEST.md"


@dataclass(frozen=True)
class TrialSpec:
    trial_id: str
    function: str
    status: str
    priority: str
    dataset_id: str
    dataset_paths: list[str]
    benchmark_source: str
    benchmark_paths: list[str]
    candidate_tools: list[str]
    available_now_tools: list[str]
    pending_tools: list[str]
    primary_metric: str
    metric_direction: str
    paper_baseline: dict[str, Any]
    output_contract: str
    execution_route: str
    notes: str


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _p(path: str) -> str:
    # Paths under data/derived/unpacked_benchmarks moved when the benchmarks were
    # re-unpacked (2026-09-22); resolve them the way the registries do.
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from spatial_explorer.unpacked_paths import resolve_unpacked_rel

    return resolve_unpacked_rel(path)


TRIAL_SPECS: list[TrialSpec] = [
    TrialSpec(
        trial_id="qc_dlpfc_spotsweeper_stability",
        function="quality_control",
        status="ready_for_basic_qc_adapter",
        priority="P0",
        dataset_id="DLPFC_151673",
        dataset_paths=[
            _p("data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad")
        ],
        benchmark_source="SpotSweeper Nature Methods 2025 plus local QC stability validation",
        benchmark_paths=[_p("data/functions/qc/paper/QC_FINAL_CLEAN.md")],
        candidate_tools=["scanpy", "scrublet", "spotsweeper", "spatialqc", "giotto"],
        available_now_tools=["scanpy", "scrublet", "giotto"],
        pending_tools=["spotsweeper", "spatialqc"],
        primary_metric="downstream_ari_shift",
        metric_direction="higher_or_stable",
        paper_baseline={
            "strategy": "compare basic QC vs spatial-aware QC before SDD",
            "acceptable_result": "ARI_with_spatial_qc >= ARI_basic_qc or lower spatial filtering bias",
        },
        output_contract="qc_result.v1",
        execution_route="docker:spatialexplorer/core5-python:latest plus optional R/Giotto image",
        notes="QC has no single multi-tool leaderboard; evaluate before/after audit, spatial bias, and downstream SDD stability.",
    ),
    TrialSpec(
        trial_id="svg_simulation_aupr_kendall",
        function="svg_detection",
        status="ready_for_unpack_and_multi_env_adapter",
        priority="P0",
        dataset_id="SVG_Benchmarking_simulation_data",
        dataset_paths=[
            _p("data/functions/svg/raw/archives/simulation_data.zip"),
            _p("data/functions/svg/raw/archives/02_snakemake_simulate_data.tar.gz"),
        ],
        benchmark_source="Genome Biology 2025 SVG Benchmarking",
        benchmark_paths=[
            _p("data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx"),
            _p("data/functions/svg/tools/SVG_Benchmarking-main/SVG_Benchmarking-main/README.md"),
        ],
        candidate_tools=[
            "nnsvg",
            "spanve",
            "sparkx",
            "spark",
            "spatialde",
            "somde",
            "moran_i",
            "scgco",
            "spagcn",
            "spagft",
            "gpcounts",
            "sepal",
            "boost_gp",
        ],
        available_now_tools=["moran_i", "squidpy", "spanve", "spatialde", "somde", "scgco", "nnsvg"],
        pending_tools=["sparkx", "spark", "spagcn", "spagft", "gpcounts", "sepal", "boost_gp"],
        primary_metric="AUPRC",
        metric_direction="higher",
        paper_baseline={
            "tables": ["Table S1 Kendall correlation", "Table S2 auPRC"],
            "secondary_metrics": ["Kendall correlation", "runtime", "memory"],
        },
        output_contract="svg_result.v1",
        execution_route="docker:spatialexplorer/core5-python:latest, core5-python-legacy-svg, core5-r-apt",
        notes="Use simulated datasets first because they carry SVG ground truth labels for AUROC/AUPRC.",
    ),
    TrialSpec(
        trial_id="deconv_seqfish_merfish_simulated",
        function="deconvolution",
        status="ready_for_unpack_and_multi_env_adapter",
        priority="P0",
        dataset_id="STdeconv_seqFISH_MERFISH_simulated",
        dataset_paths=[
            _p("data/functions/deconv/raw/archives/seqFISH+.zip"),
            _p("data/functions/deconv/raw/archives/MERFISH.zip"),
            _p("data/functions/deconv/raw/archives/methods.zip"),
            _p("data/functions/deconv/raw/archives/evaluation & visualization.zip"),
        ],
        benchmark_source="Li et al. Nature Communications 2023 ST deconvolution benchmark",
        benchmark_paths=[
            _p("data/functions/deconv/paper/DECONV_CLEAN_FINAL.md"),
            _p("data/functions/deconv/baseline/41467_2023_37168_MOESM6_ESM.xlsx"),
        ],
        candidate_tools=[
            "card",
            "spatialdwls",
            "stereoscope",
            "spotlight",
            "tangram",
            "rctd",
            "cell2location",
            "destvi",
            "stdeconvolve",
            "stride",
        ],
        available_now_tools=["tangram", "card", "spatialdwls"],
        pending_tools=["stereoscope", "spotlight", "rctd", "cell2location", "destvi", "stdeconvolve", "stride"],
        primary_metric="JSD",
        metric_direction="lower",
        paper_baseline={
            "seqfish_figure_3a_best": {"RCTD": {"JSD": 0.01, "RMSE": 0.21}},
            "merfish_figure_3b_best": {"STdeconvolve": {"JSD": 0.06, "RMSE": 0.12}},
            "visium_supp_fig_19_best": {"CARD": {"Pearson": 0.7595}},
        },
        output_contract="deconvolution_result.v1",
        execution_route="docker:spatialexplorer/core5-python:latest, core5-r-apt, core5-r-giotto",
        notes="Start with seqFISH+/MERFISH simulated data because JSD/RMSE ground truth is available.",
    ),
    TrialSpec(
        trial_id="cci_ipmn_pathway_f1",
        function="cell_communication",
        status="ready_for_available_tool_adapter",
        priority="P0",
        dataset_id="CCI_IPMN_LG_HG_PDAC",
        dataset_paths=[
            _p("data/functions/cci/raw/IPMN_LG1_exprsn_df.csv"),
            _p("data/functions/cci/raw/IPMN_HG1_exprsn_df.csv"),
            _p("data/functions/cci/raw/IPMN_PDAC3_exprsn_df.csv"),
        ],
        benchmark_source="Ku et al. Genome Biology 2026 Benchmarking-CCI",
        benchmark_paths=[
            _p("data/functions/cci/baseline/CCI_Benchmark_Metrics_图表提取.xlsx"),
            _p("data/functions/cci/README.md"),
            _p("data/functions/cci/paper/13059_2026_4063_MOESM2_ESM.xlsx"),
        ],
        candidate_tools=["spacci", "cellnest", "commot", "cellphonedb", "cellchat", "spatalk", "scotia", "spatialdm"],
        available_now_tools=["commot", "cellnest", "cellphonedb", "cellchat", "spatialdm"],
        pending_tools=["spacci", "spatalk", "scotia", "nichede"],
        primary_metric="Pathway_F1",
        metric_direction="higher",
        paper_baseline={
            "ipmn_avg_f1_top": {"SpaCCI": 0.757, "CellNEST": 0.757, "COMMOT": 0.720},
            "available_current_smoke": "COMMOT import plus LR coexpression smoke on IPMN_LG1",
        },
        output_contract="cell_communication_result.v1",
        execution_route="docker:spatialexplorer/core5-python:latest plus optional R images for CellChat/SpaCCI/SpaTalk",
        notes="IPMN is a good first CCI trial because files are smaller than DLPFC/MOSTA/Xenium and paper F1 targets are clear.",
    ),
    TrialSpec(
        trial_id="pathway_svg_to_hallmark_dlpfc",
        function="pathway_enrichment",
        status="ready_for_available_tool_adapter",
        priority="P0",
        dataset_id="DLPFC_151673_SVG_ranked_genes",
        dataset_paths=[
            _p("outputs/core5_smoke_20260603_docker_representative/svg/svg_result.v1.csv"),
            _p("data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad"),
        ],
        benchmark_source="Pathway enrichment local validation from SVG/SDD outputs plus PaaSc/SPathDB references",
        benchmark_paths=[_p("data/functions/pathway/paper/PATHWAY_FINAL_CLEAN.md")],
        candidate_tools=["gseapy", "fgsea", "gsva", "clusterprofiler", "decoupler", "paasc", "aucell"],
        available_now_tools=["gseapy", "fgsea", "gsva", "clusterprofiler", "decoupler"],
        pending_tools=["paasc", "aucell"],
        primary_metric="known_pathway_recovery",
        metric_direction="higher",
        paper_baseline={
            "expected_recovery": ["myelination", "synaptic signaling", "oxidative phosphorylation"],
            "paasc_reference_auc": {"PaaSc": 0.99, "GSEA": 0.92, "GSVA": 0.91},
        },
        output_contract="pathway_result.v1",
        execution_route="docker:spatialexplorer/core5-python:latest plus core5-r-apt for R enrichment tools",
        notes="Pathway depends on upstream SVG/domain markers; first trial reuses retained SVG ranked genes.",
    ),
]


def validate_trial_paths(trial: TrialSpec) -> dict[str, Any]:
    dataset_existing = [path for path in trial.dataset_paths if (ROOT / path).exists()]
    benchmark_existing = [path for path in trial.benchmark_paths if (ROOT / path).exists()]
    missing = [
        path
        for path in [*trial.dataset_paths, *trial.benchmark_paths]
        if not (ROOT / path).exists()
    ]
    return {
        "dataset_paths_found": len(dataset_existing),
        "benchmark_paths_found": len(benchmark_existing),
        "missing_paths": missing,
        "paths_ok": not missing,
    }


def build_manifest() -> dict[str, Any]:
    trials = []
    for spec in TRIAL_SPECS:
        row = asdict(spec)
        row["validation"] = validate_trial_paths(spec)
        trials.append(row)
    return {
        "schema_version": "core5_trial_manifest.v1",
        "trial_count": len(trials),
        "trials": trials,
    }


def write_json(manifest: dict[str, Any]) -> None:
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def write_csv(manifest: dict[str, Any]) -> None:
    rows = []
    for trial in manifest["trials"]:
        validation = trial["validation"]
        rows.append(
            {
                "trial_id": trial["trial_id"],
                "function": trial["function"],
                "status": trial["status"],
                "priority": trial["priority"],
                "dataset_id": trial["dataset_id"],
                "candidate_tools": ";".join(trial["candidate_tools"]),
                "available_now_tools": ";".join(trial["available_now_tools"]),
                "pending_tools": ";".join(trial["pending_tools"]),
                "primary_metric": trial["primary_metric"],
                "metric_direction": trial["metric_direction"],
                "output_contract": trial["output_contract"],
                "execution_route": trial["execution_route"],
                "paths_ok": validation["paths_ok"],
                "missing_paths": ";".join(validation["missing_paths"]),
            }
        )
    with CSV_OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(manifest: dict[str, Any]) -> None:
    lines = [
        "# Core5 Trial Manifest",
        "",
        "Generated by `scripts/build_core5_trial_manifest.py` from curated local Core5 resources.",
        "",
        "This manifest defines the first executable trial candidates for the five non-SDD core functions.",
        "It records datasets, benchmark evidence, target metrics, paper baselines, output contracts, and execution routes.",
        "",
        "## Summary",
        "",
        "| function | trial | status | primary metric | direction | paths ok |",
        "|---|---|---|---|---|---|",
    ]
    for trial in manifest["trials"]:
        lines.append(
            "| `{function}` | `{trial_id}` | {status} | {metric} | {direction} | {paths_ok} |".format(
                function=trial["function"],
                trial_id=trial["trial_id"],
                status=trial["status"],
                metric=trial["primary_metric"],
                direction=trial["metric_direction"],
                paths_ok=str(trial["validation"]["paths_ok"]).lower(),
            )
        )

    lines.extend(["", "## Trial Details", ""])
    for trial in manifest["trials"]:
        baseline = json.dumps(trial["paper_baseline"], ensure_ascii=False, sort_keys=True)
        lines.extend(
            [
                f"### {trial['trial_id']}",
                "",
                f"- Function: `{trial['function']}`",
                f"- Dataset: `{trial['dataset_id']}`",
                f"- Candidate tools: `{', '.join(trial['candidate_tools'])}`",
                f"- Available now tools: `{', '.join(trial['available_now_tools'])}`",
                f"- Pending tools: `{', '.join(trial['pending_tools'])}`",
                f"- Primary metric: `{trial['primary_metric']}` ({trial['metric_direction']})",
                f"- Output contract: `{trial['output_contract']}`",
                f"- Execution route: `{trial['execution_route']}`",
                f"- Paper baseline: `{baseline}`",
                f"- Notes: {trial['notes']}",
                "",
                "Dataset paths:",
            ]
        )
        for path in trial["dataset_paths"]:
            lines.append(f"- `{path}`")
        lines.append("")
        lines.append("Benchmark paths:")
        for path in trial["benchmark_paths"]:
            lines.append(f"- `{path}`")
        if trial["validation"]["missing_paths"]:
            lines.append("")
            lines.append("Missing paths:")
            for path in trial["validation"]["missing_paths"]:
                lines.append(f"- `{path}`")
        lines.append("")

    MD_OUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    manifest = build_manifest()
    write_json(manifest)
    write_csv(manifest)
    write_markdown(manifest)
    missing = sum(len(trial["validation"]["missing_paths"]) for trial in manifest["trials"])
    print(f"Wrote {rel(JSON_OUT)}")
    print(f"Wrote {rel(CSV_OUT)}")
    print(f"Wrote {rel(MD_OUT)}")
    print(f"trials={manifest['trial_count']} missing_paths={missing}")


if __name__ == "__main__":
    main()
