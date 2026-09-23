"""DataAnalystAgent: LLM-driven data validation and repair agent.

The 7th agent in the SpatialExplorer pipeline. Runs AFTER data loading
and BEFORE DataScout. Uses LLM + Jupyter kernel to inspect, validate,
and fix loaded AnnData objects for non-Visium platforms.

Trigger: Any error in data loading or validation → Agent intervenes.
Never-raise contract: returns (adata, PlatformContext) on success,
or (original_adata, degraded_context) on failure.

Flow:
  1. quick_validate(adata) → passed? → return immediately
  2. Phase 1 (Inspect): LLM generates inspection code → kernel executes
  3. Phase 3 (Fix): LLM generates fix code → kernel executes → re-validate
  4. Success → archive variant → return (fixed_adata, context)
  5. Failure → return (original_adata, degraded_context)
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import anndata as ad

from spatial_explorer.data_io.platform_context import PlatformContext
from spatial_explorer.data_io.quick_validate import quick_validate, ValidationResult
from spatial_explorer.data_io.knowledge import KnowledgeBase


_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
_MAX_FIX_ATTEMPTS = 3

_SYSTEM_PROMPT = (
    "You are a spatial transcriptomics data loading expert. "
    "All output MUST be in English. "
    "Write Python code that will be executed directly in a Jupyter kernel. "
    "Output ONLY the Python code. No markdown fences, no explanations, "
    "no commentary. Just the raw Python code."
)


class DataAnalystAgent:
    """LLM-driven data analyst for inspecting, validating, and fixing spatial data.

    Only activated for non-Visium platforms (Visium is already stable).
    Uses IdeaExecutor's Jupyter kernel for code execution.

    Usage::

        agent = DataAnalystAgent(
            h5ad_path="/path/to/adata_cache.h5ad",
            output_dir="/path/to/outputs/run_xxx",
            platform="xenium",
            data_path=Path("data/datasets/xenium/breast_cancer_idc"),
        )
        adata, context = agent.run(adata, ground_truth_col="Cell_class")
    """

    def __init__(
        self,
        h5ad_path: str,
        output_dir: str,
        platform: str,
        data_path: Path | str | None = None,
        knowledge_base: KnowledgeBase | None = None,
        max_fix_attempts: int = _MAX_FIX_ATTEMPTS,
    ):
        self._h5ad_path = h5ad_path
        self._output_dir = output_dir
        self._platform = platform
        self._data_path = Path(data_path) if data_path else None
        self._kb = knowledge_base or KnowledgeBase()
        self._max_fix_attempts = max_fix_attempts
        self._agent_invoked = False
        self._fix_code_history: list[dict] = []

    def run(
        self,
        adata: "ad.AnnData",
        ground_truth_col: str | None = None,
    ) -> tuple["ad.AnnData", PlatformContext]:
        """Execute the full inspect → validate → fix pipeline.

        Never raises. Returns (adata, PlatformContext) where
        context.validation_status indicates outcome.
        """
        try:
            return self._run_impl(adata, ground_truth_col)
        except Exception as e:
            print(f"  [DataAnalystAgent] FAILED: {type(e).__name__}: {e}")
            return adata, PlatformContext.empty(self._platform)

    _COORD_COLUMN_PAIRS = (
        ("x", "y"), ("X", "Y"), ("imagecol", "imagerow"), ("array_col", "array_row"),
        ("col", "row"), ("Centroid_X", "Centroid_Y"), ("center_x", "center_y"),
        ("x_centroid", "y_centroid"), ("spatial_x", "spatial_y"),
    )
    _COORD_FILE_HINTS = ("tissue_positions", "position", "coordinate", "coord", "location",
                         "centroid", "spatial")

    @staticmethod
    def _only_missing_spatial(issues: list[str]) -> bool:
        return bool(issues) and all(str(i).startswith("MISSING_SPATIAL") for i in issues)

    def _has_coordinate_source(self, adata: "ad.AnnData") -> bool:
        """Is there anything real to rebuild obsm['spatial'] from?"""
        cols = {str(c) for c in adata.obs.columns}
        if any(a in cols and b in cols for a, b in self._COORD_COLUMN_PAIRS):
            return True
        if any(k in adata.obsm for k in ("X_spatial", "spatial_coords", "coords", "spatial3d")):
            return True
        data_path = self._data_path
        if data_path is not None and data_path.is_dir():
            # Two levels, like KnowledgeBase._list_files: a dataset folder, not a tree walk.
            for f in list(data_path.glob("*")) + list(data_path.glob("*/*")):
                name = f.name.lower()
                if f.is_file() and f.suffix.lower() in {".csv", ".tsv", ".txt", ".parquet", ".gz"} and any(
                    h in name for h in self._COORD_FILE_HINTS
                ):
                    return True
        return False

    def _run_impl(
        self, adata: "ad.AnnData", ground_truth_col: str | None
    ) -> tuple["ad.AnnData", PlatformContext]:
        """Internal implementation (may raise)."""
        import scanpy as sc

        # Phase 0: Quick validate
        result = quick_validate(adata, self._platform)

        if result.passed:
            print(f"  [DataAnalystAgent] Validation PASSED — no intervention needed")
            if result.warnings:
                for w in result.warnings:
                    print(f"    WARNING: {w}")
            ctx = PlatformContext.from_adata(
                adata, self._platform, ground_truth_col, validation_status="passed"
            )
            return adata, ctx

        # Validation failed — Agent intervenes
        self._agent_invoked = True
        print(f"  [DataAnalystAgent] Validation FAILED — {len(result.issues)} issue(s):")
        for issue in result.issues:
            print(f"    - {issue}")

        # Missing coordinates with nothing to recover them from (e.g. SpatialBenchmarking's
        # simulated spots) cannot be "fixed": the only fix available is to invent them,
        # which fabricates data. Report it and let the function gating block what needs space.
        if self._only_missing_spatial(result.issues) and not self._has_coordinate_source(adata):
            print("  [DataAnalystAgent] Non-spatial input: no coordinate source in obs, obsm or the "
                  "dataset files -- not attempting a fix (inventing coordinates would fabricate data); "
                  "functions that need coordinates must be gated")
            ctx = PlatformContext.from_adata(
                adata, self._platform, ground_truth_col, validation_status="failed"
            )
            return adata, ctx

        # Phase 1: Inspect (get detailed diagnostics)
        inspection_output = self._phase_inspect(adata)

        # Phase 2: Fix loop
        fixes_applied = []
        for attempt in range(1, self._max_fix_attempts + 1):
            print(f"  [DataAnalystAgent] Fix attempt {attempt}/{self._max_fix_attempts}...")
            fix_description = self._phase_fix(result, inspection_output, attempt)

            if fix_description is None:
                print(f"  [DataAnalystAgent] Fix code generation failed")
                continue

            fixes_applied.append(fix_description)

            # Re-read adata from disk (fix code writes to ADATA_PATH)
            try:
                adata_fixed = sc.read_h5ad(self._h5ad_path)
            except Exception as e:
                print(f"  [DataAnalystAgent] Cannot read fixed h5ad: {e}")
                continue

            # Re-validate
            result = quick_validate(adata_fixed, self._platform)
            if result.passed:
                print(f"  [DataAnalystAgent] Fix SUCCEEDED on attempt {attempt}")
                self._archive_fix(fixes_applied)
                ctx = PlatformContext.from_adata(
                    adata_fixed, self._platform, ground_truth_col,
                    validation_status="fixed", fixes_applied=fixes_applied,
                )
                return adata_fixed, ctx
            else:
                print(f"  [DataAnalystAgent] Still has issues: {result.issues[:2]}")

        # All fix attempts exhausted
        print(f"  [DataAnalystAgent] All {self._max_fix_attempts} fix attempts failed")
        ctx = PlatformContext.from_adata(
            adata, self._platform, ground_truth_col,
            validation_status="failed", fixes_applied=fixes_applied,
        )
        return adata, ctx

    # ─── Phase 1: Inspect ─────────────────────────────────────────

    def _phase_inspect(self, adata: "ad.AnnData") -> str:
        """Generate and execute inspection code. Returns stdout output."""
        from spatial_explorer.agents.llm_utils import llm_call

        # Build context
        kb_context = self._kb.build_agent_context(
            self._platform, self._data_path
        )

        # Load prompt template
        template = self._load_prompt("data_analyst_inspect.txt")
        if template is None:
            return "(inspect prompt not available)"

        prompt = template.format(
            platform=self._platform,
            platform_spec=(kb_context["spec"] or "")[:2000],
            n_obs=adata.n_obs,
            n_vars=adata.n_vars,
            obsm_keys=str(list(adata.obsm.keys())),
            obs_columns=str(list(adata.obs.columns)[:20]),
            obs_dtypes=str({c: str(adata.obs[c].dtype) for c in list(adata.obs.columns)[:10]}),
            uns_keys=str(list(adata.uns.keys())[:10]),
            x_type=str(type(adata.X).__name__),
            validation_issues="\n".join(
                quick_validate(adata, self._platform).issues
            ),
            file_list="\n".join(kb_context.get("file_list", [])[:10]),
            file_previews="\n".join(
                f"{k}:\n{v[:200]}"
                for k, v in list(kb_context.get("file_previews", {}).items())[:5]
            ),
        )

        # LLM generates inspection code
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        code = llm_call(messages, max_tokens=4000, temperature=0)
        code = _strip_code_fences(code)

        # Execute in kernel
        output = self._execute_code(code, "inspect")
        return output or "(no inspection output)"

    # ─── Phase 2: Fix ─────────────────────────────────────────────

    def _phase_fix(
        self, validation_result: ValidationResult, inspection_output: str, attempt: int
    ) -> str | None:
        """Generate and execute fix code. Returns fix description or None."""
        from spatial_explorer.agents.llm_utils import llm_call

        kb_context = self._kb.build_agent_context(
            self._platform, self._data_path
        )

        # On last attempt, use scratch prompt (full reload)
        if attempt == self._max_fix_attempts:
            return self._phase_scratch(kb_context)

        # Load fix prompt
        template = self._load_prompt("data_analyst_fix.txt")
        if template is None:
            return None

        # Format previous attempts
        prev_attempts_str = ""
        if self._fix_code_history:
            prev_attempts_str = "\n\n".join(
                f"Attempt {h['attempt']}:\nCode: {h['code'][:500]}\nError: {h.get('error', 'unknown')}"
                for h in self._fix_code_history[-2:]
            )

        prompt = template.format(
            platform=self._platform,
            platform_spec=(kb_context["spec"] or "")[:2000],
            loading_template=(kb_context["template"] or "")[:3000],
            variants="\n---\n".join(kb_context.get("variants", [])[:2]) or "(none)",
            issues="\n".join(validation_result.issues),
            inspection_report=inspection_output[:2000],
            file_list="\n".join(kb_context.get("file_list", [])[:10]),
            file_previews="\n".join(
                f"{k}:\n{v[:200]}"
                for k, v in list(kb_context.get("file_previews", {}).items())[:5]
            ),
            previous_attempts=prev_attempts_str or "(none)",
        )

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        code = llm_call(messages, max_tokens=6000, temperature=0)
        code = _strip_code_fences(code)

        # Execute
        output = self._execute_code(code, "fix")

        # Record attempt
        self._fix_code_history.append({
            "attempt": attempt,
            "code": code[:1000],
            "output": (output or "")[:500],
            "error": "" if output and "FIX_COMPLETE" in output else (output or "")[:200],
        })

        if output and "FIX_COMPLETE" in output:
            # Extract fix description
            fix_lines = [l for l in output.split("\n") if "FIX_APPLIED:" in l]
            return "; ".join(l.replace("FIX_APPLIED:", "").strip() for l in fix_lines) or "fix applied"
        return None

    # ─── Phase 3: Scratch (last resort) ───────────────────────────

    def _phase_scratch(self, kb_context: dict) -> str | None:
        """Last attempt: reload from scratch using scratch prompt."""
        from spatial_explorer.agents.llm_utils import llm_call

        template = self._load_prompt("data_analyst_scratch.txt")
        if template is None:
            return None

        error_history = "\n\n".join(
            f"Attempt {h['attempt']}: {h.get('error', 'unknown')}"
            for h in self._fix_code_history
        ) or "(no previous attempts)"

        prompt = template.format(
            platform=self._platform,
            platform_spec=(kb_context["spec"] or "")[:2000],
            loading_template=(kb_context["template"] or "")[:3000],
            data_path=str(self._data_path or ""),
            file_list="\n".join(kb_context.get("file_list", [])[:15]),
            file_previews="\n".join(
                f"{k}:\n{v[:300]}"
                for k, v in list(kb_context.get("file_previews", {}).items())[:5]
            ),
            error_history=error_history,
        )

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        code = llm_call(messages, max_tokens=8000, temperature=0)
        code = _strip_code_fences(code)

        output = self._execute_code(code, "scratch")

        self._fix_code_history.append({
            "attempt": self._max_fix_attempts,
            "code": code[:1000],
            "output": (output or "")[:500],
            "error": "" if output and "LOAD_COMPLETE" in output else (output or "")[:200],
        })

        if output and "LOAD_COMPLETE" in output:
            return "reloaded from scratch"
        return None

    # ─── Kernel execution ─────────────────────────────────────────

    def _execute_code(self, code: str, phase: str) -> str | None:
        """Execute code in a Jupyter kernel. Returns stdout or None on failure."""
        try:
            import nbformat as nbf
            from cellvoyager.execution.legacy import IdeaExecutor

            # Create lightweight executor (only need kernel methods)
            model_name = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
            executor = IdeaExecutor(
                hypothesis_generator=None,
                client=None,
                model_name=model_name,
                prompt_dir=str(_PROMPTS_DIR),
                coding_guidelines="",
                coding_system_prompt="",
                adata_summary="",
                paper_summary="",
                logger=None,
                h5ad_path=self._h5ad_path,
                output_dir=self._output_dir,
                analysis_name=f"data_analyst_{phase}",
                max_iterations=1,
                max_fix_attempts=1,
                use_self_critique=False,
                use_VLM=False,
                use_documentation=False,
            )

            if not executor.start_persistent_kernel():
                print(f"  [DataAnalystAgent] Failed to start kernel for {phase}")
                return None

            try:
                nb = executor.create_initial_notebook(f"DataAnalyst {phase}")
                success, error_msg, nb = executor.run_last_cell(nb)
                if not success:
                    print(f"  [DataAnalystAgent] Setup cell failed: {error_msg}")
                    return None

                # Inject DATA_PATH and ADATA_PATH variables
                setup_vars = (
                    f"DATA_PATH = r'{self._data_path or ''}'\n"
                    f"ADATA_PATH = r'{self._h5ad_path}'\n"
                )
                nb.cells.append(nbf.v4.new_code_cell(setup_vars))
                executor.run_last_cell(nb)

                # Execute the generated code
                nb.cells.append(nbf.v4.new_code_cell(code))
                success, error_msg, nb = executor.run_last_cell(nb)

                if not success:
                    print(f"  [DataAnalystAgent] {phase} code failed: {str(error_msg)[:150]}")

                # Extract output
                return self._extract_output(nb)

            finally:
                executor.stop_persistent_kernel()

        except Exception as e:
            print(f"  [DataAnalystAgent] Kernel execution error: {type(e).__name__}: {e}")
            return None

    # ─── Archival ─────────────────────────────────────────────────

    def _archive_fix(self, fixes_applied: list[str]) -> None:
        """Archive the successful fix code as a variant."""
        if not self._fix_code_history:
            return
        last_success = self._fix_code_history[-1]
        code = last_success.get("code", "")
        if not code or len(code) < 20:
            return
        description = "; ".join(fixes_applied)[:80] or "data fix"
        error_context = self._fix_code_history[0].get("error", "")[:200] if self._fix_code_history else ""

        result = self._kb.archive_variant(
            platform=self._platform,
            code=code,
            description=description,
            error_context=error_context,
        )
        if result:
            print(f"  [DataAnalystAgent] Solution archived: {result}")

    # ─── Helpers ──────────────────────────────────────────────────

    @staticmethod
    def _load_prompt(filename: str) -> str | None:
        """Load a prompt template from the prompts directory."""
        path = _PROMPTS_DIR / filename
        if path.exists():
            return path.read_text(encoding="utf-8")
        return None

    @staticmethod
    def _extract_output(nb) -> str:
        """Extract text outputs from notebook cells (skip setup cells)."""
        parts = []
        for cell in nb.cells[2:]:  # Skip title + setup
            if getattr(cell, "cell_type", None) != "code":
                continue
            for output in getattr(cell, "outputs", []):
                otype = getattr(output, "output_type", "")
                if otype == "stream":
                    parts.append(getattr(output, "text", ""))
                elif otype == "execute_result":
                    data = getattr(output, "data", {})
                    if isinstance(data, dict):
                        parts.append(str(data.get("text/plain", "")))
                elif otype == "error":
                    ename = getattr(output, "ename", "")
                    evalue = getattr(output, "evalue", "")
                    parts.append(f"ERROR: {ename}: {evalue}")
        return "\n".join(parts)


def _strip_code_fences(text: str) -> str:
    """Remove markdown code fences from LLM output."""
    if not text:
        return ""
    text = re.sub(r"```(?:python)?\s*\n?", "", text).strip()
    if text.endswith("```"):
        text = text[:-3].strip()
    text = re.sub(r"^\s*python\s*\n", "", text, count=1)
    return text
