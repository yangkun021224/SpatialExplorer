#!/usr/bin/env python3
"""Real end-to-end test for Orchestrator pipeline.

Uses squidpy mouse brain Visium data, real LLM API calls, real Jupyter
kernel execution.  Verifies 10 items:
  1. Plan generated (>= 3 steps)
  2. Debate approved (score >= 8)
  3. At least 1 step executed real code
  4. Jupyter kernel produced output (non-empty findings)
  5. At least 1 figure generated
  6. InterpreterAgent interpretation non-empty
  7. Notebook file created
  8. Notebook >= 20 cells
  9. Notebook contains base64 image (proof of real code execution)
  10. Accuracy computed (ARI/NMI if domain columns found)

Run:
  PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH="src;vendored" python -u tests/test_orchestrator_real.py
  PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH="src;vendored" python -u tests/test_orchestrator_real.py --max-steps 4 --fast-mode
"""
import argparse
import datetime
import json
import glob
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for p in [os.path.join(PROJECT_ROOT, "src"), os.path.join(PROJECT_ROOT, "vendored")]:
    if p not in sys.path:
        sys.path.insert(0, p)

# Load env
_env_local = os.path.join(PROJECT_ROOT, ".env.local")
if os.path.exists(_env_local):
    with open(_env_local) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ[_k.strip()] = _v.strip()
os.environ.setdefault("ANTHROPIC_MODEL", "claude-sonnet-4-6")

AVAILABLE_PACKAGES = "scanpy, anndata, matplotlib, numpy, seaborn, pandas, scipy, squidpy"
RESULTS_DIR = os.path.join(PROJECT_ROOT, "tests", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)


def load_mouse_brain():
    """Load mouse brain data and cache as h5ad."""
    import scanpy as sc
    import squidpy as sq

    cache = os.path.join(PROJECT_ROOT, "data", "datasets", "mouse_brain_squidpy.h5ad")
    if os.path.exists(cache):
        print("  Loading cached mouse brain data...")
        adata = sc.read_h5ad(cache)
    else:
        print("  Downloading squidpy.datasets.visium_hne_adata()...")
        adata = sq.datasets.visium_hne_adata()
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        adata.write_h5ad(cache)
        print(f"  Cached: {cache}")

    print(f"  {adata.n_obs} spots x {adata.n_vars} genes")
    print(f"  Clusters: {adata.obs['cluster'].cat.categories.tolist()}")
    return cache, adata


def build_adata_summary(adata) -> str:
    """Build text summary for LLM context."""
    lines = [
        "10x Visium spatial transcriptomics, adult mouse brain.",
        f"Shape: {adata.n_obs} spots x {adata.n_vars} genes.",
        f"obs columns: {list(adata.obs.columns)}",
    ]
    for c in adata.obs.columns:
        if hasattr(adata.obs[c], "cat"):
            cats = adata.obs[c].cat.categories.tolist()
            lines.append(f"  {c}: {len(cats)} categories — {cats[:8]}")
    if "spatial" in adata.obsm:
        lines.append(f"Spatial: obsm['spatial'] shape {adata.obsm['spatial'].shape}")
    return "\n".join(lines)


def build_agents(h5ad_path, adata_summary, output_dir, max_iterations=3,
                 max_fix_attempts=5):
    """Build all CellVoyager + SpatialExplorer components."""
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

    prompt_dir = os.path.join(PROJECT_ROOT, "src", "spatial_explorer", "prompts")
    model_name = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    analyses_overview = open(os.path.join(prompt_dir, "DeepResearch_Analyses.txt")).read()
    coding_guidelines_template = open(
        os.path.join(prompt_dir, "coding_guidelines.txt")
    ).read()
    coding_system_prompt = open(
        os.path.join(prompt_dir, "coding_system_prompt.txt")
    ).read().format(max_iterations=max_iterations)
    coding_guidelines = coding_guidelines_template.format(
        name="mouse_brain",
        adata_path=h5ad_path,
        available_packages=AVAILABLE_PACKAGES,
        analyses_overview=analyses_overview,
    )

    paper_summary = (
        "10x Visium spatial transcriptomics of adult mouse brain. "
        "Contains cortex, hippocampus, thalamus, hypothalamus, and fiber tracts. "
        "15 manually annotated clusters. Paired H&E histology."
    )

    logger = Logger("orchestrator_test", log_dir=os.path.join(PROJECT_ROOT, "logs"))

    hg = HypothesisGenerator(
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
    )

    executor = IdeaExecutor(
        hypothesis_generator=hg,
        client=None,
        model_name=model_name,
        prompt_dir=prompt_dir,
        coding_guidelines=coding_guidelines,
        coding_system_prompt=coding_system_prompt,
        adata_summary=adata_summary,
        paper_summary=paper_summary,
        logger=logger,
        h5ad_path=h5ad_path,
        output_dir=output_dir,
        analysis_name="mouse_brain",
        max_iterations=max_iterations,
        max_fix_attempts=max_fix_attempts,
        use_self_critique=True,
        use_VLM=True,
        use_documentation=True,
    )

    sm = SkillManager()
    ts = ToolSelector()
    planner = PlannerAgent(sm, ts)
    analyst = AnalystAgent(hg, executor, ts)
    interpreter = InterpreterAgent()
    validator = KnowledgeValidator()
    orchestrator = Orchestrator(planner, analyst, interpreter, validator)

    return orchestrator


# ── Column classification helpers (mirrors run_agent.py) ─────────────────────

_EXCLUDED_COLS: frozenset[str] = frozenset({
    "cluster", "leiden", "louvain", "spatial_leiden",
    "in_tissue", "array_row", "array_col", "barcode",
    "n_counts", "n_genes", "total_counts", "log1p_total_counts",
    "n_genes_by_counts", "log1p_n_genes_by_counts",
    "pct_counts_mt", "pct_counts_in_tissue",
    "sample", "batch", "condition",
})
_EXCLUDED_PATTERNS = ("gt_", "_gt", "ground_truth", "manual", "annotation",
                       "louvain", "broad_type", "celltype")
_AGENT_PATTERNS = (
    "spagcn", "stagate", "banksy", "bayesspace", "graphst",
    "agent", "domain", "niche", "spatial_cluster", "spatial_domain",
    "region", "leiden_spatial", "spatial_leiden", "mender", "prost",
)


def _is_agent_column(col: str, n_cats: int, original_cols: set | None) -> bool:
    col_lower = col.lower()
    if col in _EXCLUDED_COLS:
        return False
    if not (3 <= n_cats <= 30):
        return False
    if original_cols is not None:
        if col in original_cols:
            return False
        return any(p in col_lower for p in _AGENT_PATTERNS)
    if any(p in col_lower for p in _EXCLUDED_PATTERNS):
        return False
    return any(p in col_lower for p in _AGENT_PATTERNS)


def _find_accuracy(h5ad_path, output_dir, ground_truth_col="cluster",
                   original_cols=None):
    """Scan for AGENT-CREATED domain columns and compute ARI/NMI.

    Excludes all pre-existing columns (cluster, leiden, QC cols, etc.).
    Returns [] if agent did not produce new spatial domain columns —
    accuracy_computed check will FAIL, which is the CORRECT behaviour.
    Results are sorted by ARI descending.
    """
    import scanpy as sc
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

    h5ad_files = [h5ad_path]
    for f in glob.glob(os.path.join(output_dir, "**/*.h5ad"), recursive=True):
        if f not in h5ad_files:
            h5ad_files.append(f)

    results = []
    for path in h5ad_files:
        try:
            adata = sc.read_h5ad(path)
            if ground_truth_col not in adata.obs.columns:
                continue
            gt = adata.obs[ground_truth_col].astype(str)
            for col in adata.obs.columns:
                if col == ground_truth_col:
                    continue
                if not hasattr(adata.obs[col], "cat"):
                    continue
                n_cats = len(adata.obs[col].cat.categories)
                if not _is_agent_column(col, n_cats, original_cols):
                    continue
                ari = adjusted_rand_score(gt, adata.obs[col].astype(str))
                nmi = normalized_mutual_info_score(gt, adata.obs[col].astype(str))
                results.append({
                    "source": os.path.basename(path),
                    "column": col,
                    "n_domains": n_cats,
                    "ari": round(ari, 4),
                    "nmi": round(nmi, 4),
                })
        except Exception:
            continue

    results.sort(key=lambda x: x["ari"], reverse=True)
    return results


def main():
    parser = argparse.ArgumentParser(description="Orchestrator real e2e test")
    parser.add_argument("--max-steps", type=int, default=4,
                        help="Max analysis steps (default 4)")
    parser.add_argument("--fast-mode", action="store_true",
                        help="Reduce max_fix_attempts from 5 to 3")
    parser.add_argument("--max-iterations", type=int, default=3)
    parser.add_argument("--direct-mode", action="store_true",
                        help="Bypass HypothesisGenerator; generate code directly from plan")
    args = parser.parse_args()

    print("=" * 70)
    print("  ORCHESTRATOR REAL END-TO-END TEST")
    print(f"  Model:      {os.environ.get('ANTHROPIC_MODEL')}")
    print(f"  API:        {os.environ.get('ANTHROPIC_BASE_URL')}")
    print(f"  Max steps:  {args.max_steps}")
    print(f"  Fast mode:  {args.fast_mode}")
    print(f"  Direct mode:{args.direct_mode}")
    print(f"  Started:    {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    t0 = time.time()

    # ── Load data ───────────────────────────────────────────────
    print("\n[1] Loading mouse brain data...")
    h5ad_path, adata = load_mouse_brain()
    adata_summary = build_adata_summary(adata)
    original_cols: set = set(adata.obs.columns)  # snapshot before the run

    # ── Build agents ────────────────────────────────────────────
    ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = os.path.join(PROJECT_ROOT, "outputs", f"mouse_brain_test_{ts_str}")
    for subdir in ["figures", "sub_notebooks", "data", "csv"]:
        os.makedirs(os.path.join(output_dir, subdir), exist_ok=True)

    # Cache adata as .h5ad so setup cell always uses sc.read_h5ad()
    cached_h5ad = os.path.join(output_dir, "data", "adata_cache.h5ad")
    adata.write_h5ad(cached_h5ad)
    print(f"  Cached adata to: {cached_h5ad}")
    h5ad_path = cached_h5ad

    print("\n[2] Building agents...")
    orchestrator = build_agents(
        h5ad_path, adata_summary, output_dir,
        max_iterations=args.max_iterations,
        max_fix_attempts=4 if args.fast_mode else 5,
    )

    # ── Run Orchestrator ────────────────────────────────────────
    print("\n[3] Running Orchestrator.run()...")
    user_goal = (
        "Analyze spatial domain structure, cell type composition, "
        "and key spatially variable genes in this mouse brain Visium dataset"
    )
    report = orchestrator.run(
        user_goal=user_goal,
        adata_summary=adata_summary,
        tissue_type="brain",
        max_steps=args.max_steps,
        direct_mode=args.direct_mode,
    )

    elapsed = time.time() - t0

    # ── Verification ────────────────────────────────────────────
    print(f"\n{'='*70}")
    print("  VERIFICATION")
    print(f"{'='*70}")

    checks = {}

    # 1. Plan generated (>= 3 steps)
    n_steps = report.total_steps
    checks["plan_generated"] = n_steps >= 3
    print(f"  [{'PASS' if checks['plan_generated'] else 'FAIL'}] "
          f"Plan generated: {n_steps} steps (need >= 3)")

    # 2. Debate approved (at least one round with score >= 8)
    debate_approved = False
    for dr in report.debate_history:
        if dr.verdict == "approved":
            debate_approved = True
            break
    checks["debate_approved"] = debate_approved
    print(f"  [{'PASS' if debate_approved else 'FAIL'}] "
          f"Debate approved: {len(report.debate_history)} round(s)")

    # 3. At least 1 step executed real code
    completed = [sr for sr in report.step_results if sr.status == "completed"]
    checks["step_executed"] = len(completed) >= 1
    print(f"  [{'PASS' if checks['step_executed'] else 'FAIL'}] "
          f"Steps completed: {len(completed)}/{n_steps}")

    # 4. Jupyter kernel produced non-empty findings
    has_findings = any(sr.findings and len(sr.findings) > 50 for sr in completed)
    checks["kernel_output"] = has_findings
    print(f"  [{'PASS' if has_findings else 'FAIL'}] "
          f"Kernel produced findings")

    # 5. At least 1 figure generated (check output dir for images)
    image_files = []
    for root, dirs, files in os.walk(output_dir):
        for f in files:
            if f.endswith((".png", ".jpg", ".pdf", ".svg")):
                image_files.append(os.path.join(root, f))
    # Also scan sub-notebooks for inline images
    for root, dirs, files in os.walk(output_dir):
        for nb_file in [f for f in files if f.endswith(".ipynb")]:
            try:
                with open(os.path.join(root, nb_file), encoding="utf-8") as f:
                    nb_data = json.load(f)
                for cell in nb_data.get("cells", []):
                    for out in cell.get("outputs", []):
                        if out.get("output_type") in ("display_data", "execute_result"):
                            if "image/png" in out.get("data", {}):
                                image_files.append(f"inline:{nb_file}")
                                break
            except Exception:
                pass
    checks["figure_generated"] = len(image_files) >= 1
    print(f"  [{'PASS' if checks['figure_generated'] else 'FAIL'}] "
          f"Figures: {len(image_files)} found")

    # 6. InterpreterAgent interpretation non-empty
    has_interp = any(
        sr.interpretation and len(sr.interpretation) > 20
        for sr in report.step_results
    )
    checks["interpretation"] = has_interp
    print(f"  [{'PASS' if has_interp else 'FAIL'}] "
          f"Interpretation non-empty")

    # 7. Notebook file created (Orchestrator's NotebookBuilder)
    nb_path = report.notebook_path
    has_notebook = bool(nb_path) and os.path.exists(nb_path)
    checks["notebook_created"] = has_notebook
    print(f"  [{'PASS' if has_notebook else 'FAIL'}] "
          f"Notebook: {nb_path or '(none)'}")

    # 8. Notebook >= 20 cells
    nb_cells = 0
    if has_notebook:
        try:
            with open(nb_path, encoding="utf-8") as f:
                nb_data = json.load(f)
            nb_cells = len(nb_data.get("cells", []))
        except Exception:
            pass
    checks["notebook_cells"] = nb_cells >= 20
    print(f"  [{'PASS' if checks['notebook_cells'] else 'FAIL'}] "
          f"Notebook cells: {nb_cells} (need >= 20)")

    # 9. Notebook contains base64 image (embedded from sub-notebooks)
    has_b64_img = False
    if has_notebook:
        try:
            with open(nb_path, encoding="utf-8") as f:
                content = f.read()
            has_b64_img = "data:image/png;base64," in content or "image/png" in content
        except Exception:
            pass
    checks["notebook_has_image"] = has_b64_img
    print(f"  [{'PASS' if has_b64_img else 'FAIL'}] "
          f"Notebook has base64 image")

    # 10. Accuracy computed (ARI/NMI) — FAIL is correct if agent skipped clustering
    print("\n  Computing ARI/NMI accuracy...")
    accuracy_results = _find_accuracy(h5ad_path, output_dir,
                                       original_cols=original_cols)
    agent_produced_domains = len(accuracy_results) > 0
    checks["accuracy_computed"] = agent_produced_domains

    if agent_produced_domains:
        for ar in accuracy_results:
            flag = " *** LOW" if ar["ari"] < 0.2 else ""
            print(f"    {ar['column']} ({ar['n_domains']} domains): "
                  f"ARI={ar['ari']}, NMI={ar['nmi']}{flag}")
    else:
        print("  WARNING: Agent did not produce new spatial domain columns.")
        print("  (cluster/leiden/louvain excluded — only agent-new columns counted)")
    print(f"  [{'PASS' if agent_produced_domains else 'FAIL'}] "
          f"Accuracy: {len(accuracy_results)} agent-created domain column(s) found")

    # Write accuracy section to notebook (always, even when empty)
    if has_notebook:
        try:
            import nbformat
            with open(nb_path, encoding="utf-8") as f:
                nb_obj = nbformat.read(f, as_version=4)

            if agent_produced_domains:
                rows = ["| Column | Domains | ARI | NMI | Status |",
                        "|--------|---------|-----|-----|--------|"]
                for ar in accuracy_results:
                    status = ("LOW" if ar["ari"] < 0.2
                              else ("OK" if ar["ari"] >= 0.3 else "FAIR"))
                    rows.append(f"| {ar['column']} | {ar['n_domains']} | "
                                f"{ar['ari']} | {ar['nmi']} | {status} |")
                md_text = ("## Accuracy Validation\n\n"
                           "Baseline expectation: ARI > 0.3, NMI > 0.4\n\n"
                           + "\n".join(rows))
            else:
                md_text = (
                    "## Accuracy Validation\n\n"
                    "⚠️ **Agent did not produce new spatial domain columns.**\n\n"
                    "ARI/NMI cannot be evaluated. "
                    "Pre-existing columns (`cluster`, `leiden`, etc.) were excluded.\n\n"
                    "**Action required:** Spatial domain detection step must save "
                    "results to a NEW `adata.obs` column "
                    "(e.g., `spagcn_domains`, `banksy_labels`, `leiden_spatial`)."
                )
            nb_obj.cells.append(nbformat.v4.new_markdown_cell(source=md_text))
            with open(nb_path, "w", encoding="utf-8") as f:
                nbformat.write(nb_obj, f)
            print("  Accuracy section appended to notebook")
        except Exception as e:
            print(f"  Could not append accuracy to notebook: {e}")

    # ── Summary ─────────────────────────────────────────────────
    n_pass = sum(1 for v in checks.values() if v)
    n_total = len(checks)

    result = {
        "metadata": {
            "date": datetime.datetime.now().isoformat(),
            "model": os.environ.get("ANTHROPIC_MODEL"),
            "elapsed_seconds": round(elapsed, 1),
            "output_dir": output_dir,
            "max_steps": args.max_steps,
            "fast_mode": args.fast_mode,
        },
        "report_summary": report.to_dict(),
        "verification": checks,
        "accuracy": {
            "agent_produced_domains": agent_produced_domains,
            "results": accuracy_results,
            "ari": accuracy_results[0]["ari"] if accuracy_results else None,
            "nmi": accuracy_results[0]["nmi"] if accuracy_results else None,
        },
        "pass_rate": f"{n_pass}/{n_total}",
    }
    result_path = os.path.join(output_dir, "result.json")
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, default=str)
    # Also save to tests/results/ for quick lookup
    result_path2 = os.path.join(RESULTS_DIR, "orchestrator_test_result.json")
    with open(result_path2, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, default=str)

    print(f"\n{'='*70}")
    print(f"  RESULTS: {n_pass}/{n_total} checks passed")
    print(f"  Elapsed: {elapsed:.1f}s")
    print(f"  Saved: {result_path}")
    print(f"{'='*70}")

    print("\n" + report.summary())

    return n_pass == n_total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
