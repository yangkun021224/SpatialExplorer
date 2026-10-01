#!/usr/bin/env python3
"""
run_agent.py -- Orchestrator-based spatial transcriptomics agent.

Runs the full multi-agent pipeline: Planner-Analyst debate, LLM code
generation, Jupyter kernel execution, interpretation, and validation.

Usage:
    cd <project_root>
    PYTHONUTF8=1 PYTHONPATH="src;vendored" python -u run_agent.py \
        --dataset mouse_brain \
        --user-goal "Analyze spatial domain structure and cell type composition" \
        --output-dir outputs/mouse_brain_test
"""
import argparse
import datetime
import io
import json
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

# Child Jupyter kernels inherit these defaults. Set them before importing any
# plotting-heavy project modules to avoid Qt xcb aborts under WSL/headless runs.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")


class _Tee:
    """Mirror writes to the original stream and a log file.

    Never-raise contract: any file-handle failure silently degrades to
    original-stream-only, so the pipeline is not blocked by logging.
    """

    def __init__(self, original, log_fh):
        self._orig = original
        self._log = log_fh

    def write(self, s):
        try:
            self._orig.write(s)
        except Exception:
            pass
        try:
            if self._log is not None and not self._log.closed:
                self._log.write(s)
        except Exception:
            pass
        return len(s) if isinstance(s, str) else 0

    def flush(self):
        for h in (self._orig, self._log):
            try:
                if h is not None and not getattr(h, "closed", False):
                    h.flush()
            except Exception:
                pass

    def isatty(self):
        try:
            return self._orig.isatty()
        except Exception:
            return False

    def __getattr__(self, name):
        return getattr(self._orig, name)


def _install_run_log(output_dir: str):
    """Redirect stdout/stderr to `{output_dir}/run_log.txt` (plus console).

    Returns a restore callback; caller must invoke it in a finally block.
    Fails open: on any IO error, returns a no-op restore and leaves streams
    untouched.
    """
    log_path = os.path.join(output_dir, "run_log.txt")
    try:
        log_fh = open(log_path, "w", encoding="utf-8", buffering=1)
    except Exception as e:
        print(f"[run-log] disabled — could not open {log_path}: {e}")
        return lambda: None, None

    header = (
        f"# SpatialExplorer run log\n"
        f"# started: {datetime.datetime.now().isoformat(timespec='seconds')}\n"
        f"# argv:    {' '.join(sys.argv)}\n"
        f"# cwd:     {os.getcwd()}\n"
        f"{'=' * 70}\n"
    )
    try:
        log_fh.write(header)
        log_fh.flush()
    except Exception:
        pass

    orig_stdout, orig_stderr = sys.stdout, sys.stderr
    sys.stdout = _Tee(orig_stdout, log_fh)
    sys.stderr = _Tee(orig_stderr, log_fh)

    def _restore():
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        sys.stdout = orig_stdout
        sys.stderr = orig_stderr
        try:
            log_fh.write(
                f"\n{'=' * 70}\n"
                f"# ended: {datetime.datetime.now().isoformat(timespec='seconds')}\n"
            )
            log_fh.flush()
            log_fh.close()
        except Exception:
            pass

    return _restore, log_path

# ── Path setup ──────────────────────────────────────────────────
for p in [str(PROJECT_ROOT / "src"), str(PROJECT_ROOT / "vendored")]:
    if p not in sys.path:
        sys.path.insert(0, p)

# ── Load secrets ────────────────────────────────────────────────
from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env.local", override=True)
# Before any kernel or tool subprocess starts: the tools' environments must not load packages from ~/.local.
from spatial_explorer.env_paths import isolate_user_site

isolate_user_site()
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]
os.environ.setdefault("ANTHROPIC_MODEL", "gpt-5.6-sol")


# ── API config (OpenAI-compatible GPT provider) ─────────────────
# The current adapter still consumes ANTHROPIC_* names internally, but the
# configured upstream is the OpenAI-compatible ccgoai GPT endpoint.
_FLASHAPI_DEFAULT_BASE = "https://www.ccgoai.com/v1"
_FLASHAPI_DEFAULT_MODEL = "gpt-5.6-sol"


def _apply_api_config() -> None:
    """Materialize the configured GPT endpoint for legacy adapter callers."""
    anth_key = (
        os.environ.get("FLASHAPI_ANTHROPIC_AUTH_TOKEN")
        or os.environ.get("FLASHAPI_ANTHROPIC_API_KEY")
    )
    if anth_key:
        os.environ["ANTHROPIC_AUTH_TOKEN"] = anth_key
        os.environ["ANTHROPIC_API_KEY"] = anth_key
    os.environ["ANTHROPIC_BASE_URL"] = os.environ.get(
        "FLASHAPI_ANTHROPIC_BASE_URL",
        os.environ.get("ANTHROPIC_BASE_URL", _FLASHAPI_DEFAULT_BASE),
    )
    os.environ["ANTHROPIC_MODEL"] = os.environ.get(
        "FLASHAPI_ANTHROPIC_MODEL",
        os.environ.get("ANTHROPIC_MODEL", _FLASHAPI_DEFAULT_MODEL),
    )

    state = "set" if anth_key else "(using existing .env.local value)"
    print(
        f"[api-config] openai_compatible_base={os.environ['ANTHROPIC_BASE_URL']} "
        f"model={os.environ['ANTHROPIC_MODEL']} key={state}"
    )

# ── R_HOME auto-detect for rpy2 (mclust path) ────────────────────
# Conda's r-base does not register R in the Windows registry, so rpy2
# can't find R on its own. Detect the conda-side R install and export
# R_HOME before any Jupyter kernel spawns (the kernel inherits env).
# Without this, GraphST/STAGATE's mclust calls fall back to leiden and
# ARI collapses on DLPFC (observed: 0.35 → 0.22).
if not os.environ.get("R_HOME"):
    _conda_prefix = Path(sys.executable).parent
    for _rh in [_conda_prefix / "Lib" / "R", _conda_prefix / "Library" / "R"]:
        if (_rh / "bin" / "R.exe").exists() or (_rh / "bin" / "R").exists():
            os.environ["R_HOME"] = str(_rh)
            print(f"[R_HOME] auto-detected: {_rh}")
            break

AVAILABLE_PACKAGES = "scanpy, anndata, matplotlib, numpy, seaborn, pandas, scipy, squidpy, gseapy"

# ── DataScout import (Phase 3 Task 3.5-a) ───────────────────────
from spatial_explorer.agents.column_naming import AGENT_COLUMN_TOKENS
from spatial_explorer.data_scout import DataScoutAgent
from spatial_explorer.ground_truth import compute_ari_nmi, compute_pas
from spatial_explorer.core8_evidence_summary import discover_core8_evidence_summary
from spatial_explorer.result_arbitration import arbitrate_sdd_results
from spatial_explorer.tissue_aware import get_morphology_summary
from spatial_explorer.tool_registry import ToolSelectionContract

# ── Dataset definitions ─────────────────────────────────────────
_BASE_QC_COLS = [
    "in_tissue", "array_row", "array_col",
    "n_counts", "n_genes", "total_counts", "log1p_total_counts",
    "n_genes_by_counts", "log1p_n_genes_by_counts",
    "pct_counts_mt", "pct_counts_in_tissue",
    "sample", "batch", "condition", "barcode",
]

DATASETS = {
    # Zebrafish embryo (Stereo-seq) + paired scRNA reference — registered for
    # Phase 3.2b to validate the full 8-function core8 pipeline including
    # cell_type_annotation + deconvolution (which need a reference scRNA).
    # Prepared h5ad already has obsm['spatial'] (built from spatial_x/y) and a
    # 3000-spot subsample; GT = bin_annotation (8 tissue regions). Reference:
    # data/functions/deconv/raw/supplementary/斑马鱼胚胎/zf10_scRNA.h5ad (celltype_new).
    "zf10_embryo": {
        "h5ad_path": "data/derived/zf10_embryo_prepared.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "stereo_seq",
        "tissue_context": "Zebrafish embryo 10 hpf (Stereo-seq), 3000-spot subsample",
        "tissue_type": "embryo",
        "paper_summary": (
            "Stereo-seq zebrafish embryo (10 hpf). Spatial domains annotated as "
            "bin_annotation (8 tissue regions). Paired scRNA reference enables "
            "cell-type annotation and deconvolution."
        ),
        "ground_truth_col": "bin_annotation",
        "native_obs_cols": _BASE_QC_COLS + [
            "bin_annotation", "layer_annotation", "seurat_clusters",
            "spatial_x", "spatial_y", "time_point",
        ],
    },
    # DLPFC 151673 single Visium slice (Maynard 2021) — registered for Phase
    # 8.2 to validate the core8 pipeline on the MOST COMMON platform (Visium),
    # complementing the imaging-based STARmap/Stereo-seq datasets. The iSTBench
    # h5ad already has obsm['spatial'] and raw counts; GT = original_domain
    # (7 cortical layers L1-L6 + WM). No matched scRNA reference -> cell_type/
    # deconvolution gate as blocked (correct); validates gating+exec+report on
    # Visium.
    "dlpfc151673_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151673.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151673",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151673. 7 manually "
            "annotated regions: cortical layers L1-L6 + white matter (WM)."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col",
            "imagerow", "imagecol", "slices",
        ],
    },
    # iSTBench MERFISH mouse brain, single coronal slice (mouse1_slice153) —
    # registered to validate the core8 pipeline on a NOT-YET-RUN iSTBench
    # leaderboard dataset (the "Mouse" entry) and to confirm the report's
    # tool_used / CCI groupby render the method that ACTUALLY ran on fresh data.
    # 7626 cells x 254-gene imaging panel; GT = original_domain (7 spatial
    # regions). Single slice extracted from the 33-slice combined h5ad so the
    # spatial graph is within one section (cross-slice would be meaningless).
    # No matched scRNA reference -> cell_type/deconvolution gate as blocked.
    "istbench_mouse_slice153": {
        "h5ad_path": "data/derived/istbench_mouse_slice153.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "merfish",
        "tissue_context": "Adult mouse brain coronal section (MERFISH, iSTBench Mouse slice mouse1_slice153), 254-gene panel",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench MERFISH mouse brain (slice mouse1_slice153). 254-gene "
            "imaging-based panel, volume-normalised expression. Spatial domains "
            "annotated as original_domain (7 regions). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "slices", "sample", "X", "Y",
        ],
    },
    # iSTBench MERFISH brain S7, single slice (largest, slices==2) — a NOT-YET-RUN
    # leaderboard dataset distinct from istbench_mouse: 374-gene panel, 8 spatial
    # domains. Used for the orchestrator (M6) module review. No scRNA reference.
    "istbench_merfish_s7": {
        "h5ad_path": "data/derived/istbench_merfish_brain_s7_slice0.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "merfish",
        "tissue_context": "Mouse brain coronal section (MERFISH, iSTBench Brain S7 single slice), 374-gene panel",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench MERFISH mouse brain (Brain S7, single slice). 374-gene "
            "imaging panel. Spatial domains annotated as original_domain (8 "
            "regions). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + ["original_domain", "barcode", "slices", "X", "Y"],
    },
    # iSTBench MERFISH brain S8 single slice — NOT-YET-RUN dataset for the
    # literature_agent (M7) review; also re-verifies the rank_genes_groups
    # normalisation fix live (the DE marker step runs in every pipeline).
    "istbench_merfish_s8": {
        "h5ad_path": "data/derived/istbench_merfish_brain_s8_slice.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "merfish",
        "tissue_context": "Mouse brain coronal section (MERFISH, iSTBench Brain S8 single slice), 374-gene panel",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench MERFISH mouse brain (Brain S8, single slice). 374-gene "
            "imaging panel. Spatial domains annotated as original_domain (8 "
            "regions). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + ["original_domain", "barcode", "slices", "X", "Y"],
    },
    # iSTBench 10x Visium DLPFC sample2 single slice (151671, Br5595) — a Visium
    # dataset for the data_scout/dataset_intake (M8) review: 33538-gene whole-
    # transcriptome (vs ~hundreds for imaging panels) exercises platform
    # detection + profiling differently. GT original_domain = 5 cortical layers.
    "istbench_dlpfc_s2_151671": {
        "h5ad_path": "data/derived/istbench_dlpfc_sample2_slice.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151671 (Br5595)",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench 10x Visium DLPFC slice 151671 (Maynard 2021 cohort, Br5595). "
            "Whole-transcriptome (33538 genes). Spatial domains annotated as "
            "original_domain (5 cortical layers; L1/L2 sparse in this donor). No "
            "matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + ["original_domain", "barcode", "slices", "X", "Y"],
    },
    # iSTBench MERFISH brain S9 single slice — NOT-YET-RUN dataset for the
    # core8_pipeline_runner (M9) review. 374-gene panel, 8 spatial domains.
    "istbench_merfish_s9": {
        "h5ad_path": "data/derived/istbench_merfish_brain_s9_slice.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "merfish",
        "tissue_context": "Mouse brain coronal section (MERFISH, iSTBench Brain S9 single slice), 374-gene panel",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench MERFISH mouse brain (Brain S9, single slice). 374-gene "
            "imaging panel. Spatial domains annotated as original_domain (8 "
            "regions). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + ["original_domain", "barcode", "slices", "X", "Y"],
    },
    # iSTBench MERFISH brain S10 single slice — NOT-YET-RUN dataset for the
    # selection_policy (M11) review. 374-gene panel, 8 spatial domains.
    "istbench_merfish_s10": {
        "h5ad_path": "data/derived/istbench_merfish_brain_s10_slice.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "merfish",
        "tissue_context": "Mouse brain coronal section (MERFISH, iSTBench Brain S10 single slice), 374-gene panel",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench MERFISH mouse brain (Brain S10, single slice). 374-gene "
            "imaging panel. Spatial domains annotated as original_domain (8 "
            "regions). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + ["original_domain", "barcode", "slices", "X", "Y"],
    },
    # iSTBench 10x Visium DLPFC sample3 slice 151674 (Br8100) — FINAL overall
    # acceptance dataset: full 7 cortical layers, paper-target, distinct from the
    # M8 sample2/151671 (5-layer) slice. 33538-gene whole-transcriptome.
    "istbench_dlpfc_s3_151674": {
        "h5ad_path": "data/derived/istbench_dlpfc_sample3_slice.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151674 (Br8100)",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench 10x Visium DLPFC slice 151674 (Maynard 2021 cohort, Br8100). "
            "Whole-transcriptome (33538 genes). Spatial domains annotated as "
            "original_domain (7 regions: cortical layers L1-L6 + white matter). "
            "No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + ["original_domain", "barcode", "slices", "X", "Y"],
    },
    # iSTBench 10x Visium DLPFC sample1 slice 151508 (Br5292) — FRESH, NOT-YET-RUN
    # dataset for the end-to-end OVERALL acceptance re-verification (zero-intervention
    # discipline). Distinct donor from the s2 (Br5595) / s3 (Br8100) slices already
    # run. Full 7 cortical layers (L1-L6 + WM), 33538-gene whole-transcriptome, raw
    # counts -> exercises QC normalisation + the full-capability Visium tool path.
    # No matched scRNA reference -> cell_type/deconvolution gate as blocked.
    "dlpfc151508_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample1/original_data/151508.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151508 (Br5292)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151508 (Br5292 cohort). "
            "Whole-transcriptome (33538 genes). 7 manually annotated regions: "
            "cortical layers L1-L6 + white matter (WM). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col",
            "imagerow", "imagecol", "slices",
        ],
    },
    # iSTBench 10x Visium DLPFC sample3 slice 151676 (Br8100) — FRESH, NOT-YET-RUN
    # parallel overall-acceptance dataset (Run C). Second Visium donor's sibling
    # slice for a cross-slice consistency check vs the s3 151674 already run and
    # vs Run A (151508, Br5292). Full 7 cortical layers, 33538-gene whole-
    # transcriptome, raw counts. No matched scRNA reference -> cell_type/deconv blocked.
    "dlpfc151676_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151676.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151676 (Br8100)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151676 (Br8100 cohort). "
            "Whole-transcriptome (33538 genes). 7 manually annotated regions: "
            "cortical layers L1-L6 + white matter (WM). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col",
            "imagerow", "imagecol", "slices",
        ],
    },
    # iSTBench MERFISH brain S11, largest single slice (slices==1, 14195 cells) —
    # FRESH, NOT-YET-RUN parallel overall-acceptance dataset (Run B). 374-gene
    # imaging panel, 8 anatomical domains (striatum / cortical layers II-VI /
    # corpus callosum / olfactory / pia mater / ventricle). celltype dropped to
    # avoid GT leakage. No matched scRNA reference -> cell_type/deconvolution blocked.
    "istbench_merfish_s11": {
        "h5ad_path": "data/derived/istbench_merfish_brain_s11_slice.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "merfish",
        "tissue_context": "Mouse brain coronal section (MERFISH, iSTBench Brain S11 single slice), 374-gene panel",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench MERFISH mouse brain (Brain S11, largest single slice). "
            "374-gene imaging panel. Spatial domains annotated as original_domain "
            "(8 anatomical regions). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + ["original_domain", "barcode", "slices", "X", "Y"],
    },
    # ── Tier-2 gate CONTRAST: STARmap (BenchmarkST), imaging platform, mouse brain ──
    # Different platform + tissue from DLPFC-Visium; real data = BenchmarkST's exact
    # dataset; leaderboard target STAGATE ~0.31-0.51. GT=label (7 regions: CC/HPC/L1-L6).
    "starmap_benchmarkst": {
        "h5ad_path": "data/benchmarks/benchmarkst/code/BenchmarkST/BenchmarkST-main/ADEPT/dataset/STARmap/STARmap_20180505_BY3_1k.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "starmap",
        "tissue_context": "Mouse brain visual cortex (STARmap, BenchmarkST STARmap_20180505_BY3_1k), 1020-gene imaging panel",
        "tissue_type": "brain",
        "paper_summary": (
            "STARmap mouse visual cortex (BenchmarkST STARmap_20180505_BY3_1k). "
            "1020-gene imaging panel, 1207 cells. 7 annotated regions "
            "(CC/HPC/L1-L6). No matched scRNA reference."
        ),
        "ground_truth_col": "label",
        "native_obs_cols": _BASE_QC_COLS + ["label", "Total_counts", "X", "Y"],
    },
    # ── SVG benchmark #4: her2st HER2+ breast tumor (real-data downstream ARI) ──
    # Built by scripts/build_her2st_h5ad.py from the SVG_Benchmarking her2st zip.
    # The SVG benchmark's real-data track clusters on top SVG genes -> ARI vs the
    # pathologist regions (compute_svg_downstream_metric). Sample F1 = 691 spots.
    "her2st_f1": {
        "h5ad_path": "data/functions/svg/raw/prepared/her2st_F1.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human HER2+ breast tumor (her2st, Andersson 2021), sample F1, array-based ST",
        "tissue_type": "breast cancer",
        "paper_summary": (
            "her2st HER2-positive breast tumor (Andersson et al. 2021). Sample F1, 691 "
            "spots, 14861 genes, pathologist-annotated regions (4 classes: invasive "
            "cancer, connective tissue, immune infiltrate, undetermined). SVG benchmark "
            "real-data downstream-clustering dataset (#4). No matched scRNA reference."
        ),
        "ground_truth_col": "label",
        "native_obs_cols": ["label"],
    },
    # ── ORA-fix confirmation (pathway-enrichment deep fix) — FRESH ──
    "dlpfc151507_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample1/original_data/151507.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151507 (Br5292)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151507 (Br5292 cohort). "
            "Whole-transcriptome (33538 genes). 7 annotated regions: cortical "
            "layers L1-L6 + white matter (WM). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col",
            "imagerow", "imagecol", "slices",
        ],
    },
    # ── 2026-06-21 DLPFC-12 completion: the 6 remaining slices (full 12-slice benchmark mean) ──
    "dlpfc151509_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample1/original_data/151509.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151509 (Br5292)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151509 (Br5292 cohort). "
            "7 annotated regions: cortical layers L1-L6 + white matter (WM)."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col", "imagerow", "imagecol", "slices",
        ],
    },
    "dlpfc151670_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample2/original_data/151670.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151670 (Br5595)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151670 (Br5595 cohort). "
            "7 annotated regions: cortical layers L1-L6 + white matter (WM)."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col", "imagerow", "imagecol", "slices",
        ],
    },
    "dlpfc151671_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample2/original_data/151671.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151671 (Br5595)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151671 (Br5595 cohort). "
            "7 annotated regions: cortical layers L1-L6 + white matter (WM)."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col", "imagerow", "imagecol", "slices",
        ],
    },
    "dlpfc151672_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample2/original_data/151672.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151672 (Br5595)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151672 (Br5595 cohort). "
            "7 annotated regions: cortical layers L1-L6 + white matter (WM)."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col", "imagerow", "imagecol", "slices",
        ],
    },
    "dlpfc151674_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151674.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151674 (Br8100)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151674 (Br8100 cohort). "
            "7 annotated regions: cortical layers L1-L6 + white matter (WM)."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col", "imagerow", "imagecol", "slices",
        ],
    },
    "dlpfc151675_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample3/original_data/151675.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151675 (Br8100)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151675 (Br8100 cohort). "
            "7 annotated regions: cortical layers L1-L6 + white matter (WM)."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col", "imagerow", "imagecol", "slices",
        ],
    },
    # ── 2026-06-18 verification batch (13 acceptance fixes) — 3 FRESH, never-run ──
    "dlpfc151669_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample2/original_data/151669.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151669 (Br5595)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151669 (Br5595 cohort). "
            "Whole-transcriptome (33538 genes). 5 annotated regions (L3-L6 + WM; "
            "L1/L2 sparse in this donor). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col",
            "imagerow", "imagecol", "slices",
        ],
    },
    "dlpfc151510_visium": {
        "h5ad_path": "data/benchmarks/istbench/data/iSTBench_dataset/Data/DLPFC_sample1/original_data/151510.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human dorsolateral prefrontal cortex (DLPFC), 10x Visium, slice 151510 (Br5292)",
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021. 10x Visium DLPFC slice 151510 (Br5292 cohort). "
            "Whole-transcriptome (33538 genes). 7 annotated regions: cortical "
            "layers L1-L6 + white matter (WM). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + [
            "original_domain", "barcode", "row", "col",
            "imagerow", "imagecol", "slices",
        ],
    },
    "istbench_merfish_s12": {
        "h5ad_path": "data/derived/istbench_merfish_brain_s12_slice.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "merfish",
        "tissue_context": "Mouse brain coronal section (MERFISH, iSTBench Brain S12 single slice), 374-gene panel",
        "tissue_type": "brain",
        "paper_summary": (
            "iSTBench MERFISH mouse brain (Brain S12, largest single slice). "
            "374-gene imaging panel. Spatial domains annotated as original_domain "
            "(8 anatomical regions). No matched scRNA reference."
        ),
        "ground_truth_col": "original_domain",
        "native_obs_cols": _BASE_QC_COLS + ["original_domain", "barcode", "slices", "X", "Y"],
    },
    "mouse_brain": {
        "h5ad_path": None,  # uses squidpy.datasets.visium_hne_adata()
        "tissue_context": "Adult mouse brain sagittal section (Visium)",
        "tissue_type": "brain",
        "paper_summary": (
            "10x Visium spatial transcriptomics of adult mouse brain. "
            "Contains cortex, hippocampus, thalamus, hypothalamus, and fiber tracts. "
            "Paired H&E histology available. 15 manually annotated clusters."
        ),
        "ground_truth_col": "cluster",
        "native_obs_cols": [
            "cluster",
        ] + _BASE_QC_COLS,
    },
    "dlpfc": {
        "h5ad_path": "data/benchmarks/nar2025/code/NAR2025_Benchmark/Benchmark_ST_analysis-master/Dataset/DLPFC/151673/151673_filtered_feature_bc_matrix.h5",
        "tissue_context": (
            "Human dorsolateral prefrontal cortex (DLPFC), "
            "containing cortical layers 1-6 and white matter"
        ),
        "tissue_type": "brain",
        "paper_summary": (
            "Maynard et al. 2021 Nature Neuroscience. 10x Visium DLPFC. "
            "6 cortical layers + white matter. Known layer markers: "
            "MBP/PLP1 (WM), CUX2/LAMP5 (L2/3), RORB (L4), BCL11B (L5), TBR1 (L6)."
        ),
        "ground_truth_col": "ground_truth_layer",
        "native_obs_cols": _BASE_QC_COLS + ["ground_truth_layer"],
        "layer_map_tsv": "data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 1–12/HumanPilot-master/HumanPilot-master/10X/barcode_level_layer_map.tsv",
        "layer_map_sample_id": 151673,
    },
    # ── LIBD DLPFC HumanPilot 12-slice cohort (Maynard 2021) ──────
    # 3 individuals × 4 slices. GT col: layer_guess_reordered → injected
    # as ground_truth_layer from the shared cohort barcode→layer TSV.
    # Br5292 (151507-510) / Br5595 (151669-672) / Br8100 (151673-676).
    # n_clusters is NOT read here — scout derives it; literature: Br5595
    # slices show 5 layers (L1/L2 sparse), the rest show 7.
    **{
        f"dlpfc_{sid}": {
            "h5ad_path": (
                f"data/datasets/visium/dlpfc_cohort/{sid}/"
                f"{sid}_filtered_feature_bc_matrix.h5"
            ),
            "tissue_context": (
                "Human dorsolateral prefrontal cortex (DLPFC), "
                "containing cortical layers 1-6 and white matter"
            ),
            "tissue_type": "brain",
            "paper_summary": (
                "Maynard et al. 2021 Nature Neuroscience. 10x Visium DLPFC. "
                "6 cortical layers + white matter. Known layer markers: "
                "MBP/PLP1 (WM), CUX2/LAMP5 (L2/3), RORB (L4), BCL11B (L5), "
                "TBR1 (L6)."
            ),
            "ground_truth_col": "ground_truth_layer",
            "native_obs_cols": _BASE_QC_COLS + ["ground_truth_layer"],
            "layer_map_tsv": (
                "data/datasets/visium/dlpfc_cohort/"
                "barcode_level_layer_map.tsv"
            ),
            "layer_map_sample_id": int(sid),
        }
        for sid in (
            "151507", "151508", "151509", "151510",
            "151669", "151670", "151671", "151672",
            "151673", "151674", "151675", "151676",
        )
    },
    "breast_cancer": {
        "h5ad_path": "data/functions/sdd/raw/breast_cancer/V1_Breast_Cancer_Block_A_Section_1_filtered_feature_bc_matrix.h5",
        "tissue_context": "Human invasive ductal carcinoma (IDC), ER+/PR-/HER2 2+",
        "tissue_type": "breast",
        "paper_summary": (
            "10x Visium human breast cancer tissue (IDC). "
            "Contains tumor, stroma, immune infiltrate, and normal tissue regions."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS,
    },
    "mouse_brain_anterior": {
        "h5ad_path": "data/functions/sdd/raw/mouse_brain_anterior/V1_Mouse_Brain_Sagittal_Anterior_filtered_feature_bc_matrix.h5",
        "tissue_context": "Mouse brain sagittal section (anterior), including cortex, striatum, and olfactory bulb",
        "tissue_type": "brain",
        "paper_summary": (
            "10x Visium mouse brain sagittal anterior section. "
            "Contains cortex, striatum, olfactory bulb, and hippocampus. "
            "No cell-type ground truth annotations."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS,
    },
    "mouse_brain_posterior": {
        "h5ad_path": "data/functions/sdd/raw/mouse_brain_posterior/V1_Mouse_Brain_Sagittal_Posterior_filtered_feature_bc_matrix.h5",
        "tissue_context": "Mouse brain sagittal section (posterior), including cerebellum, midbrain, and hippocampus",
        "tissue_type": "brain",
        "paper_summary": (
            "10x Visium mouse brain sagittal posterior section. "
            "Contains cerebellum, midbrain, thalamus, and hippocampus. "
            "No cell-type ground truth annotations."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS,
    },
    "human_heart": {
        "h5ad_path": "data/functions/sdd/raw/human_heart/V1_Human_Heart_filtered_feature_bc_matrix.h5",
        "tissue_context": (
            "Human heart (Visium), cardiac muscle tissue with cardiomyocytes, "
            "vasculature, fibroblasts, and potential immune infiltrate"
        ),
        "tissue_type": "heart",
        "paper_summary": (
            "10x Visium human heart tissue demonstration dataset (Space Ranger 1.1.0). "
            "Adult cardiac tissue containing multiple compartments: "
            "cardiomyocytes (TNNT2, MYH7, ACTC1), vascular endothelium (PECAM1, VWF), "
            "smooth muscle (ACTA2, MYH11), cardiac fibroblasts (DCN, COL1A1), "
            "and resident macrophages (CD68, LYVE1). "
            "Expected spatial architecture: muscle bundles interwoven with "
            "vasculature and fibrotic regions. No ground truth labels."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS,
    },
    "human_lymph_node": {
        "h5ad_path": "data/functions/sdd/raw/human_lymph_node/V1_Human_Lymph_Node_filtered_feature_bc_matrix.h5",
        "tissue_context": (
            "Human lymph node (Visium), immune tissue with B-cell follicles, "
            "germinal centers, T-cell zones, and medullary sinuses"
        ),
        "tissue_type": "lymph_node",
        "paper_summary": (
            "10x Visium human lymph node tissue demonstration dataset (Space Ranger 1.1.0). "
            "Immune secondary lymphoid organ containing spatially organized compartments: "
            "B-cell follicles (MS4A1/CD20, CR2), germinal centers (BCL6, AICDA), "
            "T-cell paracortex (CD3D/E, CCR7), medullary sinuses (LYVE1), "
            "and subcapsular sinus macrophages (CD169/SIGLEC1). "
            "Expected spatial architecture: concentric follicle structures with "
            "germinal center at core surrounded by mantle zone, adjacent T-cell zones, "
            "and perivascular niches. No ground truth labels."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS,
    },
    # R4 deployment (real no-GT): adult mouse brain coronal (Visium). Textbook anatomy =
    # checkable biological plausibility for the no-GT validation. Run with --treat-unlabeled.
    "mouse_brain_coronal": {
        "h5ad_path": "data/functions/sdd/raw/mouse_brain_coronal/V1_Adult_Mouse_Brain_filtered_feature_bc_matrix.h5",
        "tissue_context": (
            "Adult mouse brain coronal section (10x Visium): neocortical layers, hippocampus "
            "(CA1/CA3/dentate gyrus), thalamic nuclei, and white-matter fiber tracts"
        ),
        "tissue_type": "brain",
        "paper_summary": (
            "10x Visium adult mouse brain coronal section (Space Ranger 1.1.0). Expected spatial "
            "architecture: laminar neocortex (upper layers Cux2/Satb2, deep layers Bcl11b/Fezf2), "
            "hippocampal formation (CA pyramidal Neurod6, dentate gyrus Prox1), thalamic nuclei, and "
            "white-matter fiber tracts (oligodendrocyte Mbp/Plp1). Excitatory neurons Slc17a7, "
            "inhibitory Gad1/Gad2, astrocytes Aqp4/Gfap, microglia Cx3cr1. No ground truth labels."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS,
    },
    # ── Phase 6 Q0-1: multi-platform datasets ────────────────────
    "visium_hd_mouse_brain_ff": {
        "h5ad_path": None,  # data_io loader reads from directory
        "data_path": "data/datasets/visium_hd/mouse_brain_ff",
        "platform": "visium_hd",
        "tissue_context": "Mouse brain fresh frozen (Visium HD, 16μm bins)",
        "tissue_type": "brain",
        "paper_summary": (
            "10x Visium HD mouse brain fresh-frozen demonstration dataset. "
            "Multi-resolution binned outputs (2/8/16μm). This entry uses the "
            "16μm bin by default for memory efficiency (~60k bins). "
            "Contains cortex, hippocampus, thalamus, and fiber tracts."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS + ["in_tissue"],
        "loader_kwargs": {"bin_size_um": 16},
    },
    "visium_hd_mouse_brain_ffpe": {
        "h5ad_path": None,
        "data_path": "data/datasets/visium_hd/mouse_brain_ffpe",
        "platform": "visium_hd",
        "tissue_context": "Mouse brain FFPE (Visium HD, 16μm bins)",
        "tissue_type": "brain",
        "paper_summary": (
            "10x Visium HD mouse brain FFPE demonstration dataset. "
            "Multi-resolution binned outputs (2/8/16μm) at 16μm default. "
            "FFPE preservation preserves tissue architecture for domain detection."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS + ["in_tissue"],
        "loader_kwargs": {"bin_size_um": 16},
    },
    "xenium_breast_idc": {
        "h5ad_path": None,
        "data_path": "data/datasets/xenium/breast_cancer_idc",
        "platform": "xenium",
        "tissue_context": "Human invasive ductal carcinoma (Xenium, single-cell, 300-gene panel)",
        "tissue_type": "breast",
        "paper_summary": (
            "10x Xenium human breast cancer (IDC) demonstration dataset. "
            "Single-cell resolution targeted 300-gene panel. Contains tumor, "
            "stroma, immune infiltrate, and normal ductal regions. "
            "Includes H&E image (OME-TIFF) and cell/nucleus boundaries."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS + [
            "x_centroid", "y_centroid", "transcript_counts",
            "control_probe_counts", "cell_area", "nucleus_area",
        ],
        "loader_kwargs": {"subsample_n": 200000},
    },
    "xenium_breast_ilc": {
        "h5ad_path": None,
        "data_path": "data/datasets/xenium/breast_cancer_ilc",
        "platform": "xenium",
        "tissue_context": "Human invasive lobular carcinoma (Xenium, single-cell)",
        "tissue_type": "breast",
        "paper_summary": (
            "10x Xenium human breast cancer (ILC) demonstration dataset. "
            "Single-cell resolution targeted 300-gene panel. ILC typically shows "
            "diffuse growth pattern distinct from IDC's mass-forming architecture."
        ),
        "ground_truth_col": None,
        "native_obs_cols": _BASE_QC_COLS + [
            "x_centroid", "y_centroid", "transcript_counts",
            "control_probe_counts", "cell_area", "nucleus_area",
        ],
        "loader_kwargs": {"subsample_n": 200000},
    },
    "merfish_hypothalamic": {
        "h5ad_path": None,
        "data_path": "data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 25–29/doi_10_5061_dryad_8t8s248__v20181103",
        "platform": "merfish",
        "tissue_context": "Mouse hypothalamic preoptic region (MERFISH, ~162 genes)",
        "tissue_type": "brain",
        "paper_summary": (
            "Moffitt et al. 2018 Science. MERFISH of mouse hypothalamic preoptic "
            "region across multiple animals/conditions. ~162 genes + 5 blank "
            "controls. Ground truth: Cell_class (Astrocyte/Inhibitory/Excitatory/"
            "etc.) and Neuron_cluster_ID (fine-grained neuronal subtypes)."
        ),
        "ground_truth_col": "Cell_class",
        "native_obs_cols": [
            "Cell_ID", "Animal_ID", "Animal_sex", "Behavior", "Bregma",
            "Centroid_X", "Centroid_Y", "Cell_class", "Neuron_cluster_ID",
        ],
        "loader_kwargs": {"subsample_n": 200000},
    },
    # ── Tier-2 BREADTH: cell-type annotation benchmark (STAMapper opponent) ──
    # Reference-based annotation: query = MERFISH spatial (GT celltype), reference
    # = matched scRNA (hypothalamic_sc.h5ad, celltype). Opponent STAMapper accuracy
    # 0.863 (docs/tier2 targets). Run with --reference-h5ad <scRNA> --reference-
    # label-column celltype. 153/160 query genes overlap the reference (96%).
    "celltype_merfish_hypothalamic": {
        # 20k random subsample of the 64k MERFISH hypothalamic query (built by the
        # autonomous run): the full 64k chokes the SDD/GraphST graph-construction step;
        # 20k keeps all 9 cell types and a valid cell-type Accuracy benchmark.
        "h5ad_path": "data/functions/celltype/raw/MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_1_20k.h5ad",
        "loader_kind": "h5ad_direct",
        # matched reference (same as celltype_merfish_hypothalamic_full); lets --core8-pipeline
        # wire it when --reference-h5ad is not given
        "reference_h5ad": "data/functions/celltype/raw/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad",
        "reference_label_column": "celltype",
        "platform": "merfish",
        "tissue_context": "Mouse hypothalamic preoptic (MERFISH, STAMapper cell-type benchmark, 160-gene panel)",
        "tissue_type": "brain",
        "paper_summary": (
            "STAMapper cell-type annotation benchmark. MERFISH mouse hypothalamic "
            "preoptic query (64k cells, 160-gene panel) annotated from a matched "
            "scRNA reference (hypothalamic_sc.h5ad, 30k cells, celltype). Ground "
            "truth: celltype (9 classes). Opponent STAMapper accuracy 0.863."
        ),
        "ground_truth_col": "celltype",
        "native_obs_cols": ["Animal_ID", "celltype"],
    },
    # Second cell-type tissue (robustness): MERFISH retina. Opponent STAMapper
    # median accuracy 0.90. Query DV1.h5ad (10.8k cells, 500-gene panel, GT
    # celltype 7 ontology classes), reference mouse_LD_P60.h5ad (celltype, 11).
    "celltype_merfish_retina": {
        "h5ad_path": "data/functions/celltype/raw/MERFISH_retina/spatial/DV1.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "merfish",
        "tissue_context": "Mouse retina (MERFISH, STAMapper cell-type benchmark, 500-gene panel)",
        "tissue_type": "retina",
        "paper_summary": (
            "STAMapper cell-type benchmark. MERFISH mouse retina query DV1 (10.8k "
            "cells, 500-gene panel) annotated from a matched scRNA reference "
            "(mouse_LD_P60.h5ad, celltype). Ground truth: celltype (7 ontology "
            "classes). Opponent STAMapper median accuracy 0.90."
        ),
        "ground_truth_col": "celltype",
        "native_obs_cols": ["region", "dataset", "sampleid", "batch", "majorclass", "celltype"],
    },
    "slide_seq_hippocampus": {
        "h5ad_path": None,
        "data_path": "data/datasets/slide_seq_v2/hippocampus_puck_200115_08",
        "platform": "slide_seq",
        "tissue_context": "Mouse hippocampus (Slide-seq v2, 10μm beads, subsampled to 30k)",
        "tissue_type": "brain",
        "paper_summary": (
            "Stickels et al. 2021 Nature Biotechnology. Slide-seq v2 mouse "
            "hippocampus puck with 53k beads at ~10μm resolution. Subsampled to "
            "30k beads for memory safety (Novae/BANKSY need ~4GB each). "
            "RCTD cell-type deconvolution available (celltype_1/celltype_2)."
        ),
        "ground_truth_col": "celltype_1",
        "native_obs_cols": ["spot_class", "celltype_1", "celltype_2"],
        "loader_kwargs": {"subsample_n": 30000},
    },
    "slide_seq_olfactory_bulb": {
        "h5ad_path": None,
        "data_path": "data/datasets/slide_seq_v2/olfactory_bulb_puck_200127_15",
        "platform": "slide_seq",
        "tissue_context": "Mouse olfactory bulb (Slide-seq v2, 10μm beads)",
        "tissue_type": "brain",
        "paper_summary": (
            "Slide-seq v2 mouse olfactory bulb puck. Layered laminar organization "
            "(glomerular, external plexiform, mitral, granule cell layers)."
        ),
        "ground_truth_col": None,
        "native_obs_cols": [],
    },
    "slide_seq_somatosensory": {
        "h5ad_path": None,
        "data_path": "data/datasets/slide_seq_v2/somatosensory_cortex_puck_200306_03",
        "platform": "slide_seq",
        "tissue_context": "Mouse somatosensory cortex (Slide-seq v2)",
        "tissue_type": "brain",
        "paper_summary": (
            "Slide-seq v2 mouse somatosensory cortex puck. Cortical laminar "
            "structure (L1-L6 + WM)."
        ),
        "ground_truth_col": None,
        "native_obs_cols": [],
    },
    "stereo_seq_mosta": {
        "h5ad_path": "data/datasets/stereo_seq/mosta_e16.5/E16.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "tissue_context": "Mouse embryo E16.5 sagittal section E1S1 (Stereo-seq, MOSTA)",
        "tissue_type": "embryo",
        "paper_summary": (
            "Chen et al. 2022 Cell. MOSTA E16.5 mouse embryo sagittal section E1S1 via "
            "Stereo-seq (bin50). Pre-processed h5ad with `annotation` column (23 organ/tissue "
            "categories). Used as the canonical late-embryo MOSTA reference by GraphST 2023 "
            "and Novae 2024."
        ),
        "ground_truth_col": "annotation",
        "native_obs_cols": ["annotation"],
    },
    "mosta_e9.5": {
        "h5ad_path": "data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 13–21/E9.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "tissue_context": "Mouse embryo E9.5 sagittal section E1S1 (Stereo-seq, MOSTA)",
        "tissue_type": "embryo",
        "paper_summary": (
            "Chen et al. 2022 Cell. MOSTA E9.5 mouse embryo sagittal section E1S1 via "
            "Stereo-seq (bin50). Early organogenesis stage; ~12 organ/tissue categories in "
            "`annotation`."
        ),
        "ground_truth_col": "annotation",
        "native_obs_cols": ["annotation"],
    },
    "mosta_e14.5": {
        "h5ad_path": "data/datasets/stereo_seq/mosta_e14.5/E14.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "tissue_context": "Mouse embryo E14.5 sagittal section E1S1 (Stereo-seq, MOSTA)",
        "tissue_type": "embryo",
        "paper_summary": (
            "Chen et al. 2022 Cell. MOSTA E14.5 mouse embryo sagittal section E1S1 via "
            "Stereo-seq (bin50). Mid-gestation stage; intermediate organ complexity."
        ),
        "ground_truth_col": "annotation",
        "native_obs_cols": ["annotation"],
    },
    "mosta_e16.5": {
        "h5ad_path": "data/datasets/stereo_seq/mosta_e16.5/E16.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "tissue_context": "Mouse embryo E16.5 sagittal section E1S1 (Stereo-seq, MOSTA)",
        "tissue_type": "embryo",
        "paper_summary": (
            "Alias of `stereo_seq_mosta` — late-gestation MOSTA reference, 23 organ "
            "categories in `annotation`."
        ),
        "ground_truth_col": "annotation",
        "native_obs_cols": ["annotation"],
    },
    # ── MOSTA Embryo E11.5 (Hu2024 GB Dataset 6, 100% same as Hu's MOSTA) ──
    # 30,124 bins × 26,854 genes, 19 organ annotations.
    # Paper pairing: Hu et al. 2024 Genome Biology Dataset 6 (E11.5+E12.5).
    "mosta_e11.5": {
        "h5ad_path": "data/datasets/stereo_seq/mosta_e11.5/E11.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "tissue_context": "Mouse embryo E11.5 sagittal section E1S1 (Stereo-seq, MOSTA)",
        "tissue_type": "embryo",
        "paper_summary": (
            "Chen et al. 2022 Cell. MOSTA E11.5 mouse embryo sagittal section E1S1 via "
            "Stereo-seq (bin50). Early organogenesis stage; 19 organ annotations in "
            "`adata.obs['annotation']`. Same dataset as Hu et al. 2024 GB Dataset 6 — "
            "STAGATE ranked #1 in Hu Fig 2k boxplot (ARI ~0.42)."
        ),
        "ground_truth_col": "annotation",
        "native_obs_cols": ["annotation"],
    },
    # ── MOSTA Embryo E12.5 (Hu2024 GB Dataset 6, 100% same as Hu's MOSTA) ──
    # 51,365 bins × 27,810 genes, 23 organ annotations.
    "mosta_e12.5": {
        "h5ad_path": "data/datasets/stereo_seq/mosta_e12.5/E12.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "tissue_context": "Mouse embryo E12.5 sagittal section E1S1 (Stereo-seq, MOSTA)",
        "tissue_type": "embryo",
        "paper_summary": (
            "Chen et al. 2022 Cell. MOSTA E12.5 mouse embryo sagittal section E1S1 via "
            "Stereo-seq (bin50). Mid-gestation; 23 organ annotations. Same dataset as "
            "Hu et al. 2024 GB Dataset 6 — STAGATE #1 in Fig S3 boxplot (ARI ~0.42); "
            "ADEPT/SpaGCN/SEDR/conST N/A on E12.5 due to memory (51k bins)."
        ),
        "ground_truth_col": "annotation",
        "native_obs_cols": ["annotation"],
    },
    # ══════════════════════════════════════════════════════════════════════
    # 9-BENCHMARK COMPLETION: deconvolution + CCI primary benchmarks (Run-1
    # added the SDD/SVG/cell_type 16; these 3 close the set). Registered so
    # they RUN through the normal core8 pipeline (`--core8-pipeline`); the
    # JSD / pathway-F1 metrics are scored OFFLINE (the deconv/CCI scorers live
    # on the leaderboard-runner path, not in run_agent — see scripts below).
    # ══════════════════════════════════════════════════════════════════════
    # ── DECONVOLUTION primary: seqFISH+ 10000 genes (STdeconv NatCommun 2023) ──
    # Spatial query = tangram st.h5ad (real mouse gene names; built with
    # obsm['spatial'] by scripts/build_seqfish_plus_deconv_h5ad.py). Reference scRNA
    # is passed at runtime: --reference-h5ad <…/data4tangram/sc.h5ad>
    # --reference-label-column celltype (obs['celltype'], 6 types). 9950 exact gene-
    # name overlap → the gene-name-based deconv adapter works. NOT the data4DestVI
    # ST_10000.h5ad (integer var_names '0'..'9999' → 0 name-overlap, DestVI-only).
    # Target to beat: SpatialDWLS JSD↓ 0.064 (RCTD 0.01 / DestVI 0.07). Mouse cortex.
    # Offline scoring (after the run produces a proportions CSV):
    #   spatial_explorer.core5.deconvolution_metrics.score_deconvolution_composition
    #   truth = data/derived/_audits/deconvolution_trials/
    #           seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv (71 spots × 6)
    "seqfish_plus_deconv": {
        "h5ad_path": "data/functions/deconv/raw/seqfish_prepared/seqfish_plus_spatial.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "seqfish",
        "tissue_context": "Mouse cortex (seqFISH+, STdeconv deconvolution benchmark, 10000-gene panel)",
        "tissue_type": "brain",
        "paper_summary": (
            "STdeconv deconvolution benchmark (Li et al. 2023 Nat Commun, "
            "41467_2023_37168). seqFISH+ mouse cortex spatial query (71 spots, 10000 "
            "genes) deconvolved from a matched scRNA reference (data4tangram/sc.h5ad, "
            "1691 cells, obs['celltype'], 6 types: iNeuron/eNeuron/Olig/astrocytes/"
            "endo_mural/microglia). Metric: spot-level JSD/RMSE vs known composition. "
            "Target to beat: SpatialDWLS JSD 0.064. Reference passed via --reference-h5ad."
        ),
        "ground_truth_col": None,
        "native_obs_cols": ["x", "y"],
    },
    # ── CCI primary #1: MOSTA E10.5_E2S1 mouse embryo (Benchmarking-CCI) ──
    # Prepared h5ad has an explicit obs['cell_type'] (18 organ classes) + obsm['spatial'].
    # MOUSE → CCI species auto-resolves from gene casing (Cr2/Cd34… lowercase-first =
    # mouse) AND the CCI adapter re-counts human/mouse LR-db candidates and picks mouse;
    # no --species flag exists or is needed. Target to beat: F1 0.52 (target row
    # MOSTA_Fig4C). Offline pathway-F1 scoring (after the run produces a pathway CSV):
    #   spatial_explorer.core5.cci_metrics.score_pathway_f1
    #   truth = data/derived/_audits/cell_communication_trials/table_s3_pathway_truth.v1.json (mmu, mouse)
    "mosta_e105_cci": {
        "h5ad_path": "data/derived/agent_runtime_prepared_inputs/cci/E10.5_E2S1.MOSTA_exprsn_df.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "stereo_seq",
        "tissue_context": "Mouse embryo E10.5 sagittal section E2S1 (Stereo-seq, MOSTA, Benchmarking-CCI)",
        "tissue_type": "embryo",
        "paper_summary": (
            "Benchmarking-CCI cell-cell-interaction benchmark (Genome Biology "
            "13059_2026_4063). MOSTA E10.5_E2S1 mouse embryo (Stereo-seq, 8494 cells × "
            "22385 genes) with explicit obs['cell_type'] (18 organ classes). Diverse "
            "tissue+platform vs the human DLPFC CCI set. Metric: pathway-level F1 vs the "
            "mouse (mmu) curated truth (Table S3). Target to beat: F1 0.52 (MOSTA_Fig4C)."
        ),
        "ground_truth_col": "cell_type",
        "native_obs_cols": ["x", "y", "cell", "cell_type"],
    },
    # ── CCI primary #2: IPMN HG1 human pancreas (Benchmarking-CCI) ──
    # Built from IPMN_HG1_exprsn_df.csv by scripts/build_ipmn_hg1_cci_h5ad.py (the
    # CSV's 10 RCTD '*.cell' FRACTION columns are excluded from X and kept in obs;
    # X = 19730 genes only, matching the MOSTA prepared layout). HUMAN → CCI species
    # auto-resolves human from gene casing (SAMD11/NOC2L… uppercase). Target to beat:
    # pathway-F1 0.82 (HG1; SpaCCI IPMN ~0.757). Offline pathway-F1 scoring:
    #   spatial_explorer.core5.cci_metrics.score_pathway_f1
    #   truth = data/derived/_audits/cell_communication_trials/table_s1_pathway_truth.v1.json
    #           (Table S1 "IPMN Associated Cancer", 18 curated human hsa pathways)
    "ipmn_hg1_cci": {
        "h5ad_path": "data/functions/cci/raw/prepared/IPMN_HG1.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "visium",
        "tissue_context": "Human pancreas IPMN high-grade (10x Visium, sample HG1, Benchmarking-CCI)",
        "tissue_type": "pancreas",
        "paper_summary": (
            "Benchmarking-CCI cell-cell-interaction benchmark (Genome Biology "
            "13059_2026_4063). IPMN (intraductal papillary mucinous neoplasm) human "
            "pancreas high-grade sample HG1 (10x Visium, 1002 spots × 19730 genes) with "
            "obs['cell_type'] (Epithelial/Fibroblast/plasma/Endothelial/Myeloid) + 10 "
            "RCTD cell-type fractions in obs. Metric: pathway-level F1 vs the IPMN-"
            "associated-cancer curated truth (Table S1, 18 human pathways). Target to "
            "beat: pathway-F1 0.82."
        ),
        "ground_truth_col": "cell_type",
        "native_obs_cols": ["x", "y", "cell", "cell_type"],
    },
    "xenium_janesick_breast_rep1": {
        "h5ad_path": None,
        "data_path": "data/datasets/xenium/janesick_breast_rep1/outs",
        "platform": "xenium",
        "tissue_context": "Human breast cancer FFPE (Xenium, Janesick et al. 2023 Rep1)",
        "tissue_type": "breast",
        "paper_summary": (
            "Janesick et al. 2023 (10x Genomics). Xenium FFPE Human Breast Cancer Rep1, "
            "313-gene panel, single-cell resolution. Bundle contains transcripts.parquet, "
            "cells.parquet, cell_feature_matrix.h5, segmentation masks, plus paired H&E "
            "(`he_image.ome.tif`). Used as benchmark by BANKSY 2024, Novae 2024, sopa 2024."
        ),
        "ground_truth_col": "ground_truth_cell_type",
        "cell_type_csv": "data/datasets/xenium/janesick_breast_rep1/cell_type_annotations_supervised.csv",
        "cell_type_csv_unsup": "data/datasets/xenium/janesick_breast_rep1/cell_type_annotations_unsupervised.csv",
        "native_obs_cols": _BASE_QC_COLS + [
            "cell_id", "x_centroid", "y_centroid",
            "transcript_counts", "control_probe_counts", "control_codeword_counts",
            "cell_area", "nucleus_area",
        ],
    },
    "xenium_janesick_breast_rep2": {
        "h5ad_path": None,
        "data_path": "data/datasets/xenium/janesick_breast_rep2/outs",
        "platform": "xenium",
        "tissue_context": "Human breast cancer FFPE (Xenium, Janesick et al. 2023 Rep2)",
        "tissue_type": "breast",
        "paper_summary": (
            "Janesick et al. 2023 (10x Genomics). Xenium FFPE Human Breast Cancer Rep2 — "
            "technical replicate of Rep1 for reproducibility analysis."
        ),
        "ground_truth_col": "ground_truth_cell_type",
        "cell_type_csv": "data/datasets/xenium/janesick_breast_rep2/cell_type_annotations_supervised.csv",
        "cell_type_csv_unsup": "data/datasets/xenium/janesick_breast_rep2/cell_type_annotations_unsupervised.csv",
        "native_obs_cols": _BASE_QC_COLS + [
            "cell_id", "x_centroid", "y_centroid",
            "transcript_counts", "control_probe_counts", "control_codeword_counts",
            "cell_area", "nucleus_area",
        ],
    },
    "xenium_janesick_visium_paired": {
        "h5ad_path": "data/datasets/xenium/janesick_visium_paired/filtered_feature_bc_matrix.h5",
        "data_path": "data/datasets/xenium/janesick_visium_paired",
        "platform": "visium",
        "tissue_context": "Human breast cancer FFPE (CytAssist Visium, paired with Xenium Janesick Rep1)",
        "tissue_type": "breast",
        "paper_summary": (
            "10x Genomics CytAssist FFPE Human Breast Cancer (Visium v2.0.0). Same donor / "
            "section as Janesick Xenium Rep1, enabling spot-vs-cell cross-platform comparison. "
            "Filtered feature-barcode h5 + spatial/ + tissue_image.tif."
        ),
        "ground_truth_col": "ground_truth_cell_type",
        "cell_type_csv": "data/datasets/xenium/janesick_visium_paired/spot_annotations.csv",
        "native_obs_cols": _BASE_QC_COLS,
    },
    "cosmx_lung5_rep1": {
        "h5ad_path": None,
        "data_path": "data/datasets/cosmx/nsclc_lung5_rep1",
        "platform": "cosmx",
        "tissue_context": "Human NSCLC (CosMx SMI, Lung5 replicate 1, 980 genes)",
        "tissue_type": "lung",
        "paper_summary": (
            "NanoString CosMx SMI NSCLC demonstration dataset (Lung5, replicate 1). "
            "Single-cell resolution with 980-gene panel. Includes DAPI + antibody "
            "composite images across 32 FOVs. Contains tumor, stroma, and "
            "immune infiltrate."
        ),
        "ground_truth_col": None,
        "native_obs_cols": [
            "fov", "cell_ID", "Area", "AspectRatio",
            "CenterX_global_px", "CenterY_global_px",
        ],
    },
    "cosmx_lung5_rep2": {
        "h5ad_path": None,
        "data_path": "data/datasets/cosmx/nsclc_lung5_rep2",
        "platform": "cosmx",
        "tissue_context": "Human NSCLC (CosMx SMI, Lung5 replicate 2)",
        "tissue_type": "lung",
        "paper_summary": (
            "NanoString CosMx SMI NSCLC demonstration dataset (Lung5, replicate 2). "
            "Technical replicate of Lung5 rep1 — useful for cohort / replicate "
            "reproducibility analysis."
        ),
        "ground_truth_col": None,
        "native_obs_cols": [
            "fov", "cell_ID", "Area", "AspectRatio",
            "CenterX_global_px", "CenterY_global_px",
        ],
    },
}

from spatial_explorer.benchmarkst_registry import build_benchmarkst_datasets
from spatial_explorer.istbench_registry import build_istbench_datasets
from spatial_explorer.mender_registry import build_mender_validation_datasets
from spatial_explorer.sdmbench_registry import build_sdmbench_datasets

DATASETS.update(build_benchmarkst_datasets())
DATASETS.update(build_istbench_datasets())
DATASETS.update(build_sdmbench_datasets())
DATASETS.update(build_mender_validation_datasets())

# 冻结基准：细胞通讯 / 反卷积 / SVG / 细胞类型注释（2026-09-23）。重名直接报错，不静默覆盖。
from spatial_explorer.function_benchmark_registry import build_function_benchmark_datasets

_FUNCTION_BENCHMARK_DATASETS = build_function_benchmark_datasets()
_clash = sorted(set(_FUNCTION_BENCHMARK_DATASETS) & set(DATASETS))
if _clash:
    raise RuntimeError(f"function benchmark dataset keys already registered: {_clash}")
DATASETS.update(_FUNCTION_BENCHMARK_DATASETS)


def _resolve_tissue_type(ds):
    """Return a stable tissue tag for planner/orchestrator prompts."""
    tissue_type = ds.get("tissue_type")
    if isinstance(tissue_type, str) and tissue_type.strip():
        return tissue_type.strip()
    tissue_context = ds.get("tissue_context")
    if isinstance(tissue_context, str) and tissue_context.strip():
        return tissue_context.strip()
    return "unknown"


def _sdd_targets_for_dataset(dataset_name: str | None):
    """Paper target-to-beat for spatial-domain-detection on a dataset family.

    Used post-hoc (scoring only, never tool selection) to annotate the SDD
    ARI/NMI figure + report with a "to beat" reference. Source:
    data/targets/sdd/sdd_target_to_beat.csv. Returns a dict
    ``{"ARI": (value, best_method), "NMI": (value, best_method)}`` or None.
    """
    name = (dataset_name or "").lower()
    if "istbench_dlpfc" in name:
        # CrossBenchmark block F — iSTBench multi-slice DLPFC.
        return {"ARI": (0.5184, "BANKSY"), "NMI": (0.6054, "STAligner")}
    if "dlpfc" in name:
        # BenchmarkST DLPFC-12: GraphST's mean ARI and BASS's mean NMI over the 12 slices, the
        # values the headline table compares against. The ARI was a rounded 0.55 until 2026-09-28.
        return {"ARI": (0.557217, "GraphST (BenchmarkST DLPFC)"),
                "NMI": (0.6425, "BASS (BenchmarkST DLPFC)")}
    if "starmap" in name:
        # BenchmarkST STARmap_20180505_BY3_1k (imaging, mouse brain).
        # tier2 target-to-beat: STAGATE ARI 0.307. Only a verified ARI target exists.
        return {"ARI": (0.307, "STAGATE (BenchmarkST STARmap)")}
    if name == "her2st_f1":
        # Hu2024 reproducibility table, Her2tumorF1 (row sdd_hu2024_her2tumorf1). Only an ARI target exists.
        return {"ARI": (0.153215, "ConGI (Hu2024 Her2tumorF1)")}
    return None


def _benchmark_targets_for_dataset(dataset_name: str | None):
    """Paper best-method values for the registered simulation benchmarks.

    Scoring only, never tool selection -- the counterpart of _sdd_targets_for_dataset
    for the SVG (Li & Pinello 2025) and SpatialBenchmarking (Li et al. 2022) datasets in
    function_benchmark_registry, and for the cell-type runs in _CELLTYPE_TARGET_IDS. Keys are
    the metric names those hooks emit, which do not collide with the SDD ones. Returns None
    when the dataset has no such baseline.
    """
    ds = DATASETS.get(dataset_name or "") or {}
    function, target_id = ds.get("function"), ds.get("target_dataset_id")
    try:
        import pandas as pd

        if function == "svg" and target_id:
            table = pd.read_csv(PROJECT_ROOT / "data/targets/svg/svg_target_to_beat.csv", low_memory=False)
            table = table[table["dataset_id"] == target_id]
            out = {}
            for metric in ("Kendall", "auPRC"):
                rows = table[table["metric"] == metric]
                if len(rows):
                    best = rows.sort_values("target_value", ascending=False).iloc[0]
                    out[metric] = (float(best["target_value"]), f"{best['best_method']} (Li & Pinello 2025)")
            return out or None
        if function == "deconvolution" and ds.get("benchmark") == "SpatialBenchmarking":
            official_id = str(dataset_name).removeprefix("deconv_sb_dataset")
            base = PROJECT_ROOT / "data/functions/deconv/baseline/SpatialBenchmarking_Figure4"
            out = {}
            for fname, metric, lower_is_better in (
                ("PCC", "PCC", False), ("SSIM", "SSIM", False), ("RMSE", "RMSE", True), ("JS", "JSD", True),
            ):
                table = pd.read_csv(base / f"{fname}.csv", index_col=0)
                table = table[table["dataset"].astype(str) == official_id].drop(columns="dataset")
                if table.empty:
                    continue
                means = table.mean()
                best = means.idxmin() if lower_is_better else means.idxmax()
                out[metric] = (float(means[best]), f"{best} (SpatialBenchmarking Fig. 4)")
            return out or None
        if dataset_name in _CELLTYPE_TARGET_IDS:
            # The headline's cell-type row; only targets the table marks ready (retina's is an estimate).
            table = pd.read_csv(PROJECT_ROOT / "data/targets/cell_type_annotation/cell_type_annotation_target_to_beat.csv")
            rows = table[(table["target_id"] == _CELLTYPE_TARGET_IDS[dataset_name])
                         & (table["comparison_status"] == "ready")]
            if len(rows):
                row = rows.iloc[0]
                return {row["metric"]: (float(row["target_value"]), f"{row['best_method']} (paper, full 64k query)")}
            return None
    except Exception:
        return None
    return None


# Cell-type runs whose paper target lives in data/targets/cell_type_annotation. The paper, and the headline's
# celltype_merfish_hypothalamic_full, score the full 64k query; celltype_merfish_hypothalamic is a random 20k
# subsample of it, so its comparison is with the same target on a sample of the same cells.
_CELLTYPE_TARGET_IDS = {
    "celltype_merfish_hypothalamic_full": "celltype_merfish_hypothalamic_stamapper_accuracy",
    "celltype_merfish_hypothalamic": "celltype_merfish_hypothalamic_stamapper_accuracy",
}


_DATASET_PLATFORM = {
    "mouse_brain":           "visium",
    "dlpfc":                 "visium",
    **{
        f"dlpfc_{sid}": "visium"
        for sid in (
            "151507", "151508", "151509", "151510",
            "151669", "151670", "151671", "151672",
            "151673", "151674", "151675", "151676",
        )
    },
    "breast_cancer":         "visium",
    "mouse_brain_anterior":  "visium",
    "mouse_brain_posterior": "visium",
    "human_heart":           "visium",
    "human_lymph_node":      "visium",
    # Phase 6 Q0-1 multi-platform datasets
    "visium_hd_mouse_brain_ff":   "visium_hd",
    "visium_hd_mouse_brain_ffpe": "visium_hd",
    "xenium_breast_idc":          "xenium",
    "xenium_breast_ilc":          "xenium",
    "merfish_hypothalamic":       "merfish",
    "slide_seq_hippocampus":      "slide_seq",
    "slide_seq_olfactory_bulb":   "slide_seq",
    "slide_seq_somatosensory":    "slide_seq",
    "stereo_seq_mosta":           "stereo_seq",
    "mosta_e9.5":                 "stereo_seq",
    "mosta_e14.5":                "stereo_seq",
    "mosta_e16.5":                "stereo_seq",
    "mosta_e11.5":                "stereo_seq",
    "mosta_e12.5":                "stereo_seq",
    "xenium_janesick_breast_rep1":   "xenium",
    "xenium_janesick_breast_rep2":   "xenium",
    "xenium_janesick_visium_paired": "visium",
    "cosmx_lung5_rep1":           "cosmx",
    "cosmx_lung5_rep2":           "cosmx",
    "mender_merfish_frontal_cortex_31": "merfish",
    **{
        key: str(spec.get("platform", "visium"))
        for key, spec in DATASETS.items()
        if spec.get("benchmark") == "BenchmarkST"
    },
}


def _resolve_data_path(dataset_name: str, relpath: str) -> Path:
    """Resolve a DATASETS relative path against the current on-disk layout.

    Tries new layout (data/datasets/<platform>/<rest>) first, then falls back
    to legacy flat layout (data/datasets/<rest>). Returns the first existing
    path; if neither exists, returns the new-layout path so downstream error
    messages point to the canonical expected location.

    WSL2 migration note (2026-04-22): dataset directory was reorganized from
    flat data/datasets/<name>/ into platform-grouped data/datasets/<platform>/<name>/.
    This helper provides transparent compatibility with both layouts.
    """
    rel = Path(relpath)
    if rel.is_absolute():
        return rel
    direct_path = PROJECT_ROOT / rel
    if direct_path.exists():
        return direct_path
    parts = rel.parts
    if len(parts) >= 2 and parts[0] == "data" and parts[1] != "datasets":
        return direct_path
    if len(parts) >= 2 and parts[0] == "data" and parts[1] == "datasets":
        tail = Path(*parts[2:])
    else:
        tail = rel

    platform = _DATASET_PLATFORM.get(dataset_name, "visium")
    new_path = PROJECT_ROOT / "data" / "datasets" / platform / tail
    old_path = PROJECT_ROOT / "data" / "datasets" / tail

    if new_path.exists():
        return new_path
    if old_path.exists():
        return old_path
    return new_path


def _sanitize_obs_for_h5ad(adata) -> None:
    """Convert non-serializable obs columns to h5ad-safe dtypes in place.

    anndata.write_h5ad fails on obs columns with mixed-type object dtypes
    (from Xenium/MERFISH metadata that may contain NaN alongside numbers).
    This helper:
    - Converts object-dtype columns to string (categorical if low-cardinality).
    - Leaves numeric/bool/categorical columns untouched.
    - Never-raises: on any failure, drops the offending column with a warning.
    """
    import pandas as pd

    for col in list(adata.obs.columns):
        try:
            s = adata.obs[col]
            if s.dtype == object:
                # Try numeric coercion first
                coerced = pd.to_numeric(s, errors="coerce")
                if coerced.notna().sum() >= 0.5 * len(coerced):
                    adata.obs[col] = coerced
                    continue
                # Otherwise stringify + categorical if low cardinality
                str_vals = s.astype(str)
                n_unique = str_vals.nunique(dropna=False)
                if n_unique <= max(128, int(0.1 * len(str_vals))):
                    adata.obs[col] = pd.Categorical(str_vals)
                else:
                    adata.obs[col] = str_vals
        except Exception as e:
            print(f"  [sanitize_obs] dropped obs['{col}'] ({type(e).__name__}: {e})")
            try:
                del adata.obs[col]
            except Exception:
                pass


def _prefer_physical_spatial(adata) -> None:
    """Ensure obsm['spatial'] holds PHYSICAL coordinates, not array/grid indices.

    Standard spatial-domain methods (GraphST, STAGATE, BANKSY ...) build their
    neighbour graph from physical positions — this is exactly what `sc.read_visium`
    stores (pixel coords) and what every published leaderboard (e.g. BenchmarkST)
    used. Some prepared h5ads (notably the iSTBench DLPFC export) instead stored
    array/grid indices (row,col ∈ 0..~150) in obsm['spatial'] while keeping the true
    pixel coords in obs. Feeding array indices to the graph distorts neighbourhoods
    and silently handicaps every spatial function.

    This normalisation is BLIND and GENERAL: it is applied uniformly to all data,
    uses no labels/leaderboard info, and only fires when obsm['spatial'] is clearly
    an integer grid *and* genuine physical coords are available in obs. For data
    that already carries physical coords (float, large range) it is a no-op.
    """
    import numpy as _np

    if "spatial" not in adata.obsm:
        return
    sp = _np.asarray(adata.obsm["spatial"], dtype=float)
    finite = sp[_np.isfinite(sp)]
    if finite.size == 0:
        return
    looks_like_grid = bool(_np.allclose(finite, _np.round(finite))) and float(_np.max(_np.abs(finite))) < 1000.0
    if not looks_like_grid:
        return
    # Standard physical-coordinate column names, in priority order.
    for r_col, c_col in (
        ("imagerow", "imagecol"),
        ("pxl_row_in_fullres", "pxl_col_in_fullres"),
        ("pixel_x", "pixel_y"),
        ("x_pixel", "y_pixel"),
    ):
        if r_col in adata.obs and c_col in adata.obs:
            pix = adata.obs[[r_col, c_col]].to_numpy(dtype=float)
            if not _np.all(_np.isfinite(pix)):
                continue
            pix_max = float(_np.max(_np.abs(pix[_np.isfinite(pix)])))
            # Only swap if the candidate is genuinely a finer/physical scale.
            if pix_max <= float(_np.max(_np.abs(finite))):
                continue
            adata.obsm["spatial_array"] = sp  # keep original for provenance
            adata.obsm["spatial"] = pix
            print(
                f"  [_load_data] obsm['spatial'] looked like array indices "
                f"(max={float(_np.max(_np.abs(finite))):.0f}); swapped to physical "
                f"coords ('{r_col}','{c_col}', max={pix_max:.0f}) for the spatial graph"
            )
            return


def _apply_deployment_mode(ds: dict) -> dict:
    """Strip every channel that carries the annotation, not just the scoring hook.

    Nulling `ground_truth_col` alone did NOT make a run blind. Two channels
    survived it, both plain text in every LLM prompt:

      1. `native_obs_cols` whitelists the annotation, so clean_obs kept the
         column and _load_data's summary printed
         "original_domain: 7 categories -- ['Layer1', ...]".
      2. `paper_summary` says, in English, "7 manually annotated regions:
         cortical layers L1-L6 + white matter (WM)."

    A blind-condition measurement taken through either of those is not a
    measurement of the blind condition. Drop the column from obs -- truth then
    lives only in the source file, which nothing in the run opens -- and fall
    back to `tissue_context`, which is input metadata a real deployment has too.
    """
    gt = ds.get("ground_truth_col")
    return {
        **ds,
        "ground_truth_col": None,
        "native_obs_cols": [c for c in (ds.get("native_obs_cols") or []) if c != gt],
        "paper_summary": ds.get("tissue_context") or "",
        "_withheld_ground_truth_col": gt,
    }


def _load_data(dataset_name: str, clean_obs: bool = True, platform: str | None = None):
    """Load dataset and return (h5ad_path, adata_summary, ground_truth_col).

    For mouse_brain, downloads via squidpy, saves as .h5ad, and returns
    the path. For others, returns the configured h5ad_path.

    Phase 6 Q0-1: non-Visium platforms (``ds["platform"] != "visium"``) are
    dispatched to ``spatial_explorer.data_io.load_dataset`` which returns a
    normalized AnnData with ``adata.uns["spatial_metadata"]`` populated.
    Visium baselines continue to use the original sc.read_h5ad / read_visium
    path to preserve byte-identical behavior.

    If *clean_obs* is True (default), drops obs columns that are not in the
    dataset's ``native_obs_cols`` whitelist — this prevents residual columns
    from previous runs (e.g. ``leiden``, ``stagate_domains``) from leaking
    into the LLM's adata summary and influencing downstream steps.
    """
    import scanpy as sc

    ds = DATASETS[dataset_name]
    ds_platform = platform or ds.get("platform", _DATASET_PLATFORM.get(dataset_name, "visium"))

    # ── Validation-specific loaders ─────────────────────────────────
    if ds.get("loader_kind") == "mender_sodb_merfish_31":
        from spatial_explorer.mender_loader import load_mender_sodb_merfish_31

        data_path = _resolve_data_path(dataset_name, ds["data_path"])
        cache_h5ad = _resolve_data_path(dataset_name, ds["cache_h5ad_path"])
        print(
            "  [_load_data] loading MENDER SODB MERFISH 31-slice validation "
            f"set from {data_path}"
        )
        adata = load_mender_sodb_merfish_31(data_path, cache_h5ad)
        h5ad_path = str(cache_h5ad)
        adata.var_names_make_unique()

    elif ds.get("loader_kind") in {
        "istbench_combined_h5ad_multislice",
        "istbench_tnbc_slice_representation_h5ad",
    }:
        from spatial_explorer.istbench_registry import load_istbench_dataset

        data_path = _resolve_data_path(
            dataset_name,
            str(ds.get("combined_h5ad_path") or ds.get("data_path")),
        )
        print(f"  [_load_data] loading iSTBench combined h5ad: {data_path}")
        adata = load_istbench_dataset(dataset_name)
        adata.var_names_make_unique()
        h5ad_path = str(data_path)

    elif ds.get("loader_kind") == "h5ad_direct":
        source_key = "data_path" if ds.get("data_path") else "h5ad_path"
        data_path = _resolve_data_path(dataset_name, ds[source_key])
        if not data_path.exists():
            raise FileNotFoundError(f"{source_key} not found: {data_path}")
        print(f"  [_load_data] loading direct h5ad: {data_path}")
        adata = sc.read_h5ad(str(data_path))
        adata.var_names_make_unique()
        _prefer_physical_spatial(adata)
        h5ad_path = str(data_path)

    # ── Phase 6 Q0-1: non-Visium dispatch ───────────────────────────
    elif ds_platform and ds_platform != "visium" and (ds.get("data_path") or ds.get("h5ad_path")):
        source_key = "data_path" if ds.get("data_path") else "h5ad_path"
        data_path = _resolve_data_path(dataset_name, ds[source_key])
        from spatial_explorer.data_io import load_dataset
        from spatial_explorer.data_io.hardware_budget import HardwareBudget

        loader_kwargs = dict(ds.get("loader_kwargs", {}) or {})

        # Hardware-aware subsample: override static subsample_n if hardware allows more
        try:
            budget = HardwareBudget.detect()
            print(f"  {budget.summary()}")
            _ = budget.safe_subsample_n(
                n_obs=loader_kwargs.get("_hint_n_obs", 500000),
                n_vars=loader_kwargs.get("_hint_n_vars", 20000),
                platform=ds_platform,
            )
            hw_recommended = budget.get_subsample_n(ds_platform)
            # Use the more permissive of: hardware recommendation vs static config
            static_n = loader_kwargs.get("subsample_n")
            if hw_recommended is None and static_n is not None:
                # Hardware says no limit needed — remove static subsample
                print(f"  [HardwareBudget] Hardware sufficient — removing subsample_n={static_n}")
                loader_kwargs.pop("subsample_n", None)
            elif hw_recommended is not None and (static_n is None or hw_recommended < static_n):
                # Hardware says limit needed — apply hardware recommendation
                loader_kwargs["subsample_n"] = hw_recommended
                print(f"  [HardwareBudget] Limiting subsample_n={hw_recommended} (RAM constraint)")
        except Exception as _hw_err:
            print(f"  [HardwareBudget] detection failed ({_hw_err}), using static config")

        print(
            f"  [_load_data] dispatching {source_key} to "
            f"data_io.load_dataset(platform={ds_platform})"
        )
        adata = load_dataset(data_path, platform=ds_platform, **loader_kwargs)
        h5ad_path = str(data_path)

    elif dataset_name == "mouse_brain":
        import squidpy as sq

        cache_path = _resolve_data_path("mouse_brain", "data/datasets/mouse_brain_squidpy.h5ad")
        if cache_path.exists():
            print(f"  Loading cached: {cache_path}")
            adata = sc.read_h5ad(str(cache_path))
        else:
            print("  Downloading squidpy.datasets.visium_hne_adata()...")
            adata = sq.datasets.visium_hne_adata()
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            adata.write_h5ad(str(cache_path))
            print(f"  Cached to: {cache_path}")
        h5ad_path = str(cache_path)
    else:
        h5ad_path = str(_resolve_data_path(dataset_name, ds["h5ad_path"]))
        # Try h5ad first (some datasets use .h5 extension for h5ad files),
        # fall back to 10x Visium format
        try:
            adata = sc.read_h5ad(h5ad_path)
        except (OSError, ValueError, KeyError, TypeError):
            adata = sc.read_visium(
                str(Path(h5ad_path).parent),
                count_file=Path(h5ad_path).name,
            )
        adata.var_names_make_unique()

    # ── Inject layer ground truth if layer_map_tsv configured ──
    layer_map_path = ds.get("layer_map_tsv")
    if layer_map_path:
        import pandas as pd

        layer_map_full = _resolve_data_path(dataset_name, layer_map_path)
        if layer_map_full.exists():
            df_layer = pd.read_csv(
                str(layer_map_full), sep="\t", header=None,
                names=["barcode", "sample_id", "layer"],
            )
            sample_id = ds.get("layer_map_sample_id")
            if sample_id is not None:
                df_layer = df_layer[df_layer["sample_id"] == sample_id]
            mapping = dict(zip(df_layer["barcode"].astype(str),
                               df_layer["layer"].astype(str)))
            mapped = adata.obs_names.to_series().map(mapping)
            n_mapped = mapped.notna().sum()
            n_total = len(adata)
            adata.obs["ground_truth_layer"] = pd.Categorical(mapped)
            print(f"  [_load_data] Injected ground_truth_layer: "
                  f"{n_mapped}/{n_total} spots mapped "
                  f"({100*n_mapped/n_total:.1f}%)")
        else:
            print(f"  [_load_data] WARNING: layer_map_tsv path does not exist: "
                  f"{layer_map_full}")

    # ── Inject cell-type ground truth if cell_type_csv configured ──
    # Used by Xenium Janesick Rep1/Rep2 (single-cell) and the paired Visium
    # CytAssist slide. CSV must contain a `Barcode` column (matches
    # adata.obs_names) and a label column — prefer `Annotation` (human-readable)
    # over `Cluster` (numeric ID). Both are present in the Visium paired CSV;
    # Xenium supervised CSVs ship with only `Cluster` (already human-readable
    # cell-type names from Janesick 2023 Cell_Barcode_Type_Matrices.xlsx).
    cell_type_csv_path = ds.get("cell_type_csv")
    if cell_type_csv_path:
        import pandas as pd

        csv_full = _resolve_data_path(dataset_name, cell_type_csv_path)
        if csv_full.exists():
            df_ct = pd.read_csv(str(csv_full))
            bc_col = "Barcode" if "Barcode" in df_ct.columns else df_ct.columns[0]
            if "Annotation" in df_ct.columns:
                label_col = "Annotation"
            elif "Cluster" in df_ct.columns:
                label_col = "Cluster"
            else:
                label_col = df_ct.columns[-1]
            mapping = dict(zip(df_ct[bc_col].astype(str),
                               df_ct[label_col].astype(str)))
            mapped = adata.obs_names.astype(str).to_series().map(mapping)
            n_mapped = int(mapped.notna().sum())
            n_total = len(adata)
            target_col = ds.get("ground_truth_col", "ground_truth_cell_type")
            adata.obs[target_col] = pd.Categorical(mapped.values)
            print(
                f"  [_load_data] Injected {target_col} from {csv_full.name} "
                f"(label_col={label_col!r}): "
                f"{n_mapped}/{n_total} cells mapped "
                f"({100*n_mapped/max(n_total,1):.1f}%)"
            )
        else:
            print(f"  [_load_data] WARNING: cell_type_csv path does not exist: "
                  f"{csv_full}")

    # ── Phase 8.4: record the KNOWN platform so DataScout reports it ──
    # The profiler prefers adata.uns['spatial_metadata']['platform'] (definitive)
    # and otherwise falls back to a bbox/spot-count heuristic that mislabels
    # Visium/Stereo-seq as 'unknown' (coords can be in pixels or microns). The
    # h5ad_direct loader leaves spatial_metadata unset. Seed it from the
    # registered platform here — platform is legitimate INPUT metadata, NOT
    # leakage (the no-leakage boundary is tool identity / ground-truth labels).
    # Only set a platform we actually know (registry entry or platform map),
    # never a blind default, and never override a loader-provided value.
    _known_platform = ds.get("platform") or _DATASET_PLATFORM.get(dataset_name)
    if _known_platform:
        _sm = adata.uns.setdefault("spatial_metadata", {})
        if isinstance(_sm, dict) and not _sm.get("platform"):
            _sm["platform"] = _known_platform

    # ── Obs column cleaning (prevent residual pollution) ───────
    if clean_obs:
        whitelist = set(ds.get("native_obs_cols", _BASE_QC_COLS))
        gt_col = ds.get("ground_truth_col")
        if gt_col:
            whitelist.add(gt_col)
        to_drop = [c for c in adata.obs.columns if c not in whitelist]
        if to_drop:
            print(f"  [_load_data] Dropped {len(to_drop)} obs columns: {to_drop}")
            adata.obs = adata.obs.drop(columns=to_drop)
        else:
            print(f"  [_load_data] No extra obs columns to drop (clean)")

    # Build text summary for LLM
    obs_cols = list(adata.obs.columns)
    cat_cols = [c for c in obs_cols if hasattr(adata.obs[c], "cat")]
    count_noun = {
        "visium": "spots",
        "stereo_seq": "bins",
        "slide_seq": "beads",
        "xenium": "cells",
        "cosmx": "cells",
        "merfish": "cells",
        "starmap": "cells",
    }.get(ds_platform, "items")
    summary_parts = [
        f"Dataset: {dataset_name} ({ds['tissue_context']})",
        f"Shape: {adata.n_obs} {count_noun} x {adata.n_vars} genes",
        f"obs columns: {obs_cols}",
    ]
    for c in cat_cols[:5]:
        cats = adata.obs[c].cat.categories.tolist()
        summary_parts.append(f"  {c}: {len(cats)} categories — {cats[:10]}")
    if "spatial" in adata.obsm:
        summary_parts.append(f"Spatial coords: obsm['spatial'] {adata.obsm['spatial'].shape}")
    adata_summary = "\n".join(summary_parts)

    return h5ad_path, adata_summary, adata, ds.get("ground_truth_col")


def _build_agents(h5ad_path: str, adata_summary: str, paper_summary: str,
                  analysis_name: str, output_dir: str, max_iterations: int = 3,
                  max_fix_attempts: int = 5,
                  tool_selection_mode: str = "hybrid",
                  candidate_tool_count: int = 5):
    """Construct all CellVoyager + SpatialExplorer agent components."""
    from cellvoyager.hypothesis import HypothesisGenerator
    from cellvoyager.execution.legacy import IdeaExecutor
    from cellvoyager.logger import Logger

    from spatial_explorer.skills import SkillManager
    from spatial_explorer.tool_registry.tool_selector import ToolSelector
    from spatial_explorer.agents.planner_agent import PlannerAgent
    from spatial_explorer.agents.analyst_agent import AnalystAgent
    from spatial_explorer.agents.interpreter_agent import InterpreterAgent
    from spatial_explorer.agents.knowledge_validator import KnowledgeValidator
    from spatial_explorer.agents.orchestrator import Orchestrator

    prompt_dir = str(PROJECT_ROOT / "src" / "spatial_explorer" / "prompts")
    model_name = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    # Build coding prompts (same as AnalysisAgentV2.__init__)
    # Force utf-8; Windows default gbk chokes on typographic apostrophes in prompts.
    analyses_overview = open(
        os.path.join(prompt_dir, "DeepResearch_Analyses.txt"), encoding="utf-8"
    ).read()
    coding_guidelines_template = open(
        os.path.join(prompt_dir, "coding_guidelines.txt"), encoding="utf-8"
    ).read()
    coding_system_prompt = open(
        os.path.join(prompt_dir, "coding_system_prompt.txt"), encoding="utf-8"
    ).read().format(max_iterations=max_iterations)
    coding_guidelines = coding_guidelines_template.format(
        name=analysis_name,
        adata_path=h5ad_path,
        available_packages=AVAILABLE_PACKAGES,
        analyses_overview=analyses_overview,
    )

    logger = Logger(analysis_name, log_dir=str(PROJECT_ROOT / "logs"))

    # CellVoyager components (real code generation + Jupyter execution)
    hypothesis_generator = HypothesisGenerator(
        model_name=model_name,
        prompt_dir=prompt_dir,
        coding_guidelines=coding_guidelines,
        coding_system_prompt=coding_system_prompt,
        adata_summary=adata_summary,
        paper_summary=paper_summary,
        logger=logger,
        use_self_critique=True,
        use_documentation=True,
        max_iterations=max_iterations,
        deepresearch_background="",
        log_prompts=False,
    )

    executor = IdeaExecutor(
        hypothesis_generator=hypothesis_generator,
        client=None,  # uses _LiteLLMClientShim fallback
        model_name=model_name,
        prompt_dir=prompt_dir,
        coding_guidelines=coding_guidelines,
        coding_system_prompt=coding_system_prompt,
        adata_summary=adata_summary,
        paper_summary=paper_summary,
        logger=logger,
        h5ad_path=h5ad_path,
        output_dir=output_dir,
        analysis_name=analysis_name,
        max_iterations=max_iterations,
        max_fix_attempts=max_fix_attempts,
        use_self_critique=True,
        use_VLM=True,
        use_documentation=True,
    )

    # SpatialExplorer agent layer
    sm = SkillManager()
    ts = ToolSelector()
    planner = PlannerAgent(
        sm,
        ts,
        tool_selection_mode=tool_selection_mode,
        spatial_domain_candidate_count=candidate_tool_count,
    )
    analyst = AnalystAgent(hypothesis_generator, executor, ts)
    interpreter = InterpreterAgent()
    validator = KnowledgeValidator()
    orchestrator = Orchestrator(planner, analyst, interpreter, validator)

    return orchestrator, interpreter


# ── Column classification helpers ────────────────────────────────────────────

# Pre-existing / ground-truth / QC column names — never count as agent output
_EXCLUDED_COLS: frozenset[str] = frozenset({
    "cluster", "leiden", "louvain",
    "in_tissue", "array_row", "array_col", "barcode",
    "n_counts", "n_genes", "total_counts", "log1p_total_counts",
    "n_genes_by_counts", "log1p_n_genes_by_counts",
    "pct_counts_mt", "pct_counts_in_tissue",
    "sample", "batch", "condition",
})

# Substrings that flag a column as pre-existing annotation
_EXCLUDED_PATTERNS = ("gt_", "_gt", "ground_truth", "manual", "annotation",
                       "louvain", "broad_type", "celltype")

# Substrings that indicate agent-generated spatial domain columns.
# Composed of: verified tool IDs (shared source) + extra candidate tool
# hints + generic heuristic tokens. The verified-tool slice is derived
# from ``column_naming.AGENT_COLUMN_TOKENS`` — add a new tool there.
_AGENT_PATTERNS: tuple[str, ...] = (
    *sorted(AGENT_COLUMN_TOKENS),
    # Candidate / unverified tools that may still appear in outputs
    "bayesspace", "mender", "prost",
    # Generic heuristic tokens
    "agent", "domain", "niche", "spatial_cluster", "spatial_domain",
    "region", "leiden_spatial", "spatial_leiden", "fallback",
)


def _get_discrete_count(series) -> int | None:
    """Return the number of unique values if *series* looks like a discrete domain column.

    Returns:
        int   — unique-value count for categorical / integer / object dtypes.
        None  — for float dtypes or columns with > 100 unique values (not domains).
    """
    import numpy as np

    if hasattr(series, "cat"):
        return len(series.cat.categories)

    if hasattr(series, "dtype"):
        if np.issubdtype(series.dtype, np.floating):
            return None
        if np.issubdtype(series.dtype, np.integer) or series.dtype == object:
            n = series.nunique()
            # Upper bound raised 30→100: Xenium-class datasets routinely produce
            # 40-80 leiden clusters from default-resolution Leiden, still a valid
            # ARI/NMI candidate against e.g. 20-class cell-type GT.
            return n if n <= 100 else None

    return None


def _is_agent_column(col: str, n_cats: int, original_cols: set | None) -> bool:
    """Return True only for agent-produced categorical domain columns.

    Priority order when *original_cols* is provided:
      1. n_cats out of range → False
      2. col is NEW (not in original_cols) → True (regardless of name) —
         this captures honest fallbacks the agent named e.g. 'leiden' or
         'spatial_leiden' on platforms where those didn't pre-exist.
      3. col is pre-existing → False (untouched annotation).

    Without *original_cols*, fall back to name-pattern matching with
    exclusions.
    """
    col_lower = col.lower()

    # Category count guard (3..100, matches _get_discrete_count)
    if not (3 <= n_cats <= 100):
        return False

    # If we know which columns existed before the run, trust the diff.
    # An agent-NEW column counts as agent output even if its name matches
    # _EXCLUDED_COLS — the platform didn't have that column, so the agent
    # produced it as a fallback / clustering result.
    if original_cols is not None:
        if col in original_cols:
            return False
        return any(p in col_lower for p in _AGENT_PATTERNS)

    # No original_cols → name-pattern fallback (legacy path)
    if col in _EXCLUDED_COLS:
        return False
    if any(p in col_lower for p in _EXCLUDED_PATTERNS):
        return False
    return any(p in col_lower for p in _AGENT_PATTERNS)


def _scan_agent_columns(h5ad_path: str, output_dir: str,
                        original_cols: set | None = None) -> list[str]:
    """Scan h5ad files for columns the agent created (not pre-existing).

    Returns column names that look like agent-created domain labels.
    """
    import glob as _glob
    import scanpy as sc

    h5ad_files = [h5ad_path]
    for f in _glob.glob(os.path.join(output_dir, "**/*.h5ad"), recursive=True):
        if f not in h5ad_files:
            h5ad_files.append(f)

    found = []
    for path in h5ad_files:
        try:
            adata = sc.read_h5ad(path)
            for col in adata.obs.columns:
                if col in found:
                    continue
                n_cats = _get_discrete_count(adata.obs[col])
                if n_cats is None:
                    continue
                if _is_agent_column(col, n_cats, original_cols):
                    found.append(col)
        except Exception:
            continue
    return found


def _spatial_key(adata) -> str | None:
    for key in ("spatial", "X_spatial", "spatial_coords", "X_spatial_coords"):
        if key in adata.obsm:
            return key
    return None


def _batch_col(adata) -> str | None:
    for col in ("slices", "slice_id", "source_experiment", "Slice", "slice", "_batch", "batch"):
        if col in adata.obs.columns and adata.obs[col].nunique(dropna=False) > 1:
            return col
    return None


def _compute_pas_for_prediction(adata, pred_col: str) -> dict:
    spatial_key = _spatial_key(adata)
    if spatial_key is None or pred_col not in adata.obs.columns:
        return {}
    batch_col = _batch_col(adata)
    if batch_col is None:
        out = compute_pas(adata.obs[pred_col], adata.obsm[spatial_key], k=10)
        return {**out, "pas_spatial_key": spatial_key}

    batch_values = adata.obs[batch_col].astype("string")
    by_slice = {}
    total_abnormal = 0
    total_evaluated = 0
    for slice_id in batch_values.dropna().unique().tolist():
        mask = batch_values == slice_id
        out = compute_pas(
            adata.obs.loc[mask, pred_col],
            adata.obsm[spatial_key][mask.to_numpy()],
            k=10,
        )
        by_slice[str(slice_id)] = out["pas"]
        total_abnormal += int(out["pas_n_abnormal"])
        total_evaluated += int(out["pas_n_evaluated"])
    numeric = [value for value in by_slice.values() if value is not None]
    return {
        "pas": round(float(total_abnormal / total_evaluated), 6) if total_evaluated else None,
        "pas_k": 10,
        "pas_spatial_key": spatial_key,
        "pas_batch_col": batch_col,
        "pas_n_slices": len(by_slice),
        "pas_macro_by_slice": round(float(sum(numeric) / len(numeric)), 6) if numeric else None,
        "pas_by_slice": by_slice,
        "pas_n_abnormal": total_abnormal,
        "pas_n_evaluated": total_evaluated,
    }


def _find_accuracy(h5ad_path: str, output_dir: str,
                   ground_truth_col: str | None,
                   original_cols: set | None = None) -> list[dict]:
    """Scan for AGENT-CREATED domain columns and compute ARI/NMI.

    ONLY evaluates columns newly created by the agent.  Pre-existing columns
    ('cluster', 'leiden', QC metrics, etc.) are excluded even if they happen
    to be categorical.

    Args:
        h5ad_path:       Original h5ad file path (may have been overwritten by agent).
        output_dir:      Directory where agent may have written new h5ad files.
        ground_truth_col: Column name to compare against (e.g. 'cluster').
        original_cols:   Set of obs column names that existed BEFORE the run.
                         When provided, any new categorical column is a candidate.

    Returns:
        List of dicts sorted by ARI descending.  Empty list means no agent
        domain columns were found — ``accuracy_computed`` should be False.
    """
    # Always scan for agent-created columns first
    agent_cols = _scan_agent_columns(h5ad_path, output_dir, original_cols)

    if not ground_truth_col:
        if agent_cols:
            print(f"  INFO: Agent created {len(agent_cols)} domain column(s): "
                  f"{agent_cols}")
            print(f"  No ground truth column configured for this dataset "
                  f"-- ARI/NMI skipped.")
        else:
            print(f"  WARNING: No ground truth configured AND no agent "
                  f"domain columns found.")
        return []

    if not agent_cols:
        print(f"  WARNING: Ground truth column '{ground_truth_col}' configured "
              f"but agent did not produce any new spatial domain columns.")
        return []

    import scanpy as sc
    import glob as _glob

    # Candidate h5ad files: original path + anything the agent wrote
    h5ad_files = [h5ad_path]
    for f in _glob.glob(os.path.join(output_dir, "**/*.h5ad"), recursive=True):
        if f not in h5ad_files:
            h5ad_files.append(f)

    results = []
    for path in h5ad_files:
        try:
            adata = sc.read_h5ad(path)
            if ground_truth_col not in adata.obs.columns:
                continue
            gt = adata.obs[ground_truth_col]

            for col in adata.obs.columns:
                if col == ground_truth_col:
                    continue
                n_cats = _get_discrete_count(adata.obs[col])
                if n_cats is None:
                    continue

                if not _is_agent_column(col, n_cats, original_cols):
                    continue

                spatial_meta = adata.uns.get("spatial_metadata", {}) or {}
                if str(spatial_meta.get("benchmark", "")).lower() == "istbench":
                    from spatial_explorer.istbench_metrics import compute_istbench_metrics

                    metrics = compute_istbench_metrics(
                        adata,
                        col,
                        gt_col=ground_truth_col,
                        slice_col=str(spatial_meta.get("slice_col", "slices")),
                        spatial_key=str(spatial_meta.get("spatial_key", "spatial")),
                    )
                    pas_metrics = {}
                else:
                    metrics = compute_ari_nmi(gt, adata.obs[col])
                    pas_metrics = _compute_pas_for_prediction(adata, col)
                if metrics["n_gt_evaluated"] == 0:
                    continue
                results.append({
                    "source": os.path.basename(path),
                    "column": col,
                    "n_domains": n_cats,
                    **metrics,
                    **pas_metrics,
                })
        except Exception:
            continue

    results.sort(key=lambda x: x["ari"], reverse=True)
    return results


def _attach_result_arbitration(
    result: dict,
    *,
    source_result_path: str | None = None,
) -> dict:
    """Attach post-hoc SDD result arbitration to a run result payload."""

    result["result_arbitration"] = arbitrate_sdd_results(
        result,
        source_result_path=source_result_path,
    )
    return result


def _attach_core8_evidence_summary(result: dict, *, output_dir: str) -> dict:
    """Attach report-ready Core8 evidence if this output dir has Core8 artifacts."""

    try:
        summary = discover_core8_evidence_summary(
            Path(output_dir),
            write_missing=True,
        )
    except Exception as exc:
        result.setdefault("warnings", []).append(
            f"core8_evidence_summary_attach_failed: {type(exc).__name__}: {exc}"
        )
        return result
    if summary is None:
        return result
    result.setdefault("report", {})["core8_evidence_summary"] = summary
    return result


def _add_run_args(p: "argparse.ArgumentParser") -> None:
    """Attach all 'run' subcommand flags to ``p``.

    Factored out so the same flag set is shared between the explicit ``run``
    subparser and the top-level parser used when no subcommand is given
    (backward compatibility with the pre-subparser CLI).
    """
    p.add_argument("--dataset", choices=list(DATASETS.keys()), default="mouse_brain")
    p.add_argument(
        "--user-goal",
        default="Analyze spatial domain structure, cell type composition, "
                "and key spatially variable genes in this spatial transcriptomics dataset",
    )
    p.add_argument("--output-dir", default=None)
    p.add_argument("--max-debate-rounds", type=int, default=3)
    p.add_argument("--max-iterations", type=int, default=3,
                    help="Max code generation iterations per step")
    p.add_argument("--max-steps", type=int, default=4,
                    help="Max analysis steps in the plan (default 4)")
    p.add_argument("--fast-mode", action="store_true",
                    help="Reduce max_fix_attempts from 5 to 3 for speed")
    p.add_argument("--direct-mode", action="store_true",
                    help="Bypass HypothesisGenerator; generate code directly from plan goals")
    p.add_argument("--core8-pipeline", action="store_true",
                    help="Run the executable Core8 multi-function pipeline: gate "
                         "which of the 8 functions the dataset supports, then run "
                         "each supported function and aggregate, instead of a "
                         "single user-goal debate plan (Phase 1 / G3)")
    # Optional resources that UNLOCK extra core8 functions in the gating
    # (Phase 3.2): a reference scRNA makes cell_type_annotation + deconvolution
    # 'ready'; a TF list unlocks GRN; an LR resource makes CCI a ready (non-
    # proxy) route; a GMT helps pathway. Absent -> those functions gate as
    # blocked/proxy (the correct, transparent default).
    p.add_argument("--reference-h5ad", default=None,
                    help="Reference scRNA h5ad (core8-pipeline: unlock cell_type/deconvolution)")
    p.add_argument("--reference-label-column", default="celltype",
                    help="Cell-type label column in --reference-h5ad (e.g. celltype_new); "
                         "used by cell_type/deconvolution adapters")
    p.add_argument("--pathway-gmt", default=None,
                    help="Pathway GMT gene-set file (core8-pipeline pathway resource)")
    p.add_argument("--tf-list", default=None,
                    help="TF list file (core8-pipeline: unlock gene_regulatory_network)")
    p.add_argument("--ligand-receptor-resource", default=None,
                    help="Ligand-receptor resource (core8-pipeline: CCI ready route)")
    p.add_argument("--predict-visual", dest="predict_visual", action="store_true", default=True,
                    help="Generate gpt-image-2 predicted visualization per function "
                         "(DEFAULT ON; AI illustrative panel built from the run's REAL findings, "
                         "labeled NOT-measured / NOT-a-validated-prediction).")
    p.add_argument("--no-predict-visual", dest="predict_visual", action="store_false",
                    help="Disable the default gpt-image-2 predicted visualization.")
    p.add_argument("--with-literature", action="store_true",
                    help="Query PubMed (internet) for related literature per function "
                         "and add references (URLs) to the report — context for human "
                         "verification, not result proof (best-effort, opt-in)")
    p.add_argument("--treat-unlabeled", action="store_true",
                    help="DEPLOYMENT MODE: ignore any ground-truth labels for this dataset "
                         "(force ground_truth_col=None). The domain count K is then estimated "
                         "BLINDLY (silhouette) and no ARI/accuracy is scored — exactly the "
                         "real-world case of analysing a brand-new unlabeled sample.")
    p.add_argument("--benchmark", action="store_true",
                    help="BENCHMARK/REPRODUCIBILITY MODE: run every reference-based tool at FULL "
                         "scale instead of the bounded-smoke defaults (which silently produce "
                         "fake-low metrics), and disable the retained-prediction offline shortcut "
                         "so deconvolution runs FRESH (blind). One flag => the headline benchmark "
                         "numbers reproduce without needing to know each tool's env overrides.")
    p.add_argument(
        "--tool-selection-mode",
        choices=["rule", "llm", "hybrid"],
        default="hybrid",
        help=(
            "Tool selection strategy for PlannerAgent. "
            "'rule' = keyword matching against trigger_conditions (fast, deterministic). "
            "'llm' = LLM reranks candidates (slower, better for complex queries). "
            "'hybrid' = rule first, LLM fallback if rule hits < 4 (default, recommended)."
        ),
    )
    p.add_argument(
        "--candidate-tool-count",
        type=int,
        default=5,
        help=(
            "Number of spatial-domain candidate tools DataScout/Planner should "
            "keep in the default pool (default 5). Increase for broader "
            "benchmark sweeps; decrease for faster exploratory runs."
        ),
    )
    p.add_argument(
        "--tool-selection-report",
        default=None,
        help=(
            "Optional path to a validated tool_selection_report JSON. When "
            "provided, Planner receives it as a bounded candidate-pool "
            "contract in addition to DataScout context."
        ),
    )
    p.add_argument("--clean-obs", action=argparse.BooleanOptionalAction,
                    default=True,
                    help="Drop non-native obs columns before run to prevent "
                         "residual pollution (default: True, use --no-clean-obs to disable)")
    p.add_argument(
        "--platform",
        choices=[
            "auto", "visium", "visium_hd", "xenium", "merfish",
            "slide_seq", "stereo_seq", "starmap", "cosmx",
            "benchmarkst_her2st", "benchmarkst_mhypo", "benchmarkst_mpfc",
        ],
        default="auto",
        help=(
            "Override the platform loader for --dataset. 'auto' (default) "
            "uses DATASETS[name]['platform']. Explicit values bypass the "
            "DATASETS mapping and dispatch directly to data_io.load_dataset."
        ),
    )
    p.add_argument(
        "--no-scout", action="store_true",
        help="Disable DataScoutAgent (Phase 3). "
             "Planner reverts to Phase 2 LLM-only tool selection. "
             "Escape hatch for debugging scout-induced issues.",
    )


def _run_command(args) -> bool:
    """Execute a single pipeline run (the historical default behaviour)."""
    _apply_api_config()

    ds = DATASETS[args.dataset]
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = args.output_dir or str(
        PROJECT_ROOT / "outputs" / f"{args.dataset}_{ts}"
    )
    for subdir in ["figures", "sub_notebooks", "data", "csv"]:
        os.makedirs(os.path.join(output_dir, subdir), exist_ok=True)

    _restore_log, _log_path = _install_run_log(output_dir)
    if _log_path:
        print(f"[run-log] capturing run to {_log_path}")

    # Stop the heaviest child (a step's kernel) before the machine runs out of memory,
    # instead of letting the OS choose -- see agent_runtime/memory_guard.py.
    _memory_guard = None
    try:
        from spatial_explorer.agent_runtime.memory_guard import MemoryGuard
        if MemoryGuard.enabled():
            _memory_guard = MemoryGuard(log_path=os.path.join(output_dir, "memory_guard.log")).start()
    except Exception as _mg_err:
        print(f"[MemoryGuard] not started: {_mg_err}")

    try:
        return _main_body(args, ds, output_dir)
    finally:
        if _memory_guard is not None:
            _memory_guard.stop()
        _restore_log()


def _bless_command(args) -> bool:
    """Bless K candidate runs and select the best (Stage 4)."""
    _apply_api_config()
    from spatial_explorer.reproducibility.bless import bless_dataset
    return bless_dataset(args)


def _replay_command(args) -> bool:
    """Replay a blessed golden notebook (Stage 5)."""
    _apply_api_config()
    from spatial_explorer.reproducibility.replay import replay_dataset
    return replay_dataset(args)


def _eval_command(args) -> bool:
    """Run K_eval=N independent runs for benchmark statistics (Stage 7)."""
    _apply_api_config()
    from spatial_explorer.reproducibility.eval_harness import run_eval
    return run_eval(args)


def _core8_preview_placeholder(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("no-execution core8 preview placeholder\n", encoding="utf-8")
    return path


def _core8_preview_resource(
    *,
    explicit: str | None,
    enabled: bool,
    placeholder_dir: Path,
    filename: str,
) -> Path | None:
    if explicit:
        return Path(explicit)
    if enabled:
        return _core8_preview_placeholder(placeholder_dir / filename)
    return None


def _core8_preview_profile_from_json(path: Path):
    from spatial_explorer.data_scout.data_profile import DataProfile

    payload = json.loads(path.read_text(encoding="utf-8"))
    if "profile" in payload and isinstance(payload["profile"], dict):
        payload = payload["profile"]
    allowed = set(DataProfile.__dataclass_fields__)
    filtered = {key: value for key, value in payload.items() if key in allowed}
    return DataProfile(**filtered)


def _core8_preview_synthetic_profile(*, spatial: bool, reference: bool):
    from spatial_explorer.data_scout.data_profile import DataProfile

    return DataProfile(
        n_obs=1500,
        n_vars=6000,
        zero_ratio=0.9,
        median_umi=2800.0,
        spatial_bbox_width=1200.0 if spatial else 0.0,
        spatial_bbox_height=900.0 if spatial else 0.0,
        spot_density=0.001 if spatial else 0.0,
        platform_guess="visium" if spatial else "unknown",
        platform_confidence="high" if spatial else "low",
        morans_I_top20_mean=0.25 if spatial else 0.0,
        morans_I_top20_max=0.55 if spatial else 0.0,
        morans_I_top20_min=0.07 if spatial else 0.0,
        morans_I_top5_genes={"G1": 0.55} if spatial else {},
        morans_computation_status="ok" if spatial else "failed_unknown",
        has_reference_scrna=reference,
        species_guess="human",
        species_confidence="medium",
        scale_bin="medium",
        sparsity_bin="medium",
        dataset_name="core8_synthetic_planning_profile",
    )


def _core8_preview_command(args) -> bool:
    """Write a safe no-execution Core8 planning preview."""
    from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
        Core8PipelineResources,
        build_core8_pipeline_blueprint,
    )
    from spatial_explorer.agents.orchestrator import Orchestrator

    out_dir = Path(args.out_dir or PROJECT_ROOT / "outputs" / "core8_preview")
    if not out_dir.is_absolute():
        out_dir = PROJECT_ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    placeholder_dir = out_dir / "_core8_preview_placeholders"

    resources = Core8PipelineResources(
        reference_h5ad=_core8_preview_resource(
            explicit=args.reference_h5ad,
            enabled=args.with_reference,
            placeholder_dir=placeholder_dir,
            filename="reference.h5ad",
        ),
        ligand_receptor_resource=_core8_preview_resource(
            explicit=args.ligand_receptor_resource,
            enabled=args.with_lr_resource,
            placeholder_dir=placeholder_dir,
            filename="ligand_receptor.tsv",
        ),
        pathway_gmt=_core8_preview_resource(
            explicit=args.pathway_gmt,
            enabled=args.with_pathway_gmt,
            placeholder_dir=placeholder_dir,
            filename="genesets.gmt",
        ),
        tf_list=_core8_preview_resource(
            explicit=args.tf_list,
            enabled=args.with_tf_list,
            placeholder_dir=placeholder_dir,
            filename="tfs.txt",
        ),
    )
    profile = (
        _core8_preview_profile_from_json(Path(args.profile_json))
        if args.profile_json
        else _core8_preview_synthetic_profile(
            spatial=not args.no_spatial,
            reference=bool(resources.reference_h5ad),
        )
    )
    blueprint = build_core8_pipeline_blueprint(
        profile,
        resources,
        top_n=max(1, int(args.top_n)),
    )
    blueprint_payload = blueprint.to_dict()

    preview_report = Orchestrator.__new__(Orchestrator).preview_core8_pipeline(
        blueprint
    )
    preview_payload = {
        "schema_version": "agent_runtime_core8_pipeline_preview_report.v1",
        "executes_tools": False,
        "would_execute": False,
        "blueprint_path": "agent_runtime_core8_pipeline_blueprint.v1.json",
        "report": preview_report.to_dict(),
    }

    blueprint_path = out_dir / "agent_runtime_core8_pipeline_blueprint.v1.json"
    preview_path = out_dir / "agent_runtime_core8_pipeline_preview_report.v1.json"
    blueprint_path.write_text(
        json.dumps(blueprint_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    preview_path.write_text(
        json.dumps(preview_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        "core8-preview wrote "
        f"{blueprint_path} and {preview_path}; "
        f"functions={blueprint_payload['function_count']} "
        f"status_counts={json.dumps(blueprint_payload['status_counts'], sort_keys=True)} "
        "executes_tools=False would_execute=False"
    )
    return True


def _build_top_parser() -> "argparse.ArgumentParser":
    parser = argparse.ArgumentParser(
        description="SpatialExplorer — autonomous spatial transcriptomics agent",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="<command>")

    # `run` subcommand (the historical default).
    p_run = subparsers.add_parser(
        "run",
        help="Run a single analysis pipeline (default).",
        description="Run the full multi-agent pipeline once.",
    )
    _add_run_args(p_run)

    # `bless` — see Nature Methods plan §4.6.
    p_bless = subparsers.add_parser(
        "bless",
        help="Run K candidates, select best, write golden_meta.json.",
        description="Generate K_bless candidate runs and bless the best by score.",
    )
    _add_run_args(p_bless)
    p_bless.add_argument(
        "--k", type=int, default=None,
        help="Number of candidate runs (default: CONFIG.reproducibility.k_bless = 4).",
    )
    p_bless.add_argument(
        "--parallel", type=int, default=None,
        help="Override adaptive parallelism. 1 = strictly serial.",
    )
    p_bless.add_argument(
        "--allow-regenerate", action="store_true",
        help="Overwrite an existing golden without confirmation.",
    )

    # `replay` — see Nature Methods plan §4.6.
    p_replay = subparsers.add_parser(
        "replay",
        help="Replay a blessed golden notebook (strict by default).",
    )
    p_replay.add_argument("--dataset", choices=list(DATASETS.keys()), required=True)
    p_replay.add_argument(
        "--strict", action="store_true",
        help="Halt on any cell failure or fingerprint mismatch (default behaviour).",
    )
    p_replay.add_argument(
        "--allow-regenerate", action="store_true",
        help="On cell failure invoke the Repair Agent (Stage 6).",
    )
    p_replay.add_argument("--output-dir", default=None,
        help="Override the replay snapshot location.")

    # `eval` — see Nature Methods plan §6.3.
    p_eval = subparsers.add_parser(
        "eval",
        help="Run K_eval=N independent runs for benchmark statistics.",
    )
    _add_run_args(p_eval)
    p_eval.add_argument(
        "--k", type=int, default=None,
        help="Number of independent runs (default: CONFIG.reproducibility.k_eval = 30).",
    )
    p_eval.add_argument(
        "--no-resume", action="store_true",
        help="Disable checkpoint resume (default: resume from .state.json).",
    )

    p_core8_preview = subparsers.add_parser(
        "core8-preview",
        help="Write a no-execution Core8 Agent pipeline preview.",
        description=(
            "Build the Core8 pipeline blueprint and Orchestrator preview report "
            "without loading datasets, calling LLMs, or executing tools."
        ),
    )
    p_core8_preview.add_argument("--out-dir", default=None)
    p_core8_preview.add_argument("--top-n", type=int, default=4)
    p_core8_preview.add_argument("--profile-json", default=None)
    p_core8_preview.add_argument("--no-spatial", action="store_true")
    p_core8_preview.add_argument("--with-reference", action="store_true")
    p_core8_preview.add_argument("--with-lr-resource", action="store_true")
    p_core8_preview.add_argument("--with-pathway-gmt", action="store_true")
    p_core8_preview.add_argument("--with-tf-list", action="store_true")
    p_core8_preview.add_argument("--reference-h5ad", default=None)
    p_core8_preview.add_argument("--ligand-receptor-resource", default=None)
    p_core8_preview.add_argument("--pathway-gmt", default=None)
    p_core8_preview.add_argument("--tf-list", default=None)

    # Backward compat: also accept all run flags on the top-level parser. When
    # no subcommand is given (the historical invocation), we route to `run`.
    _add_run_args(parser)

    return parser


def main():
    parser = _build_top_parser()
    args = parser.parse_args()

    # Benchmark/reproducibility mode: run reference-based tools at FULL scale (the bounded-smoke
    # defaults silently produce fake-low metrics, e.g. STAMapper mode-collapse, deconv tiny
    # subsamples) and disable the retained-prediction offline shortcut so deconvolution runs FRESH
    # (blind). setdefault => an explicit user env still wins. One flag => the headline benchmark
    # numbers reproduce without anyone needing to know each tool's individual env overrides.
    if getattr(args, "benchmark", False):
        apply_benchmark_env()
        print("[benchmark] full-scale mode: STAMapper/SVG/deconv caps lifted; deconvolution "
              "retained-prediction offline shortcut disabled (fresh blind run).")

    # Deployment mode: treat the dataset as genuinely unlabeled (16.11). Null its
    # ground_truth_col so the scout blind-estimates K (suggested_n_classes) and the
    # figures/scoring skip GT-based ARI/accuracy — the real unlabeled-sample path.
    if getattr(args, "treat_unlabeled", False) and getattr(args, "dataset", None) in DATASETS:
        DATASETS[args.dataset] = _apply_deployment_mode(DATASETS[args.dataset])
        print(f"[treat-unlabeled] '{args.dataset}': deployment mode. "
              f"ground_truth_col="
              f"{DATASETS[args.dataset]['_withheld_ground_truth_col']!r} nulled AND "
              f"dropped from obs; paper_summary replaced by tissue_context (the "
              f"published summary names the annotated class count). K is estimated "
              f"from the sample; no GT scoring in-run -- score offline against the "
              f"source file.")

    command = getattr(args, "command", None) or "run"
    if command == "run":
        return _run_command(args)
    if command == "bless":
        return _bless_command(args)
    if command == "replay":
        return _replay_command(args)
    if command == "eval":
        return _eval_command(args)
    if command == "core8-preview":
        return _core8_preview_command(args)
    parser.error(f"unknown command: {command}")


BENCHMARK_ENV = {
    "SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS": "100000",
    "SPATIAL_EXPLORER_STAMAPPER_MAX_REFERENCE_CELLS": "100000",
    "SPATIAL_EXPLORER_STAMAPPER_MAX_GENES": "5000",
    "SPATIAL_EXPLORER_STAMAPPER_EPOCHS": "60",
    "SPATIAL_EXPLORER_STAMAPPER_N_PASS": "8",
    "SPATIAL_EXPLORER_SVG_INPUT_MAX_GENES": "0",   # unbounded SVG input gene set
    "SPATIAL_EXPLORER_SVG_MAX_GENES": "2000",
    # Li & Pinello method scripts (prereg svg_ensemble_20260923, 22:4x): rank every gene (no MT drop),
    # Moran's I on a Delaunay graph, SOMDE SomNode k=10, SpatialDE2 covariate = row sum of the log-normalized X
    "SPATIAL_EXPLORER_SVG_DROP_ARTIFACT_GENES": "0",
    "SPATIAL_EXPLORER_SVG_MORAN_DELAUNAY": "1",
    "SPATIAL_EXPLORER_SOMDE_NODE_SIZE": "10",
    "SPATIAL_EXPLORER_SVG_SPATIALDE2_COVARIATE": "x_rowsum",
    # prereg svg_ensemble_20260923 (09-24 05:47): scGCO split over processes by gene like identify_spatial_genes;
    # nnSVG on scran library-size log counts with n_threads = 10 like run_nnSVG.R
    "SPATIAL_EXPLORER_SCGCO_PROCESSES": "8",
    "SPATIAL_EXPLORER_SCGCO_GRAPH_WEIGHTS": "raw_first_gene",   # run_scGCO.py: exp = data.iloc[:, 0] (prereg 06:27)
    "SPATIAL_EXPLORER_SVG_NNSVG_NORMALIZATION": "scran_library",
    "SPATIAL_EXPLORER_SVG_NNSVG_THREADS": "10",
    "SPATIAL_EXPLORER_DECONV_MAX_SPOTS": "100000",
    "SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS": "100000",
    "SPATIAL_EXPLORER_DECONV_MAX_GENES": "5000",
    # the R bridges' own 1800 s cap cut full-scale runs short (SpatialDWLS on SB dataset17, RCTD on
    # dataset1); the full-run budget is 3600 s a dataset
    "SPATIAL_EXPLORER_DECONV_SPATIALDWLS_TIMEOUT_SECONDS": "3500",
    "SPATIAL_EXPLORER_DECONV_RCTD_TIMEOUT_SECONDS": "3500",
    "SPATIAL_EXPLORER_DECONV_CARD_TIMEOUT_SECONDS": "3500",
    "SPATIAL_EXPLORER_DECONV_SPATIALDECON_TIMEOUT_SECONDS": "3500",
    "SPATIAL_EXPLORER_DECONV_STDECONVOLVE_TIMEOUT_SECONDS": "3500",
    "SPATIAL_EXPLORER_DECONV_SPOTLIGHT_TIMEOUT_SECONDS": "3500",
    # SpatialBenchmarking's Codes/Deconvolution/RCTD_pipeline.r: run.RCTD(myRCTD, doublet_mode = 'full');
    # the adapter's 'doublet' allows at most two cell types a spot
    "SPATIAL_EXPLORER_DECONV_RCTD_DOUBLET_MODE": "full",
    # SpatialBenchmarking's STRIDE_pipeline.sh and RCTD_pipeline.r pass every gene; the tools select their own
    "SPATIAL_EXPLORER_DECONV_STRIDE_MAX_GENES": "0",
    # STRIDE_pipeline.sh passes no --gene-use (STRIDE finds its own markers) and the full matrices
    "SPATIAL_EXPLORER_DECONV_STRIDE_GENE_USE": "default",
    "SPATIAL_EXPLORER_DECONV_STRIDE_FULL_GENES": "1",
    # SpatialDWLS_pipeline.r: Giotto runDWLSDeconv (spot clusters restrict the cell types), scran markers, n_cell 20
    "SPATIAL_EXPLORER_DECONV_SPATIALDWLS_PROTOCOL": "spatialbenchmarking",
    # Tangram_pipeline.py: scRNA normalize_total only, spatial raw counts (density prior), top-200 rank_genes_groups markers
    "SPATIAL_EXPLORER_DECONV_TANGRAM_PROTOCOL": "spatialbenchmarking",
    "SPATIAL_EXPLORER_DECONV_RCTD_MAX_GENES": "0",
    # SpatialBenchmarking's Codes/Deconvolution/Cell2location_pipeline.py: filter_genes selection,
    # N_cells_per_location=30, detection_alpha=200, reference batch 2500 / spatial full batch, 1000
    # posterior samples, GPU (epochs 250 / 30000 come from the fidelity table's Tier-2)
    "SPATIAL_EXPLORER_DECONV_CELL2LOCATION_GENE_FILTER": "cell2location",
    "SPATIAL_EXPLORER_DECONV_CELL2LOCATION_N_CELLS_PER_LOCATION": "30",
    "SPATIAL_EXPLORER_DECONV_CELL2LOCATION_DETECTION_ALPHA": "200",
    "SPATIAL_EXPLORER_DECONV_CELL2LOCATION_BATCH_SIZE": "2500",
    "SPATIAL_EXPLORER_DECONV_CELL2LOCATION_POSTERIOR_SAMPLES": "1000",
    "SPATIAL_EXPLORER_DECONV_CELL2LOCATION_ACCELERATOR": "auto",
    "SPATIAL_EXPLORER_CCI_MAX_CELLS": "10000",
    "SPATIAL_EXPLORER_CCI_MAX_LR_PAIRS": "0",   # 0 = full CellChatDB (no LR truncation)
}


def apply_benchmark_env() -> dict[str, str]:
    """The --benchmark caps, setdefault onto os.environ (an explicit user env still wins).

    Also drops the retained-prediction shortcut so deconvolution runs fresh (blind). Shared
    with scripts/verify_dataset_matrix.py so a scripted full run uses exactly these values.
    """
    applied = {}
    for key, value in BENCHMARK_ENV.items():
        if key not in os.environ:
            applied[key] = value
        os.environ.setdefault(key, value)
    os.environ.pop("SPATIAL_EXPLORER_DECONV_RETAINED_PREDICTION_CSV", None)
    return applied


def _main_body(args, ds, output_dir):
    print("=" * 70)
    print("  Orchestrator-Based Spatial Agent")
    print(f"  Dataset:      {args.dataset}")
    _ds_platform = DATASETS[args.dataset].get("platform") or _DATASET_PLATFORM.get(args.dataset, "visium")
    _platform_disp = getattr(args, "platform", "auto")
    if _platform_disp == "auto":
        _platform_disp = f"{_ds_platform} (auto)"
    print(f"  Platform:     {_platform_disp}")
    print(f"  Goal:         {args.user_goal[:80]}")
    print(f"  Model:        {os.environ.get('ANTHROPIC_MODEL')}")
    print(f"  Output:       {output_dir}")
    print(f"  Debate:       max {args.max_debate_rounds} rounds")
    print(f"  Iterations:   max {args.max_iterations} per step")
    print(f"  Max steps:    {args.max_steps}")
    print(f"  Fast mode:    {args.fast_mode}")
    print(f"  Direct mode:  {args.direct_mode}")
    print(f"  Clean obs:    {args.clean_obs}")
    if args.tool_selection_report:
        print(f"  Tool report:  {args.tool_selection_report}")
    print("=" * 70)

    # ── 1. Load data ────────────────────────────────────────────
    print("\n[1/4] Loading data...")
    t0 = time.time()
    platform_arg = getattr(args, "platform", "auto")
    platform_override = None if platform_arg == "auto" else platform_arg
    h5ad_path, adata_summary, adata, gt_col = _load_data(
        args.dataset, clean_obs=args.clean_obs, platform=platform_override,
    )
    print(f"  Loaded: {adata.n_obs} spots x {adata.n_vars} genes in {time.time()-t0:.1f}s")
    print(f"  Summary:\n{adata_summary[:300]}")
    original_cols: set[str] = set(adata.obs.columns)  # snapshot before the run

    # ── 1b. Tool-fidelity resolver (Phase-24 P2) ────────────────
    # Make paper-faithful tool config the deployment DEFAULT, size-gated: deconv/
    # cell_type/CCI/SVG/pathway/QC reference tools get paper config when the dataset
    # is small enough (n_spots <= 50k). --benchmark forces FULL incl. GPU-heavy Tier-2.
    # setdefault => any user-exported env still wins. SDD is intentionally untouched
    # (graphst/stagate/banksy already run paper config). Runs once, before any tool
    # executes (core8 or regular). See docs/tier2/phase24_p1_fidelity_audit.md.
    try:
        from spatial_explorer.agent_runtime.fidelity_resolver import apply_fidelity_env
        _fid_decisions = apply_fidelity_env(
            n_spots=int(adata.n_obs),
            n_genes=int(adata.n_vars),
            force_full=bool(getattr(args, "benchmark", False)),
            tissue=(DATASETS.get(args.dataset, {}).get("tissue_context") or None),
        )
        _fid_applied = [d for d in _fid_decisions if d.get("applied")]
        if _fid_applied:
            _fid_mode = "FULL (--benchmark)" if getattr(args, "benchmark", False) else "size-gated paper config"
            print(f"  [fidelity] {len(_fid_applied)} tool param(s) -> {_fid_mode} "
                  f"(n_spots={adata.n_obs}); SDD untouched.")
            # persist the calibration trail (which tool, which config, why)
            try:
                import json as _json
                _fid_path = os.path.join(output_dir, "fidelity_resolution.json")
                with open(_fid_path, "w") as _fh:
                    _json.dump({"n_spots": int(adata.n_obs), "n_genes": int(adata.n_vars),
                                "force_full": bool(getattr(args, "benchmark", False)),
                                "decisions": _fid_decisions}, _fh, indent=2)
            except Exception:
                pass
    except Exception as _fid_err:
        print(f"  [fidelity] resolver skipped: {_fid_err}")

    # Cache adata as .h5ad so the Jupyter setup cell always uses sc.read_h5ad().
    # This avoids sc.read_visium() failures when .h5 files are actually h5ad format
    # (e.g. DLPFC 151673 whose .h5 contains AnnData groups, not 10x matrix).
    cached_h5ad = os.path.join(output_dir, "data", "adata_cache.h5ad")
    _sanitize_obs_for_h5ad(adata)
    adata.write_h5ad(cached_h5ad)
    print(f"  Cached adata to: {cached_h5ad}")
    h5ad_path = cached_h5ad  # all downstream code uses this path

    # ── Phase 6: DataAnalystAgent (non-Visium platforms) ──────────────
    # Validates loaded adata and fixes issues via LLM + Jupyter kernel.
    # Skipped for Visium (already stable). Produces PlatformContext for
    # downstream Planner/Analyst prompt injection.
    platform_context = None
    _ds_platform = ds.get("platform") or _DATASET_PLATFORM.get(args.dataset, "visium")
    if _ds_platform != "visium":
        print("\n[DataAnalyst] Running data validation agent...")
        try:
            from spatial_explorer.agents.data_analyst_agent import DataAnalystAgent
            # Registry entries carry h5ad_path but no data_path, and an empty relpath
            # resolves to the repository root -- the agent then listed (and searched)
            # the whole checkout as "the dataset's files". Use the h5ad's own folder.
            if ds.get("data_path"):
                _da_data_path = _resolve_data_path(args.dataset, ds["data_path"])
            elif ds.get("h5ad_path"):
                _da_data_path = _resolve_data_path(args.dataset, ds["h5ad_path"]).parent
            else:
                _da_data_path = None
            _da_agent = DataAnalystAgent(
                h5ad_path=h5ad_path,
                output_dir=output_dir,
                platform=_ds_platform,
                data_path=_da_data_path,
            )
            adata, platform_context = _da_agent.run(adata, ground_truth_col=gt_col)
            if platform_context.validation_status == "fixed":
                _sanitize_obs_for_h5ad(adata)
                adata.write_h5ad(cached_h5ad)
                print(f"  [DataAnalyst] Re-cached fixed adata to: {cached_h5ad}")
            print(f"  [DataAnalyst] Status: {platform_context.validation_status}")
        except Exception as _da_err:
            print(f"  [DataAnalyst] WARNING: agent failed ({type(_da_err).__name__}: "
                  f"{_da_err}), continuing without it")
            platform_context = None
    else:
        # The VALIDATION agent is what Visium does not need; the data description
        # is needed regardless. Leaving platform_context None here meant every
        # Visium run -- 14 of the 19 benchmark datasets -- reached the analyst
        # with no platform, no n_obs and no n_vars, so _derived_tool_pool read an
        # empty platform, returned [] without a word, and the pool fell through
        # to the hardcoded ["graphst", "stagate"]. The derivation had never once
        # executed on Visium. PlatformContext's own docstring already says it can
        # be "built directly from spatial_metadata"; do that.
        print("\n[DataAnalyst] Skipped (Visium platform — already stable); "
              "building PlatformContext from the data")
        try:
            from spatial_explorer.data_io.platform_context import PlatformContext
            platform_context = PlatformContext.from_adata(
                adata, platform=_ds_platform, ground_truth_col=gt_col,
            )
            print(f"  [PlatformContext] platform={platform_context.platform} "
                  f"n_obs={platform_context.n_obs} n_vars={platform_context.n_vars} "
                  f"has_he_image={platform_context.has_he_image}")
        except Exception as _pc_err:  # noqa: BLE001 - never block the run
            platform_context = None
            print(f"  [PlatformContext] WARNING: could not build "
                  f"({type(_pc_err).__name__}: {_pc_err}); the tool pool will "
                  f"fall back to the hardcoded platform defaults")

    # ── Phase 4 Task 4.4-c: Morphology summary (H&E VLM) ───────────
    # Best-effort VLM read of adata.uns["spatial"] hires image.
    # Returns None on any failure — main pipeline never blocks.
    # Consumers: TopologyClassifier (Task 4.4-d), PlannerAgent
    # (Task 4.4-e) via scout_report + orchestrator.run threading.
    print("\n[Morphology] Extracting H&E morphology summary...")
    _has_he = True  # default for Visium
    _spatial_meta = adata.uns.get("spatial_metadata")
    if isinstance(_spatial_meta, dict) and "has_he" in _spatial_meta:
        _has_he = bool(_spatial_meta["has_he"])
    morphology_summary = get_morphology_summary(
        adata=adata,
        dataset_name=args.dataset,
        tissue_context=ds["tissue_context"],
        has_he_image=_has_he,
        paper_summary=ds["paper_summary"],
    )
    if morphology_summary:
        _preview = morphology_summary.splitlines()[0][:120]
        print(f"  [Morphology] OK ({len(morphology_summary)} chars): {_preview}")
    else:
        print("  [Morphology] unavailable — topology/plan will fall back to data features only.")

    # ── Phase 3: Data Scout (Task 3.5-a/b observer→consumer mode) ──
    # Produces DataScoutReport (profile + topology + tool recommendations)
    # and saves to output_dir. PlannerAgent consumes scout_report to drive
    # data-feature-driven tool selection in Round 1 plan generation.
    # --no-scout disables this and lets the planner/orchestrator use its
    # normal fallback selection path. In SDD-only direct fast path this can
    # still be fully local and deterministic.
    scout_report = None
    if args.no_scout:
        print("\n[DataScout] DISABLED via --no-scout flag. "
              "Using fallback planner/orchestrator tool selection.")
    else:
        print("\n[DataScout] Running scout...")
        try:
            _scout = DataScoutAgent(
                top_k_per_category=max(1, int(args.candidate_tool_count)),
            )
            scout_report = _scout.scout(
                adata=adata,
                dataset_name=args.dataset,
                ground_truth_col=gt_col,
                has_he_image=_has_he,
                has_reference_scrna=False,   # none have companion scRNA reference
                morphology_summary=morphology_summary,
            )
            scout_json_path = os.path.join(output_dir, "scout_report.json")
            scout_report.save_json(scout_json_path)
            print(f"  [DataScout] Report saved: {scout_json_path}")
            for _line in scout_report.summary_lines():
                print(f"  {_line}")
        except Exception as _scout_err:  # graceful degradation
            print(f"  [DataScout] WARNING: scout failed, continuing without it: "
                  f"{type(_scout_err).__name__}: {_scout_err}")
            scout_report = None

    tool_selection_contract = None
    if args.tool_selection_report:
        tool_selection_contract = ToolSelectionContract.from_path(
            args.tool_selection_report
        )
        print(
            "[tool-selection-report] loaded "
            f"dataset={tool_selection_contract.dataset_id}"
        )

    # ── 2. Build agents ─────────────────────────────────────────
    print("\n[2/4] Initializing agents...")
    orchestrator, interpreter = _build_agents(
        h5ad_path=h5ad_path,
        adata_summary=adata_summary,
        paper_summary=ds["paper_summary"],
        analysis_name=args.dataset,
        output_dir=output_dir,
        max_iterations=args.max_iterations,
        max_fix_attempts=4 if args.fast_mode else 5,
        tool_selection_mode=args.tool_selection_mode,
        candidate_tool_count=max(1, int(args.candidate_tool_count)),
    )
    print("  PlannerAgent, AnalystAgent, InterpreterAgent, KnowledgeValidator, Orchestrator ready")

    # ── 3. Run Orchestrator ─────────────────────────────────────
    print("\n[3/4] Running Orchestrator pipeline...")
    t0 = time.time()
    if getattr(args, "core8_pipeline", False):
        # Phase 1 / G3: executable Core8 multi-function pipeline. Gate which
        # functions the dataset supports (blueprint), run each supported one,
        # aggregate. Reuses all setup above; only the final call differs.
        if scout_report is None:
            raise SystemExit(
                "--core8-pipeline requires DataScout profiling; do not pass --no-scout"
            )
        print("  [Core8] Running executable multi-function pipeline (gated)...")
        # Phase 3.2b: cell_type/deconvolution DIRECT templates read the
        # reference scRNA + label column from env vars. --reference-h5ad sets
        # both the gating (resources, below) AND these execution env vars, so
        # those functions gate 'ready' AND actually run against the reference.
        # Benchmark datasets that ship their own reference (deconvolution SB32, cell-type
        # full hypothalamus) fall back to the registry value when --reference-h5ad is absent;
        # an explicit flag always wins.
        _registry_ref = DATASETS[args.dataset].get("reference_h5ad")
        if _registry_ref and not getattr(args, "reference_h5ad", None):
            args.reference_h5ad = str(_resolve_data_path(args.dataset, _registry_ref))
            if getattr(args, "reference_label_column", "celltype") == "celltype":
                args.reference_label_column = DATASETS[args.dataset].get(
                    "reference_label_column", "celltype"
                )
            print(f"  [Core8] reference from dataset registry: {args.reference_h5ad}")
        if getattr(args, "reference_h5ad", None):
            _ref_label = getattr(args, "reference_label_column", None) or "celltype"
            os.environ["SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD"] = str(args.reference_h5ad)
            os.environ["SPATIAL_EXPLORER_CELLTYPE_LABEL_COLUMN"] = _ref_label
            os.environ["SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD"] = str(args.reference_h5ad)
            os.environ["SPATIAL_EXPLORER_DECONV_LABEL_COLUMN"] = _ref_label
            print(f"  [Core8] reference wired: {args.reference_h5ad} (label_column={_ref_label})")
        from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
            Core8PipelineResources,
        )
        def _res_path(p):
            return Path(p) if p else None
        # GRN unblock fix (root cause): gene_regulatory_network was always "blocked"
        # because caps["tf_list"] was False — run_agent never supplied a default TF list
        # (only --tf-list, which defaults None). cis_target/atac/peak are OPTIONAL, so the
        # SOLE blocker was the missing TF list. Default it to the on-disk human TF list; the
        # GRN adapter auto-adds the mouse list as a candidate and picks by gene-name match.
        # TF list is a bundled package resource (tool, not data): GRN runs without
        # the replaceable/deletable data/ tree. Legacy data/ path stays as fallback.
        from spatial_explorer.resources import bundled_resource
        _default_tf_list = bundled_resource(
            "grn",
            "hs_hgnc_tfs.txt",
            legacy="vendor/core5_tools/GRN/pySCENIC-master/pySCENIC-master/resources/hs_hgnc_tfs.txt",
        )
        _tf_list = _res_path(getattr(args, "tf_list", None)) or (
            _default_tf_list if _default_tf_list.exists() else None
        )
        _core8_resources = Core8PipelineResources(
            reference_h5ad=_res_path(getattr(args, "reference_h5ad", None)),
            pathway_gmt=_res_path(getattr(args, "pathway_gmt", None)),
            tf_list=_tf_list,
            ligand_receptor_resource=_res_path(getattr(args, "ligand_receptor_resource", None)),
        )
        report, _core8_blueprint = orchestrator.run_core8_pipeline(
            profile=scout_report.profile,
            resources=_core8_resources,
            scout_report=scout_report,
            platform_context=platform_context,
            tool_selection_contract=tool_selection_contract,
            tissue_type=_resolve_tissue_type(ds),
        )
        _ev = report.core8_evidence_summary or {}
        print(f"  [Core8] gating status_counts={_ev.get('status_counts')}")
        print(f"  [Core8] executed_functions={_ev.get('executed_functions')}")
        print(f"  [Core8] blocked_functions={_ev.get('blocked_functions')}")
        try:
            from spatial_explorer.agent_runtime.core8_report import write_core8_report
            _gt_col = ds.get("ground_truth_col")
            _sdd_targets = _sdd_targets_for_dataset(args.dataset)
            _rep = write_core8_report(report, output_dir)
            print(f"  [Core8] confidence report: {_rep['md_path']} "
                  f"(overall_confidence={_rep['report'].get('overall_confidence')})")
            # Phase 9.4: internet literature agent FIRST — fetch related-paper references and
            # ATTACH them to the report's function records BEFORE the notebook is built, so the
            # per-step Evidence & Validation cells carry the literature. main_notebook.ipynb IS the
            # final report a reader sees; the report md/json is finalized with the same refs below.
            _refs = None
            if getattr(args, "with_literature", False):
                try:
                    from spatial_explorer.agents.literature_agent import (
                        references_for_report,
                    )
                    _refs = references_for_report(_rep["report"])
                    if _refs:
                        for _f in _rep["report"].get("functions", []):
                            _r = _refs.get(_f.get("function"))
                            if _r:
                                _f["references"] = _r
                        print(f"  [Core8] literature: PubMed refs added for "
                              f"{len(_refs)} functions")
                    else:
                        print("  [Core8] literature: no references found (offline/blocked?)")
                except Exception as _le:
                    print(f"  [Core8] literature skipped: {type(_le).__name__}: {_le}")
            # Phase 9.2 / Phase 10: generate the gold-standard figure set from the cached adata
            # (spatial maps, QC, SVG grid, SDD-vs-GT comparison + ARI/NMI bars), embed into every
            # sub-notebook AND the main notebook (now carrying literature), fold long code cells,
            # and score SDD vs the paper target.
            _benchmark_metrics: list = []
            try:
                from spatial_explorer.agent_runtime.core8_figures import (
                    enrich_outputs_with_figures,
                )
                # SDD targets plus the simulation benchmarks' own paper baselines; the
                # metric names (ARI/NMI, Kendall/auPRC, PCC/SSIM/RMSE/JSD) do not collide.
                _targets = {**(_sdd_targets or {}),
                            **(_benchmark_targets_for_dataset(args.dataset) or {})} or None
                _fig = enrich_outputs_with_figures(
                    output_dir, gt_col=_gt_col, targets=_targets, run_vlm=True,
                    report=_rep["report"],
                    delivered_domain_col=getattr(report, "delivered_domain_col", None))
                _benchmark_metrics = _fig.get("benchmark_metrics", []) or []
                print(f"  [Core8] figures: overviews={len(_fig.get('overviews') or [])} "
                      f"qc={len(_fig.get('qc') or [])} svg={len(_fig.get('svg') or [])} "
                      f"sdd={len(_fig.get('sdd') or [])}; embedded main={_fig.get('embedded', 0)} "
                      f"sub={_fig.get('sub_embedded', 0)} vlm={_fig.get('vlm', 0)}")
                if _benchmark_metrics:
                    print(f"  [Core8] SDD metric vs paper target: {_benchmark_metrics}")
            except Exception as _fe:
                import traceback as _tb_fe
                print(f"  [Core8] figure enrichment skipped: {type(_fe).__name__}: {_fe}\n"
                      f"{_tb_fe.format_exc()}")
            # Final report write with the SDD benchmark metric (+ literature refs)
            # so both land in analysis_report.{md,json} and the predicted visual.
            if _benchmark_metrics or _refs:
                try:
                    _rep = write_core8_report(
                        report, output_dir, references=_refs,
                        benchmark_metrics=_benchmark_metrics)
                except Exception as _re2:
                    print(f"  [Core8] final report rewrite skipped: {type(_re2).__name__}: {_re2}")
            if getattr(args, "predict_visual", False):
                from spatial_explorer.agent_runtime.core8_visualization import Cartographer
                _viz = Cartographer().visualize(
                    _rep["report"], output_dir, tissue=_resolve_tissue_type(ds))
                if _viz.get("status") == "ok":
                    print(f"  [Core8] Cartographer: {_viz.get('n_panels', 1)} predicted "
                          f"visualization panel(s) (AI illustrative, NOT measured data) -> "
                          f"{output_dir}/predicted_visualizations/")
                else:
                    print(f"  [Core8] predicted visualization skipped: {_viz.get('error')}")
        except Exception as _e:  # report + visual are additive; never block the run
            print(f"  [Core8] confidence report/visual skipped: {type(_e).__name__}: {_e}")
    else:
        report = orchestrator.run(
            user_goal=args.user_goal,
            adata_summary=adata_summary,
            tissue_type=_resolve_tissue_type(ds),
            max_steps=args.max_steps,
            direct_mode=args.direct_mode,
            scout_report=scout_report,  # Task 3.5-b-1: pipeline plumbing
            morphology_summary=morphology_summary,  # Task 4.4-c: morphology plumbing
            platform_context=platform_context,  # Phase 6: DataAnalystAgent output
            tool_selection_contract=tool_selection_contract,
            max_rounds=args.max_debate_rounds,
        )
    elapsed = time.time() - t0
    print(f"\n  Pipeline completed in {elapsed:.1f}s")
    print(f"  Steps: {report.completed_steps}/{report.total_steps} completed")
    print(f"  Notebook: {report.notebook_path or '(not saved)'}")

    # ── 4. Post-run accuracy verification ───────────────────────
    print("\n[4/4] Accuracy verification...")

    accuracy_results = _find_accuracy(h5ad_path, output_dir, gt_col,
                                       original_cols=original_cols)
    agent_produced_domains = len(accuracy_results) > 0

    if agent_produced_domains:
        print(f"  Found {len(accuracy_results)} agent-created domain column(s):")
        for ar in accuracy_results:
            flag = " *** LOW" if ar["ari"] < 0.2 else ""
            pas_text = f", PAS={ar['pas']}" if "pas" in ar else ""
            print(f"    {ar['column']} ({ar['n_domains']} domains): "
                  f"ARI={ar['ari']}, NMI={ar['nmi']}{pas_text}{flag}")

    # Write accuracy section to notebook
    if report.notebook_path:
        try:
            import nbformat
            with open(report.notebook_path, encoding="utf-8") as _f:
                nb_obj = nbformat.read(_f, as_version=4)

            if agent_produced_domains:
                # Validation cell that LEADS with the blind (GT-free) signals and demotes ARI/NMI to
                # an explicit benchmark audit — the framing that holds up on unknown-label data.
                from spatial_explorer.agent_runtime.core8_figures import _blind_validation_md
                md_text = _blind_validation_md(accuracy_results)
            else:
                # Check if agent made columns but no ground truth
                agent_cols = _scan_agent_columns(
                    h5ad_path, output_dir, original_cols)
                if agent_cols and not gt_col:
                    # No ground truth (the normal case for real data) — frame the blind validation
                    # as primary instead of just "ARI/NMI cannot be computed".
                    from spatial_explorer.agent_runtime.core8_figures import _blind_validation_no_gt_md
                    md_text = _blind_validation_no_gt_md(agent_cols)
                else:
                    md_text = (
                        "## Accuracy Validation\n\n"
                        "No agent-created spatial domain columns were found "
                        "in the saved h5ad files.\n\n"
                        "Pre-existing columns (`cluster`, `leiden`, etc.) "
                        "were excluded from evaluation.\n\n"
                        "**Action required:** Ensure the spatial domain "
                        "detection step saves results to a NEW "
                        "`adata.obs` column "
                        "(e.g., `stagate_domains`, `banksy_labels`)."
                    )
            nb_obj.cells.append(nbformat.v4.new_markdown_cell(source=md_text))
            with open(report.notebook_path, "w", encoding="utf-8") as _f:
                nbformat.write(nb_obj, _f)
            print(f"  Accuracy section appended to notebook")
        except Exception as e:
            print(f"  Could not append accuracy to notebook: {e}")

    # ── Save results ────────────────────────────────────────────
    result = {
        "metadata": {
            "dataset": args.dataset,
            "user_goal": args.user_goal,
            "model": os.environ.get("ANTHROPIC_MODEL"),
            "output_dir": output_dir,
            "elapsed_seconds": round(elapsed, 1),
            "timestamp": datetime.datetime.now().isoformat(),
        },
        "report": report.to_dict(),
        "accuracy": {
            "agent_produced_domains": agent_produced_domains,
            "ground_truth_col": gt_col,
            "results": accuracy_results,
            "ari": accuracy_results[0]["ari"] if accuracy_results else None,
            "nmi": accuracy_results[0]["nmi"] if accuracy_results else None,
        },
    }
    result_path = os.path.join(output_dir, "result.json")
    _attach_core8_evidence_summary(result, output_dir=output_dir)
    _attach_result_arbitration(result, source_result_path=result_path)
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, default=str)
    print(f"\n  Results saved: {result_path}")

    # Column persistence audit summary (Task 2.5-A)
    audit = result.get("report", {}).get("column_persistence_audit", {})
    warnings = audit.get("warnings", [])
    if warnings:
        print(f"\n  [ColumnAudit] {len(warnings)} persistence warning(s):")
        for w in warnings[:5]:
            # Different warning kinds carry different payload keys
            # (domain_columns_removed: 'columns'; nclusters_drift:
            # 'produced_col'/'observed_n'/'expected_n'). Format a
            # detail string based on whatever keys are present.
            if "columns" in w:
                detail = str(w["columns"])
            elif "produced_col" in w:
                detail = (
                    f"{w.get('produced_col', '?')} "
                    f"n={w.get('observed_n', '?')} vs "
                    f"expected={w.get('expected_n', '?')}"
                )
            else:
                detail = ", ".join(
                    f"{k}={v}" for k, v in w.items()
                    if k not in ("step_idx", "step_name", "kind")
                )
            print(f"    Step {w['step_idx']} ({w['step_name']}): "
                  f"{w['kind']} — {detail}")
        if len(warnings) > 5:
            print(f"    ... and {len(warnings) - 5} more (see result.json)")
    elif audit.get("diffs"):
        total_added = sum(d["n_added"] for d in audit["diffs"])
        total_removed = sum(d["n_removed"] for d in audit["diffs"])
        print(
            f"  [ColumnAudit] OK — {len(audit['diffs'])} step(s), "
            f"+{total_added} / -{total_removed} obs columns (cumulative diffs)"
        )

    # Print summary
    print(f"\n{'='*70}")
    print(report.summary())
    print(f"{'='*70}")

    return report.success_rate >= 0.5


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
