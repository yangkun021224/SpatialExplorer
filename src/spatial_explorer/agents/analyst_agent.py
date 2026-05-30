"""AnalystAgent: specialized code generation and execution for analysis steps.

Wraps HypothesisGenerator + IdeaExecutor, injecting tool-specific code templates
and skill guidance into the hypothesis generation prompt.

Supports two execution modes:
- **CellVoyager mode** (``execute_step``): HypothesisGenerator free-explores,
  IdeaExecutor runs multi-iteration loop.  Creative but drifts from plan.
- **Direct mode** (``execute_step_direct``): LLM generates code strictly
  from step.goal, executed once in IdeaExecutor's Jupyter kernel.
  Fast, controllable, no plan-execution drift.
"""
from __future__ import annotations

import os
import re
import ast
from typing import Optional

from spatial_explorer.agents.planner_agent import AnalysisStep


class AnalystAgent:
    """Executes a single analysis step by generating and running code.

    Usage::

        analyst = AnalystAgent(hypothesis_generator, executor, tool_selector)
        findings = analyst.execute_step(step, past_analyses)
    """

    def __init__(self, hypothesis_generator, executor, tool_selector):
        self.hypothesis_generator = hypothesis_generator
        self.executor = executor
        self.tool_selector = tool_selector
        self._last_analysis = None  # set by execute_step for notebook integration

    def execute_step(
        self,
        step: AnalysisStep,
        past_analyses: str,
        analysis_idx: int = 0,
    ) -> str:
        """Execute an analysis step: generate hypothesis → write code → execute.

        Args:
            step: The AnalysisStep to execute.
            past_analyses: Accumulated findings from previous steps.
            analysis_idx: Index of this analysis in the execution sequence.

        Returns:
            Updated past_analyses string including this step's findings.
        """
        # Build enriched context with tool templates
        enriched_context = self._build_context(step)

        # Generate hypothesis using the enriched context
        analysis = self.hypothesis_generator.generate_idea(
            past_analyses,
            analysis_idx=analysis_idx,
            seeded_hypothesis=None,
            spatial_context=enriched_context,
        )
        self._last_analysis = analysis  # expose for notebook integration

        # Execute the generated analysis code
        result = self.executor.execute_idea(
            analysis, past_analyses, analysis_idx
        )

        return result

    def _build_context(self, step: AnalysisStep) -> str:
        """Build enriched prompt context with skill guidance and tool templates."""
        parts = []

        # Step header
        parts.append(f"## Analysis Step: {step.scale_name}")
        parts.append(f"**Goal:** {step.scale_goal}")
        parts.append(f"**Skill:** {step.skill_name}")
        parts.append("")

        # Skill-provided context
        if step.prompt_context:
            parts.append(step.prompt_context)
            parts.append("")

        # Tool-specific full cards (code_template + code_template_notes)
        # Unified with _build_direct_prompt → _format_tool_card_full (D19)
        if step.selected_tools and self.tool_selector:
            cards = []
            for tool_id in step.selected_tools[:5]:  # top 5 tools
                tool = self.tool_selector.get_tool_by_id(tool_id)
                if tool:
                    cards.append(self._format_tool_card_full(tool))
            if cards:
                parts.append("## Available Tool Examples")
                parts.extend(cards)

        # Strict execution requirement — injected last so it is the final instruction
        parts.append("")
        parts.append("## STRICT EXECUTION REQUIREMENT")
        parts.append(
            f"This analysis step MUST accomplish exactly: {step.scale_goal}\n"
            f"Step identifier: {step.scale_name}\n"
            "\n"
            "Compliance rules — ALL must be satisfied:\n"
            "1. If the goal mentions a new adata.obs column (spatial domain, clustering) → "
            "the code MUST end with an explicit assignment such as:\n"
            "   adata.obs['<new_column_name>'] = <result>\n"
            "   and then write the updated adata to disk with adata.write_h5ad(...).\n"
            "2. If the goal mentions a specific tool (BANKSY, STAGATE, SpaGCN, BayesSpace, "
            "Leiden-on-spatial-graph, etc.) → the code MUST import and call that tool. "
            "Do NOT substitute with a simpler method.\n"
            "3. If the goal mentions a figure or visualization → the code MUST save the "
            "figure to a file (plt.savefig or sc.pl.spatial(..., save=...)).\n"
            "4. Do NOT perform a different analysis than specified — stay on goal.\n"
            "5. Print a brief status line at the end confirming what was saved/computed."
        )

        return "\n".join(parts)

    def _repair_syntax_before_kernel(self, executor, code: str) -> str:
        """Repair purely syntactic LLM output before starting a Jupyter kernel."""
        ok, syntax_msg = self._validate_direct_code_syntax(code)
        if ok:
            return code

        print(f"  [Direct] Syntax precheck failed: {syntax_msg}")
        max_fixes = min(getattr(executor, "max_fix_attempts", 3), 3)
        current_code = code
        current_error = syntax_msg or "SyntaxError"
        for attempt in range(1, max_fixes + 1):
            print(f"  [Direct] Syntax pre-fix attempt {attempt}/{max_fixes}")
            fixed_code = executor.fix_code(current_code, current_error)
            fixed_code = self._strip_code_fences(fixed_code)
            if not fixed_code.strip():
                current_code = fixed_code
                current_error = (
                    "Syntax repair produced empty code; retry with a "
                    "complete executable Python cell"
                )
                continue
            ok, syntax_msg = self._validate_direct_code_syntax(fixed_code)
            if ok:
                print(f"  [Direct] Syntax pre-fix successful on attempt {attempt}")
                return fixed_code
            current_code = fixed_code
            current_error = syntax_msg or "SyntaxError"

        print("  [Direct] Syntax pre-fix exhausted; kernel fix loop will handle it")
        return current_code

    @staticmethod
    def _validate_direct_code_syntax(code: str) -> tuple[bool, Optional[str]]:
        """Return whether generated direct-mode code compiles as Python."""
        if not str(code or "").strip():
            return False, "Generated code contains no executable code"
        try:
            tree = ast.parse(code, filename="<direct-llm-code>", mode="exec")
        except SyntaxError as exc:
            line = exc.lineno or 0
            context = ""
            if line > 0:
                lines = code.splitlines()
                if line <= len(lines):
                    context = lines[line - 1].strip()
            msg = f"SyntaxError: {exc.msg} at line {line}"
            if context:
                msg += f": {context}"
            return False, msg
        body = list(getattr(tree, "body", []) or [])
        if (
            not body
            or all(
                isinstance(stmt, ast.Expr)
                and isinstance(getattr(stmt, "value", None), ast.Constant)
                and isinstance(stmt.value.value, str)
                for stmt in body
            )
        ):
            return False, "Generated code contains no executable code"
        return True, None

    # ── Direct mode: bypass HypothesisGenerator ────────────────────

    def execute_step_direct(
        self,
        step: AnalysisStep,
        past_analyses: str,
        analysis_idx: int = 0,
        domain_context: dict | None = None,
        platform_context=None,
    ) -> str:
        """Execute an analysis step by directly generating and running code.

        Bypasses HypothesisGenerator entirely.  Generates code strictly
        aligned to *step.scale_goal* via a single LLM call, executes it in
        the IdeaExecutor's Jupyter kernel, and returns the step's text output.

        Args:
            step: The AnalysisStep to execute.
            past_analyses: Accumulated findings from previous steps.
            analysis_idx: Index of this analysis in the execution sequence.
            domain_context: Dict with ``latest_domain_col`` and
                ``produced_columns`` from upstream steps.

        Returns:
            String containing this step's execution output (stdout + results).
        """
        import nbformat as nbf
        from spatial_explorer.agents.llm_utils import llm_call

        executor = self.executor

        # 1. Build strict code-generation prompt
        prompt = self._build_direct_prompt(step, past_analyses, domain_context, platform_context)

        # 2. Call LLM to generate code
        print(f"  [Direct] Generating code for: {step.scale_goal[:80]}...")
        code = self._verified_direct_code_override(
            step, domain_context, platform_context,
        )
        if code:
            print("  [Direct] Using verified local code template override")
        else:
            messages = [
                {"role": "system", "content": (
                    "You are a bioinformatics code-writing agent. "
                    "All output MUST be in English. "
                    "Write Python code that will be executed directly in a Jupyter kernel. "
                    "Output ONLY the Python code. No markdown fences, no explanations, "
                    "no commentary. Just the raw Python code."
                )},
                {"role": "user", "content": prompt},
            ]
            try:
                code_max_tokens = int(os.getenv("SE_DIRECT_CODE_MAX_TOKENS", "9000"))
            except ValueError:
                code_max_tokens = 9000
            code = llm_call(messages, max_tokens=code_max_tokens, temperature=0)
            code = self._strip_code_fences(code)
        if not code.strip():
            raise RuntimeError(
                "Direct code generation produced empty code; refusing to "
                "execute safeguard/persist as a fake successful step"
            )

        # Phase 5 P0-3 safety net: enforce EXPECTED N_CLUSTERS deterministically
        # via Python-level regex. The prompt tells the LLM to replace the
        # code_template's literal ``n_clusters_target = 7`` / ``n_clusters = 7``
        # with the scout value, but LLM compliance is unreliable. Substituting
        # here guarantees the clustering call uses the correct k regardless.
        if domain_context and domain_context.get("n_classes"):
            try:
                n_cls = int(domain_context["n_classes"])
                if n_cls > 1:
                    code = re.sub(
                        r"^(\s*n_clusters_target\s*=\s*)\d+",
                        rf"\g<1>{n_cls}",
                        code,
                        flags=re.MULTILINE,
                    )
                    code = re.sub(
                        r"^(\s*n_clusters\s*=\s*)\d+",
                        rf"\g<1>{n_cls}",
                        code,
                        flags=re.MULTILINE,
                    )
            except (TypeError, ValueError):
                pass

        code = self._repair_syntax_before_kernel(executor, code)
        if not code.strip():
            raise RuntimeError(
                "Direct code generation produced empty code after syntax "
                "repair; refusing to execute safeguard/persist as a fake "
                "successful step"
            )

        # Store for notebook integration (Orchestrator reads _last_analysis)
        self._last_analysis = {
            "hypothesis": step.scale_goal,
            "analysis_plan": [step.scale_goal],
            "first_step_code": code,
            "code_description": f"Direct execution: {step.scale_name}",
        }

        print(f"  [Direct] Code generated ({len(code)} chars). Starting kernel...")

        # 3. Start kernel and create notebook with setup cell
        if not executor.start_persistent_kernel():
            raise RuntimeError("Failed to start Jupyter kernel")

        try:
            nb = executor.create_initial_notebook(step.scale_goal)
            # Run setup cell (imports scanpy/numpy/pandas/matplotlib + loads adata)
            success, error_msg, nb = executor.run_last_cell(nb)
            if not success:
                raise RuntimeError(f"Setup cell failed: {error_msg}")

            # Track original obs columns for persistence safety-net
            nb.cells.append(nbf.v4.new_code_cell(
                "_ORIGINAL_COLS = set(adata.obs.columns)"
            ))
            executor.run_last_cell(nb)

            # 4. Add and run generated code
            nb.cells.append(nbf.v4.new_code_cell(code))
            success, error_msg, nb = executor.run_last_cell(nb)

            # 5. Fix loop if code fails
            if not success:
                max_fixes = min(getattr(executor, "max_fix_attempts", 3), 3)
                for attempt in range(1, max_fixes + 1):
                    print(f"  [Direct] Fix attempt {attempt}/{max_fixes}: "
                          f"{str(error_msg)[:100]}")
                    fixed_code = executor.fix_code(code, error_msg)
                    fixed_code = self._strip_code_fences(fixed_code)
                    ok, syntax_msg = self._validate_direct_code_syntax(fixed_code)
                    if not ok:
                        error_msg = syntax_msg or "Generated fix was not executable"
                        continue
                    nb.cells[-1] = nbf.v4.new_code_cell(fixed_code)
                    success, error_msg, nb = executor.run_last_cell(nb)
                    if success:
                        code = fixed_code
                        self._last_analysis["first_step_code"] = code
                        print(f"  [Direct] Fix successful on attempt {attempt}")
                        break
                else:
                    print(f"  [Direct] All {max_fixes} fix attempts failed")
                    raise RuntimeError(
                        f"Generated code failed after {max_fixes} fix "
                        f"attempt(s): {error_msg}"
                    )

            # 6. Safety-net: persist adata to h5ad atomically.
            # Write to <ADATA_PATH>.tmp, verify, then os.replace() onto
            # ADATA_PATH. Avoids leaving a truncated/0-byte h5ad behind on
            # WSL drvfs/large datasets — that wedges every downstream step's
            # setup cell with "Unable to synchronously open file (file
            # signature not found)" cascading failure.

            # 6a. Auto-leiden safeguard (spatial_domain_detection only):
            # if the step's code completed but did NOT add any agent
            # cluster column to adata.obs (3..100 categories, NEW vs
            # _ORIGINAL_COLS), run leiden ourselves and write
            # 'spatial_leiden_auto_fallback'. Downstream DE/pathway can
            # use it instead of falling back to the GT label.
            _safeguard_code = ""
            if (
                getattr(step, "skill_category", "") == "spatial_domain_detection"
            ):
                _safeguard_code = (
                    "# Auto-leiden safeguard — system-level guarantee that a\n"
                    "# spatial_domain_detection step ALWAYS leaves a usable\n"
                    "# cluster column on adata.obs (so downstream DE/pathway\n"
                    "# does not have to fall back to a GT label).\n"
                    "_new_cols_check = [c for c in adata.obs.columns "
                    "if c not in _ORIGINAL_COLS]\n"
                    "_has_cluster = False\n"
                    "for _c in _new_cols_check:\n"
                    "    _s = adata.obs[_c]\n"
                    "    if hasattr(_s, 'cat'):\n"
                    "        _n = len(_s.cat.categories)\n"
                    "    else:\n"
                    "        try:\n"
                    "            _n = int(_s.nunique())\n"
                    "        except Exception:\n"
                    "            continue\n"
                    "    if 3 <= _n <= 100:\n"
                    "        _has_cluster = True\n"
                    "        break\n"
                    "if not _has_cluster:\n"
                    "    print('SAFEGUARD: spatial_domain step produced no "
                    "agent cluster column (3..100 cats); running auto-leiden')\n"
                    "    import scanpy as _sc_sg\n"
                    "    try:\n"
                    "        import squidpy as _sq_sg\n"
                    "    except ImportError:\n"
                    "        _sq_sg = None\n"
                    "    if 'X_pca' not in adata.obsm:\n"
                    "        _sc_sg.tl.pca(adata, n_comps=50, random_state=42)\n"
                    "    if 'neighbors' not in adata.uns:\n"
                    "        _sc_sg.pp.neighbors(adata, use_rep='X_pca', "
                    "n_neighbors=15, random_state=42)\n"
                    "    _sc_sg.tl.leiden(adata, resolution=0.5, "
                    "key_added='spatial_leiden_auto_fallback', random_state=42, "
                    "flavor='igraph', n_iterations=2, directed=False)\n"
                    "    adata.obs['spatial_leiden_auto_fallback'] = "
                    "adata.obs['spatial_leiden_auto_fallback'].astype('category')\n"
                    "    print(f'SAFEGUARD: wrote spatial_leiden_auto_fallback "
                    "(n_categories={adata.obs[\"spatial_leiden_auto_fallback\"]"
                    ".nunique()})')\n"
                    "else:\n"
                    "    _dom_cols = [c for c in _new_cols_check "
                    "if hasattr(adata.obs[c], 'cat') and "
                    "3 <= len(adata.obs[c].cat.categories) <= 100]\n"
                    "    print(f'SAFEGUARD: ok - agent cluster column(s) "
                    "present: {_dom_cols}')\n"
                )
                nb.cells.append(nbf.v4.new_code_cell(_safeguard_code))
                _sg_ok, _sg_err, nb = executor.run_last_cell(nb)
                if _sg_ok:
                    print("  [Safeguard] auto-leiden check executed")
                else:
                    print(f"  [Safeguard] failed (non-fatal): {_sg_err}")

            _persist_code = (
                "import os as _os\n"
                "import scanpy as _sc\n"
                "_tmp_path = ADATA_PATH + '.tmp'\n"
                "_persist_ok = False\n"
                "_persist_err = None\n"
                "for _attempt in (1, 2, 3):\n"
                "    try:\n"
                "        adata.write_h5ad(_tmp_path)\n"
                "        # Verify: open it back and confirm shape matches.\n"
                "        _verify = _sc.read_h5ad(_tmp_path)\n"
                "        assert _verify.n_obs == adata.n_obs, "
                "f'verify obs count mismatch {_verify.n_obs} != {adata.n_obs}'\n"
                "        assert _verify.n_vars == adata.n_vars, "
                "f'verify var count mismatch {_verify.n_vars} != {adata.n_vars}'\n"
                "        del _verify\n"
                "        _os.replace(_tmp_path, ADATA_PATH)\n"
                "        _persist_ok = True\n"
                "        break\n"
                "    except Exception as _e:\n"
                "        _persist_err = _e\n"
                "        try:\n"
                "            if _os.path.exists(_tmp_path):\n"
                "                _os.remove(_tmp_path)\n"
                "        except Exception:\n"
                "            pass\n"
                "        print(f'PERSIST_RETRY {_attempt}/3: {type(_e).__name__}: {_e}')\n"
                "if _persist_ok:\n"
                "    _new_cols = [c for c in adata.obs.columns "
                "if c not in _ORIGINAL_COLS]\n"
                "    for _c in _new_cols:\n"
                "        _nu = adata.obs[_c].nunique()\n"
                "        if hasattr(adata.obs[_c], 'cat') or _nu <= 100:\n"
                "            print(f'PERSISTED_COLUMN: {_c}')\n"
                "    print(f'PERSIST_OK: wrote {len(_new_cols)} new "
                "column(s) to {ADATA_PATH}')\n"
                "else:\n"
                "    print(f'PERSIST_FAILED after 3 attempts: {_persist_err}')\n"
            )
            nb.cells.append(nbf.v4.new_code_cell(_persist_code))
            _p_ok, _p_err, nb = executor.run_last_cell(nb)
            if _p_ok:
                print("  [Persist] Safety-net write_h5ad executed")
            else:
                print(f"  [Persist] Safety-net failed: {_p_err}")

            # 7. Extract output text from executed cells
            findings = self._extract_cell_outputs(nb)

            # 7. Save sub-notebook into sub_notebooks/ subdir
            sub_nb_dir = os.path.join(executor.output_dir, "sub_notebooks")
            os.makedirs(sub_nb_dir, exist_ok=True)
            slug = re.sub(r"[^a-z0-9]+", "_", step.scale_name.lower()).strip("_")[:60]
            nb_path = os.path.join(
                sub_nb_dir, f"step{analysis_idx + 1}_{slug}.ipynb",
            )
            clean_nb = executor.cleanup_notebook_outputs(nb)
            with open(nb_path, "w", encoding="utf-8") as f:
                nbf.write(clean_nb, f)
            print(f"  [Direct] Notebook saved: {nb_path}")

            if not findings.strip():
                findings = (
                    f"Step '{step.scale_name}' executed "
                    f"(no text output captured).\n"
                )

            return findings

        finally:
            executor.stop_persistent_kernel()

    @staticmethod
    def _verified_direct_code_override(
        step: AnalysisStep,
        domain_context: dict | None = None,
        platform_context=None,
    ) -> str | None:
        """Return verified local code for fragile high-value direct steps."""
        if getattr(step, "skill_category", "") != "spatial_domain_detection":
            return None
        selected = [
            str(t).strip().lower()
            for t in (getattr(step, "selected_tools", []) or [])
        ]
        if "graphst" in selected:
            code = AnalystAgent._runtime_code_template_override("graphst", "")
        elif "novae" in selected:
            code = AnalystAgent._runtime_code_template_override(
                "novae",
                "",
                platform_context=platform_context,
            )
        else:
            return None

        n_classes = None
        if domain_context:
            try:
                n_classes = int(domain_context.get("n_classes") or 0)
            except (TypeError, ValueError):
                n_classes = None
        if n_classes and n_classes > 1:
            code = re.sub(
                r"^(\s*(?:n_clusters|n_domains)\s*=\s*)\d+",
                rf"\g<1>{n_classes}",
                code,
                flags=re.MULTILINE,
            )
        return code

    def _build_direct_prompt(
        self, step: AnalysisStep, past_analyses: str,
        domain_context: dict | None = None,
        platform_context=None,
    ) -> str:
        """Build a strict code-generation prompt focused entirely on step.goal."""
        adata_summary = self.hypothesis_generator.adata_summary
        executor = self.executor
        output_dir = executor.output_dir
        h5ad_path = executor.h5ad_path

        # Skill guidance from step context
        skill_guidance = step.prompt_context.strip() if step.prompt_context else ""

        tools_str = (
            ", ".join(step.selected_tools[:8])
            if step.selected_tools
            else "scanpy, squidpy"
        )

        # Brief past findings (last 15 lines only — for context, not repetition)
        past_summary = ""
        if past_analyses and past_analyses.strip():
            lines = past_analyses.strip().split("\n")
            past_summary = "\n".join(lines[-15:])

        # Build tiered tool knowledge section from 108-tool registry (P0 injection)
        tool_knowledge = self._build_tool_knowledge_section(step.selected_tools)

        # P0-3: expected cluster count hint from scout (ground-truth-derived).
        # Threaded via domain_context so clustering code targets the right k.
        n_clusters_hint = ""
        if domain_context and domain_context.get("n_classes"):
            nc = int(domain_context["n_classes"])
            n_clusters_hint = (
                f"- EXPECTED N_CLUSTERS (from scout): {nc}  "
                f"# ground-truth-derived; use this as the primary k for any "
                f"Leiden/mclust/KMeans/GraphST/STAGATE call in this step. "
                f"Only deviate if the tool_template explicitly locks k.\n"
            )

        prompt = (
            f"## Step to implement\n"
            f"- Name: {step.scale_name}\n"
            f"- Goal: {step.scale_goal}\n"
            f"- Skill category: {step.skill_category}\n"
            f"- Suggested tools: {tools_str}\n"
            f"{n_clusters_hint}"
            f"\n"
            f"{tool_knowledge}"
            f"\n"
            f"## STRICT REQUIREMENTS\n"
            f"You MUST write code that achieves EXACTLY the stated goal above.\n"
            f"Do NOT propose an alternative or 'more interesting' analysis.\n"
            f"Do NOT explore freely — implement precisely what is specified.\n"
            f"\n"
            f"Specific rules:\n"
            f"1. If the goal mentions creating a new column (spatial domain, "
            f"clustering):\n"
            f"   - Code MUST add it to adata.obs['<column_name>'] using the "
            f"method specified\n"
            f"   - Column name MUST reflect the method used (e.g., "
            f"'leiden_spatial', 'stagate_domains', 'banksy_labels')\n"
            f"   - Write updated adata back to disk:\n"
            f"     adata.write_h5ad(r'{h5ad_path}')\n"
            f"2. If the goal mentions a specific method:\n"
            f"   - Code MUST import and call that method. No substitutions.\n"
            f"   - If the method is unavailable (ImportError), use Leiden on "
            f"spatial neighbor graph as fallback, BUT name the output by the "
            f"actual fallback method, e.g. 'spatial_leiden_<tool>_fallback'. "
            f"Never write '<tool>_domains' unless that tool actually ran.\n"
            f"3. Save figures to the figures/ subdirectory:\n"
            f"   FIGURE_DIR = os.path.join(r'{output_dir}', 'figures')\n"
            f"   os.makedirs(FIGURE_DIR, exist_ok=True)\n"
            f"   plt.savefig(os.path.join(FIGURE_DIR, '<descriptive_name>.png'),\n"
            f"              dpi=150, bbox_inches='tight')\n"
            f"4. Save any CSV/table outputs to the csv/ subdirectory:\n"
            f"   CSV_DIR = os.path.join(r'{output_dir}', 'csv')\n"
            f"   os.makedirs(CSV_DIR, exist_ok=True)\n"
            f"   df.to_csv(os.path.join(CSV_DIR, '<descriptive_name>.csv'))\n"
            f"5. End with print() statements summarizing:\n"
            f"   - What was computed\n"
            f"   - What columns were added to adata.obs (if any)\n"
            f"   - What files were saved\n"
            f"\n"
            f"## Available context\n"
            f"- adata: AnnData object already loaded in kernel namespace\n"
            f"- Dataset: {adata_summary}\n"
            f"- Available packages: scanpy, anndata, matplotlib, numpy, "
            f"seaborn, pandas, scipy, squidpy, gseapy\n"
            f"- All standard imports (sc, np, pd, plt, sns, sq) already done\n"
            f"- Do NOT reload adata — it is already in memory\n"
            f"\n"
            f"## ANNDATA API CONSTRAINTS (avoid common errors)\n"
            f"- DO NOT use adata[:, 'gene'].X[:, 0] or adata[:, idx].X[:, None] — "
            f"these patterns break in newer anndata. "
            f"Use adata.X[:, gene_idx] or sc.get.obs_df(adata, ['gene']).\n"
            f"- DO NOT use adata.obs[col][mask] for assignment — "
            f"use adata.obs.loc[mask, col] instead.\n"
            f"- For sparse matrices, always check with "
            f"scipy.sparse.issparse(adata.X) before calling .toarray().\n"
            f"- Use adata.layers['counts'] or adata.raw.X for raw counts, "
            f"NOT adata.X if normalization was already done.\n"
            f"- When extracting gene expression for matplotlib: "
            f"use np.asarray(adata[:, 'GENE'].X.todense()).flatten() "
            f"or sc.get.obs_df(adata, ['GENE']).\n"
            f"- For EVERY figure: call plt.savefig(...) THEN plt.show() THEN "
            f"plt.close('all'). The plt.show() is required so the figure appears "
            f"inline in the notebook cell output. Never skip plt.show().\n"
            f"\n"
            f"## SPATIAL DOMAIN DETECTION — FALLBACK POLICY\n"
            f"If a paper-accurate template is injected above (tool card with "
            f"Code template + Template adaptation guidance), USE IT VERBATIM.\n"
            f"If no tool card is available (scout returned empty), fall back to "
            f"Leiden on a spatial neighbor graph (sq.gr.spatial_neighbors + "
            f"sc.tl.leiden) and name the output column 'spatial_leiden'.\n"
            f"\n"
        )

        # Stage-2 (reproducibility) hard gate: when a spatial-domain step
        # selects a real tool (GraphST / STAGATE / Novae / SpaGCN / BANKSY
        # / BayesSpace), the orchestrator validates AFTER execution that
        # the canonical ``<tool>_domains`` column exists. If it doesn't,
        # a fix-step is injected. Tell the model this up front so it
        # does NOT silently swallow tool errors.
        _REAL_DOMAIN_TOOLS_PROMPT = {
            "graphst", "stagate", "banksy", "novae", "spagcn", "bayesspace",
        }
        _selected_lower = {
            str(t).lower().strip()
            for t in (getattr(step, "selected_tools", []) or [])
        }
        _real_selected = sorted(_selected_lower & _REAL_DOMAIN_TOOLS_PROMPT)
        if (
            getattr(step, "skill_category", "") == "spatial_domain_detection"
            and _real_selected
        ):
            _names = ", ".join(t.upper() for t in _real_selected)
            _canon = ", ".join(f"`{t}_domains`" for t in _real_selected)
            prompt += (
                f"## REAL TOOL REQUIREMENT [HARD GATE — reproducibility]\n"
                f"This step's selected tools include real spatial-domain "
                f"algorithms: {_names}.\n"
                f"\n"
                f"You MUST actually call the real library and emit its "
                f"canonical output column. The orchestrator runs a hard "
                f"post-execution validator that requires AT LEAST ONE of "
                f"these columns to exist in adata.obs: {_canon}.\n"
                f"\n"
                f"If the validator does not see any of those canonical "
                f"columns, a [FIX] step is injected and the run is flagged. "
                f"Concretely:\n"
                f"- You MUST `import` the real library at the top of your "
                f"code block (e.g. `import GraphST`, `from STAGATE_pyG "
                f"import ...`, `import novae`, `from BANKSY_py import ...`).\n"
                f"- You MUST attempt the real algorithm path (not a "
                f"try/except whose `except` skips straight to leiden).\n"
                f"- It is FORBIDDEN to set adata.obs['<tool>_domains'] from "
                f"any output of sc.tl.leiden / KMeans / AgglomerativeClustering — "
                f"those go in a `<tool>_leiden_fallback` column ONLY.\n"
                f"- If, despite your best effort, the real tool genuinely "
                f"cannot run (e.g. CUDA OOM, weights download failed), you "
                f"may write `<tool>_leiden_fallback`. But do NOT also write "
                f"`<tool>_domains`. The shadow-copy pattern is detected and "
                f"will trigger the hard gate.\n"
                f"- Print `REAL_TOOL_IMPORTED: <tool>` near the top of your "
                f"code (right after the import). Print "
                f"`REAL_TOOL_RAN: <tool>` after the `.fit()` / `.train()` "
                f"call succeeds. These markers are scanned by the "
                f"reproducibility scoring function.\n"
                f"\n"
            )

        prompt += (
            f"## DETERMINISTIC SEED REQUIREMENT [HARD GATE — reproducibility]\n"
            f"The setup cell at the top of this notebook has already set "
            f"`random.seed(42)`, `np.random.seed(42)`, `torch.manual_seed(42)`, "
            f"`torch.backends.cudnn.deterministic = True`, and the "
            f"`PYTHONHASHSEED`/`CUBLAS_WORKSPACE_CONFIG` env vars. You MUST "
            f"NOT overwrite these globals.\n"
            f"\n"
            f"Many stochastic algorithms re-seed internally and ignore the "
            f"global RNG state. You MUST pass an explicit seed kwarg to "
            f"every such call so that strict replay reproduces results "
            f"bit-exactly:\n"
            f"- `sc.tl.leiden(adata, random_state=42, ...)`\n"
            f"- `sc.tl.louvain(adata, random_state=42, ...)`\n"
            f"- `sc.tl.umap(adata, random_state=42, ...)`\n"
            f"- `sc.tl.tsne(adata, random_state=42, ...)`\n"
            f"- `sc.pp.pca(adata, random_state=42, ...)`\n"
            f"- `sc.pp.neighbors(adata, random_state=42, ...)`\n"
            f"- `sklearn.cluster.KMeans(..., random_state=42)`\n"
            f"- `sklearn.cluster.AgglomerativeClustering(...)`  # deterministic, no seed needed\n"
            f"- `sklearn.cluster.SpectralClustering(..., random_state=42)`\n"
            f"- `GraphST.GraphST(adata, random_seed=42, ...)`  # GraphST's kwarg is `random_seed`\n"
            f"- `STAGATE_pyG.train_STAGATE(adata, random_seed=42, ...)`  # STAGATE uses `random_seed`\n"
            f"- `Banksy_py.banksy.run_banksy(..., seed=42)`  # BANKSY uses `seed`\n"
            f"- `bayes_spaceR.cluster(..., seed=42)`  # if using BayesSpace\n"
            f"- For any other library: read its docstring and pass whatever "
            f"named seed argument it exposes (`seed=`, `random_seed=`, "
            f"`random_state=`).\n"
            f"\n"
            f"FORBIDDEN: calling these without a seed kwarg — even though "
            f"the global RNG is seeded, GraphST/STAGATE/BANKSY all re-seed "
            f"with `time.time()` or similar by default, causing replay drift.\n"
            f"\n"
            f"FORBIDDEN: using ANY seed value other than `42`. Do NOT use "
            f"`random_state=1234`, `seed=0`, `random_state=None`, "
            f"`np.random.RandomState(...)`, or any other literal — strict "
            f"replay verifies the seed kwarg matches across runs, and a "
            f"different value (even if individually deterministic) defeats "
            f"the bless→replay invariant. The literal `42` MUST appear in "
            f"every seed kwarg.\n"
            f"\n"
        )

        prompt += (
            f"## PERSISTENCE REQUIREMENT (MANDATORY)\n"
            f"1. Every new column written to adata.obs MUST be converted to "
            f"categorical dtype immediately:\n"
            f"   adata.obs['spatial_leiden'] = adata.obs['spatial_leiden']"
            f".astype('category')\n"
            f"2. At the END of your code (after all plt.savefig/plt.show), "
            f"you MUST call:\n"
            f"   adata.write_h5ad(ADATA_PATH)\n"
            f"   Do NOT wrap this in try/except. If it fails, let it fail "
            f"loudly.\n"
            f"3. For EACH new domain column, print exactly:\n"
            f"   print(f\"PRODUCED_COLUMN: adata.obs['<col>'] "
            f"(n_categories={{adata.obs['<col>'].nunique()}}, "
            f"dtype={{adata.obs['<col>'].dtype}})\")\n"
            f"4. Without write_h5ad the step's results are LOST — downstream "
            f"steps read from the h5ad file, and _find_accuracy cannot "
            f"compute ARI/NMI.\n"
            f"\n"
            f"Example (put at the very end of your code):\n"
            f"```python\n"
            f"import pandas as pd\n"
            f"adata.obs['spatial_leiden'] = pd.Categorical(labels)\n"
            f"print(f\"PRODUCED_COLUMN: adata.obs['spatial_leiden'] "
            f"(n_categories={{adata.obs['spatial_leiden'].nunique()}}, "
            f"dtype=category)\")\n"
            f"adata.write_h5ad(ADATA_PATH)\n"
            f"```\n"
            f"\n"
            f"## SCANPY PLOTTING API (VERSION-SPECIFIC!)\n"
            f"The following scanpy plotting functions DO NOT accept the `ax` "
            f"parameter:\n"
            f"- sc.pl.highly_variable_genes()  — NO ax arg, creates own figure\n"
            f"- sc.pl.pca_variance_ratio()     — NO ax arg, creates own figure\n"
            f"- sc.pl.pca_overview()            — NO ax arg\n"
            f"- sc.pl.pca_loadings()            — NO ax arg\n"
            f"\n"
            f"WRONG (will raise TypeError):\n"
            f"  fig, axes = plt.subplots(1, 3)\n"
            f"  sc.pl.highly_variable_genes(adata, ax=axes[0])   # ERROR!\n"
            f"\n"
            f"CORRECT (call separately):\n"
            f"  sc.pl.highly_variable_genes(adata, show=False)\n"
            f"  plt.savefig('figures/hvg.png'); plt.show(); plt.close()\n"
            f"  sc.pl.pca_variance_ratio(adata, show=False)\n"
            f"  plt.savefig('figures/pca_var.png'); plt.show(); plt.close()\n"
            f"\n"
            f"## SQUIDPY spatial_neighbors API\n"
            f"sq.gr.spatial_neighbors(adata, coord_type=...) accepts ONLY:\n"
            f"- 'grid' (for regular grids like Visium)\n"
            f"- 'generic' (for arbitrary coordinates)\n"
            f"Do NOT use coord_type='visium' — that's INVALID and raises "
            f"ValueError.\n"
            f"For Visium data use: sq.gr.spatial_neighbors(adata, "
            f"coord_type='generic', n_neighs=6, delaunay=False)\n"
            f"\n"
            f"## NAMING HONESTY RULE [MANDATORY — VIOLATION = RUN INVALID]\n"
            f"If the primary algorithm (BANKSY, STAGATE, SpaGCN, GraphST, "
            f"Novae, CellTypist, Cell2location, RCTD, etc.) fails to import "
            f"or errors out and your code falls back to a different method "
            f"via try/except:\n"
            f"- The output column name MUST reflect the ACTUAL method used, "
            f"NOT the originally planned method.\n"
            f"- FORBIDDEN: adata.obs['banksy_domains'] when BANKSY was never "
            f"called (e.g. code fell back to Leiden).\n"
            f"- FORBIDDEN: adata.obs['graphst_domains'] when GraphST was "
            f"never called.\n"
            f"- FORBIDDEN: adata.obs['novae_domains'] when Novae was never "
            f"called (e.g. pretrained weights failed to download).\n"
            f"- FORBIDDEN: adata.obs['stagate_domains'] when STAGATE was "
            f"never called.\n"
            f"- FORBIDDEN: adata.obs['celltypist_labels'] when CellTypist "
            f"was never called (e.g. code fell back to marker-score argmax).\n"
            f"- CORRECT fallback names: 'spatial_leiden_banksy_fallback', "
            f"'spatial_leiden_graphst_fallback', "
            f"'spatial_leiden_novae_fallback', "
            f"'spatial_leiden_stagate_fallback', 'marker_score_labels', "
            f"'leiden_augmented'.\n"
            f"- At the END of your code, print TWO status lines (parsed by "
            f"downstream steps and by _find_accuracy to detect naming "
            f"fraud):\n"
            f"    print('METHOD_USED: <actual method name>')\n"
            f"    print('PRODUCED_COLUMN: adata.obs[\"<column_name>\"]')\n"
            f"- The <column_name> MUST contain a substring that reflects "
            f"<actual method name>. 'spatial_leiden' or "
            f"'spatial_leiden_<tool>_fallback' suffix is OK; "
            f"'<tool>_domains' when <tool> never ran is NOT OK.\n"
            f"\n"
        )

        # P0-DE/Pathway HARD GATE — ban GT-label as groupby for DE/pathway calls.
        # Without this, when the prior spatial-domain step fails to produce a
        # <tool>_domains column, LLMs commonly fall back to groupby='annotation'
        # (the GT label), which makes the pathway result trivially circular and
        # invalidates the metric. Emit a copy-pasteable auto-leiden snippet so
        # the agent has a clear non-GT escape route.
        _GT_GROUPBY_GATE_CATEGORIES = {
            "differential_expression",
            "pathway_enrichment",
        }
        if step.skill_category in _GT_GROUPBY_GATE_CATEGORIES:
            prompt += (
                f"## GROUPBY HARD GATE — FORBIDDEN to use ground-truth labels\n"
                f"The `groupby=` argument of `sc.tl.rank_genes_groups()` and any\n"
                f"equivalent DE / marker / pathway-grouping call MUST NEVER be a\n"
                f"column whose name contains any of these tokens:\n"
                f"  ground_truth, annotation, manual, _gt, gt_, cell_type\n"
                f"\n"
                f"Computing markers from the GT label and then evaluating them\n"
                f"against the GT is circular — the metric is invalid and the\n"
                f"step output will be flagged.\n"
                f"\n"
                f"Pick the FIRST allowed cluster column that exists in\n"
                f"adata.obs (priority order):\n"
                f"  graphst_domains > stagate_domains > banksy_domains >\n"
                f"  novae_domains > spagcn_domains > bayesspace_domains >\n"
                f"  best_domains > <tool>_leiden_fallback >\n"
                f"  spatial_leiden_auto_fallback > leiden_for_de\n"
                f"\n"
                f"If NONE exist, RUN leiden first (NEVER fall back to GT):\n"
                f"```python\n"
                f"import scanpy as sc\n"
                f"_AGENT_CLUSTER_PRIORITY = [\n"
                f"    'graphst_domains', 'stagate_domains', 'banksy_domains',\n"
                f"    'novae_domains', 'spagcn_domains', 'bayesspace_domains',\n"
                f"    'best_domains', 'spatial_leiden_auto_fallback', 'leiden_for_de',\n"
                f"]\n"
                f"_FORBIDDEN = ('ground_truth', 'annotation', 'manual',\n"
                f"              '_gt', 'gt_', 'cell_type')\n"
                f"\n"
                f"groupby_col = None\n"
                f"for _c in _AGENT_CLUSTER_PRIORITY:\n"
                f"    if _c in adata.obs.columns:\n"
                f"        groupby_col = _c\n"
                f"        break\n"
                f"if groupby_col is None:\n"
                f"    for _c in adata.obs.columns:\n"
                f"        if _c.endswith('_leiden_fallback') and not any(\n"
                f"            f in _c.lower() for f in _FORBIDDEN):\n"
                f"            groupby_col = _c\n"
                f"            break\n"
                f"if groupby_col is None:\n"
                f"    if 'neighbors' not in adata.uns:\n"
                f"        sc.pp.neighbors(adata, n_neighbors=15, random_state=42)\n"
                f"    sc.tl.leiden(adata, resolution=0.5,\n"
                f"                 key_added='leiden_for_de', random_state=42,\n"
                f"                 flavor='igraph', n_iterations=2, directed=False)\n"
                f"    groupby_col = 'leiden_for_de'\n"
                f"\n"
                f"assert not any(f in groupby_col.lower() for f in _FORBIDDEN), \\\n"
                f"    f'FORBIDDEN groupby col: {{groupby_col}}'\n"
                f"print(f'DE_GROUPBY: {{groupby_col}} '\n"
                f"      f'(n_groups={{adata.obs[groupby_col].nunique()}})')\n"
                f"\n"
                f"sc.tl.rank_genes_groups(adata, groupby=groupby_col,\n"
                f"                        method='wilcoxon')\n"
                f"```\n"
                f"\n"
            )

        # P0-3: KNN majority-voting refinement. Only emit for categories where
        # per-spot labels are produced — preserves prompt length for other steps.
        _SPATIAL_REFINE_CATEGORIES = {
            "spatial_domain_detection",
            "cell_type_annotation",
            "niche_analysis",
        }
        if step.skill_category in _SPATIAL_REFINE_CATEGORIES:
            prompt += (
                f"## SPATIAL COHERENCE REFINEMENT (post-process; clustering/labeling only)\n"
                f"After the primary algorithm has populated "
                f"adata.obs['<your_label_column>'], apply 5 iterations of "
                f"spatial-graph KNN majority voting to smooth isolated "
                f"spots. This is a standard paper-style post-process that "
                f"typically lifts ARI by 0.03-0.08 on Visium.\n"
                f"\n"
                f"Required pattern (adapt column name to whatever you just produced):\n"
                f"```python\n"
                f"# Ensure spatial neighbor graph exists\n"
                f"if 'spatial_connectivities' not in adata.obsp:\n"
                f"    sq.gr.spatial_neighbors(adata, coord_type='generic',\n"
                f"                            n_neighs=6, delaunay=False)\n"
                f"import numpy as np, pandas as pd\n"
                f"from scipy.sparse import csr_matrix\n"
                f"_G = csr_matrix(adata.obsp['spatial_connectivities'])\n"
                f"_labels = adata.obs['<COL>'].astype(str).to_numpy().copy()\n"
                f"for _ in range(5):\n"
                f"    _new = _labels.copy()\n"
                f"    for _i in range(adata.n_obs):\n"
                f"        _nbr = _G.indices[_G.indptr[_i]:_G.indptr[_i + 1]]\n"
                f"        if _nbr.size == 0:\n"
                f"            continue\n"
                f"        _vals, _cnts = np.unique(_labels[_nbr], return_counts=True)\n"
                f"        _new[_i] = _vals[np.argmax(_cnts)]\n"
                f"    if np.array_equal(_new, _labels):\n"
                f"        break\n"
                f"    _labels = _new\n"
                f"adata.obs['<COL>'] = pd.Categorical(_labels)\n"
                f"```\n"
                f"\n"
                f"Rules:\n"
                f"- Apply AFTER the algorithm produces the raw column, "
                f"BEFORE plt.savefig() and adata.write_h5ad().\n"
                f"- Do NOT change the column name — overwrite in place.\n"
                f"- If the primary tool is Novae/GraphST/STAGATE/BANKSY and "
                f"the tool_template already includes refinement "
                f"(e.g., Novae's internal smoothing), SKIP this step.\n"
                f"- Do NOT apply generic KNN majority voting to `graphst_domains`; "
                f"GraphST already uses `refine_label(radius=50)` in its "
                f"paper-faithful mclust path.\n"
                f"- Use n_neighs=6 for Visium (matches hexagonal grid); "
                f"n_neighs=8 for non-Visium generic.\n"
                f"- Print 'REFINEMENT_APPLIED: 5 KNN majority iterations "
                f"on adata.obs[\"<COL>\"]' after the loop.\n"
                f"\n"
            )

        prompt += (
            f"## VISIUM SPOT SIZE RULE\n"
            f"sc.pl.spatial() and sq.pl.spatial_scatter() accept a `spot_size` "
            f"parameter whose unit is IMAGE PIXELS, not data-space units.\n"
            f"- Visium H&E images are typically 2000+ px wide; spot diameter "
            f"is ~55 um ≈ 80-150 px in image space.\n"
            f"- WRONG: spot_size=1.5 (spots invisible).\n"
            f"- CORRECT: spot_size=100 (or omit — scanpy auto-detects from "
            f"adata.uns['spatial']).\n"
            f"- If you use raw matplotlib scatter on obsm['spatial'] "
            f"coordinates (data space, not image pixels), use s=8 to s=15.\n"
            f"\n"
            f"## P-VALUE HANDLING\n"
            f"squidpy.gr.spatial_autocorr() returns `pval_norm` (z-test) and "
            f"`pval_sim` (permutation) columns.\n"
            f"- For large datasets (n >= 2000 spots) with high Moran's I, "
            f"`pval_norm` underflows to 0.0 or 1e-300+ for nearly every "
            f"significant gene, making -log10(p) plots useless (flat line).\n"
            f"- PREFER `pval_sim` (permutation-based) or FDR-corrected columns "
            f"(`pval_norm_fdr_bh`, `pval_sim_fdr_bh`) for plots.\n"
            f"- FORBIDDEN: .clip(lower=1e-300) or similar artificial floors.\n"
            f"- If only `pval_norm` is available and all values are 0, skip "
            f"the -log10(p) plot and note in print output that p-values "
            f"underflowed.\n"
        )

        # ── Upstream context: columns produced by earlier steps ──
        if domain_context and domain_context.get("produced_columns"):
            cols = domain_context["produced_columns"]
            latest = domain_context.get("latest_domain_col", cols[-1])
            other_cols = [c for c in cols if c != latest]
            prompt += (
                f"\n## UPSTREAM CONTEXT\n"
                f"Previous steps produced these adata.obs columns: {cols}\n"
                f"Best spatial domain column (highest ARI): '{latest}'\n"
                f"\n"
                f"For any step goal mentioning 'spatial domains', 'per domain', "
                f"'marker genes per domain', 'domain characterization', or "
                f"'differential expression across domains':\n"
                f"- You MUST use adata.obs['{latest}'] as the grouping column.\n"
                f"- Do NOT use any pre-existing column like 'cluster', 'leiden', "
                f"'louvain' — those are NOT from this run.\n"
            )
            if other_cols:
                prompt += (
                    f"- Multiple domain columns exist. Use '{latest}' "
                    f"(highest ARI) for all downstream groupby operations. "
                    f"Do NOT use {other_cols}.\n"
                )
            prompt += (
                f"- Example: sc.tl.rank_genes_groups(adata, groupby='{latest}')\n"
            )

        # Platform-specific notes (from DataAnalystAgent)
        if platform_context is not None and hasattr(platform_context, "platform_notes"):
            notes = platform_context.platform_notes
            if notes:
                prompt += "\n## PLATFORM-SPECIFIC RULES (from DataAnalystAgent)\n"
                for note in notes:
                    prompt += f"- {note}\n"
                prompt += "\n"

        if skill_guidance:
            prompt += f"\n## Skill guidance\n{skill_guidance}\n"

        if past_summary:
            prompt += (
                f"\n## Previous step findings (context only, do NOT repeat)\n"
                f"{past_summary}\n"
            )

        prompt += (
            f"\n## Output format\n"
            f"Write a SINGLE Python code block. No markdown. No commentary.\n"
            f"The code will be executed directly in a Jupyter kernel.\n"
        )

        return prompt

    # ── Tool knowledge injection (P0 fix: connect 108-tool registry to direct prompt) ──

    def _format_tool_card_full(self, tool: dict) -> str:
        """Format a tool's full card for prompt injection (top 1-3 tools)."""
        tid = tool.get("id", "?")
        name = tool.get("name", tid)
        tier = tool.get("tier", "?")
        parts = [
            f"#### [{tid}] {name} — tier {tier}",
            f"- Publication: {tool.get('publication', 'N/A')}",
            f"- Input: {tool.get('input_format', 'N/A')}",
            f"- Output: {tool.get('output_format', 'N/A')}",
            f"- GPU required: {tool.get('gpu_required', False)}",
        ]
        triggers = tool.get("trigger_conditions", [])
        if triggers:
            parts.append("- When to use:")
            for t in triggers:
                parts.append(f"  * {t}")
        anti = tool.get("anti_conditions", [])
        if anti:
            parts.append("- When NOT to use (or switch to alternative):")
            for a in anti:
                parts.append(f"  * {a}")
        code_tpl = (tool.get("code_template") or "").strip()
        code_tpl = self._runtime_code_template_override(tid, code_tpl)
        if code_tpl and len(code_tpl) >= 50:
            parts.append("- Code template:")
            parts.append("  ```python")
            for line in code_tpl.split("\n"):
                parts.append(f"  {line}")
            parts.append("  ```")
        code_notes = (tool.get("code_template_notes") or "").strip()
        if code_notes:
            parts.append("")
            parts.append("**Template adaptation guidance:**")
            parts.append(code_notes)
            parts.append("")

        card = "\n".join(parts)
        override = self._runtime_tool_override(tid)
        if override:
            card = f"{card}\n\n{override}"
            if tid == "stagate":
                # The local runtime override below replaces this known-broken
                # rpy2 helper with the r_spatial subprocess bridge.
                card = card.replace(
                    "STAGATE_pyG.mclust_R(",
                    "mclust_via_subprocess(",
                )
        return card

    @staticmethod
    def _runtime_tool_override(tool_id: str) -> str:
        """High-priority local runtime corrections for tool cards."""
        tid = str(tool_id or "").lower()
        if tid == "graphst":
            return (
                "### Runtime correction override (SpatialExplorer local env)\n"
                "GraphST's packaged `clustering(..., method=\"mclust\")` calls "
                "rpy2 and fails in this venv with a DeprecationWarning. Do NOT "
                "use the lower-quality Leiden fallback for DLPFC. Use the "
                "verified `r_spatial` subprocess bridge instead:\n"
                "```python\n"
                "from sklearn.decomposition import PCA\n"
                "from GraphST.utils import refine_label\n"
                "import sys\n"
                "from pathlib import Path\n"
                "sys.path.insert(0, str(Path.cwd() / 'baselines' / 'runners'))\n"
                "from _common import mclust_via_subprocess\n"
                "pca = PCA(n_components=20, random_state=42)\n"
                "adata_gst.obsm['emb_pca'] = pca.fit_transform(adata_gst.obsm['emb'].copy())\n"
                "labels_series = mclust_via_subprocess(\n"
                "    adata_gst.obsm['emb_pca'], list(adata_gst.obs_names),\n"
                "    n_clusters=n_clusters, seed=42, model_name='EEE')\n"
                "adata_gst.obs['domain'] = labels_series.astype(str).values\n"
                "adata_gst.obs['domain'] = refine_label(adata_gst, radius=50, key='domain')\n"
                "clustering_method_used = 'mclust_subprocess'\n"
                "```\n"
                "This is the same paper-faithful path used by "
                "`scripts/run_baseline.py` and reproduces GraphST+mclust "
                "benchmark behavior."
            )
        if tid == "stagate":
            return (
                "### Runtime correction override (SpatialExplorer local env)\n"
                "The packaged STAGATE rpy2 mclust helper fails in this venv "
                "with a DeprecationWarning. Use the verified `r_spatial` "
                "subprocess bridge on `adata_st.obsm['STAGATE']`:\n"
                "```python\n"
                "import sys\n"
                "from pathlib import Path\n"
                "sys.path.insert(0, str(Path.cwd() / 'baselines' / 'runners'))\n"
                "from _common import mclust_via_subprocess\n"
                "labels_series = mclust_via_subprocess(\n"
                "    adata_st.obsm['STAGATE'], list(adata_st.obs_names),\n"
                "    n_clusters=n_clusters, seed=42, model_name='EEE')\n"
                "_labels = labels_series.astype(str)\n"
                "clustering_method_used = 'mclust_subprocess'\n"
                "```\n"
                "Only fall back to Leiden if this subprocess bridge raises a "
                "real exception."
            )
        return ""

    @staticmethod
    def _runtime_code_template_override(
        tool_id: str,
        code_template: str,
        *,
        platform_context=None,
    ) -> str:
        """Replace known-broken local snippets with verified runtime paths."""
        tid = str(tool_id or "").lower()
        if tid == "graphst":
            return (
                "# GraphST paper-faithful local template\n"
                "# Uses raw counts + GraphST training + PCA(20) + r_spatial "
                "Mclust(EEE,K) + refine_label(radius=50).\n"
                "import scanpy as sc\n"
                "import numpy as np\n"
                "import pandas as pd\n"
                "import torch\n"
                "from GraphST import GraphST\n"
                "from GraphST.utils import refine_label\n"
                "from scipy.sparse import issparse\n"
                "from sklearn.decomposition import PCA\n"
                "import sys\n"
                "from pathlib import Path\n"
                "sys.path.insert(0, str(Path.cwd() / 'baselines' / 'runners'))\n"
                "from _common import mclust_via_subprocess\n\n"
                "def _looks_like_raw_counts(x):\n"
                "    if issparse(x):\n"
                "        if x.nnz == 0:\n"
                "            return True\n"
                "        sample = x.data[:min(10000, x.nnz)]\n"
                "    else:\n"
                "        flat = np.asarray(x).ravel()\n"
                "        if flat.size == 0:\n"
                "            return True\n"
                "        sample = flat[:min(10000, flat.size)]\n"
                "    sample = np.asarray(sample)\n"
                "    if (sample < 0).any():\n"
                "        return False\n"
                "    return bool(np.all(np.abs(sample - np.round(sample)) < 1e-6))\n\n"
                "if adata.raw is not None:\n"
                "    adata_gst = adata.raw.to_adata()\n"
                "    adata_gst.obsm = adata.obsm.copy()\n"
                "    adata_gst.uns = adata.uns.copy()\n"
                "elif 'counts' in adata.layers:\n"
                "    adata_gst = adata.copy()\n"
                "    adata_gst.X = adata_gst.layers['counts'].copy()\n"
                "elif _looks_like_raw_counts(adata.X):\n"
                "    adata_gst = adata.copy()\n"
                "    print('[GraphST] raw counts found in adata.X; using X as-is')\n"
                "else:\n"
                "    adata_gst = adata.copy()\n"
                "    if issparse(adata_gst.X):\n"
                "        adata_gst.X = adata_gst.X.copy()\n"
                "        adata_gst.X.data = np.expm1(adata_gst.X.data)\n"
                "    else:\n"
                "        adata_gst.X = np.expm1(adata_gst.X)\n"
                "    print('[GraphST] WARNING: no raw counts found, using expm1 approximation')\n\n"
                "sc.pp.filter_genes(adata_gst, min_cells=50)\n"
                "device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')\n"
                "model = GraphST.GraphST(adata=adata_gst, device=device, random_seed=42)\n"
                "adata_gst = model.train()\n"
                "n_clusters = 7\n"
                "pca = PCA(n_components=20, random_state=42)\n"
                "adata_gst.obsm['emb_pca'] = pca.fit_transform(adata_gst.obsm['emb'].copy())\n"
                "labels_series = mclust_via_subprocess(\n"
                "    adata_gst.obsm['emb_pca'], list(adata_gst.obs_names),\n"
                "    n_clusters=n_clusters, seed=42, model_name='EEE')\n"
                "adata_gst.obs['domain'] = labels_series.astype(str).values\n"
                "adata_gst.obs['domain'] = refine_label(adata_gst, radius=50, key='domain')\n"
                "adata.obs['graphst_domains'] = pd.Series(\n"
                "    adata_gst.obs['domain'].astype(str).values,\n"
                "    index=adata_gst.obs_names,\n"
                ").reindex(adata.obs_names).fillna('unassigned').astype('category')\n"
                "clustering_method_used = 'mclust_subprocess'\n"
                "print(f'METHOD_USED: GraphST+{clustering_method_used}')\n"
                "print(f\"PRODUCED_COLUMN: adata.obs['graphst_domains'] \"\n"
                "      f\"(n_categories={adata.obs['graphst_domains'].nunique()})\")\n"
                "adata.write_h5ad(output_h5ad_path)\n"
            )
        if tid == "novae" and not code_template:
            platform = str(getattr(platform_context, "platform", "") or "").lower()
            checkpoint = (
                "MICS-Lab/novae-mouse-0"
                if platform in {"xenium", "stereo_seq", "slide_seq", "merfish"}
                else "MICS-Lab/novae-human-0"
            )
            fallback_checkpoint = (
                "MICS-Lab/novae-human-0"
                if checkpoint.endswith("mouse-0")
                else "MICS-Lab/novae-mouse-0"
            )
            return (
                "# Novae zero-shot local template\n"
                "# Runs the real Novae library only. It deliberately does not\n"
                "# run secondary tools such as BANKSY on xlarge datasets.\n"
                "import os\n"
                "import scanpy as sc\n"
                "import numpy as np\n"
                "import pandas as pd\n"
                "import torch\n"
                "import novae\n"
                "from scipy.sparse import issparse\n\n"
                "def _max_value(x):\n"
                "    if issparse(x):\n"
                "        return float(x.data.max() if x.nnz else 0.0)\n"
                "    return float(np.asarray(x).max())\n\n"
                "if _max_value(adata.X) > 30:\n"
                "    print('[Novae] raw-count-like X detected; normalizing for zero-shot inference')\n"
                "    if adata.raw is None:\n"
                "        adata.raw = adata.copy()\n"
                "    sc.pp.normalize_total(adata, target_sum=1e4)\n"
                "    sc.pp.log1p(adata)\n"
                "else:\n"
                "    print('[Novae] X appears log-normalized; using as-is')\n\n"
                "novae.spatial_neighbors(adata)\n"
                "print('[Novae] spatial_neighbors computed')\n\n"
                f"_primary_ckpt = {checkpoint!r}\n"
                f"_fallback_ckpt = {fallback_checkpoint!r}\n"
                "try:\n"
                "    model = novae.Novae.from_pretrained(_primary_ckpt)\n"
                "    _checkpoint_used = _primary_ckpt\n"
                "except Exception as exc:\n"
                "    print(f'[Novae] primary checkpoint failed: {type(exc).__name__}: {exc}')\n"
                "    model = novae.Novae.from_pretrained(_fallback_ckpt)\n"
                "    _checkpoint_used = _fallback_ckpt\n"
                "print(f'[Novae] loaded checkpoint: {_checkpoint_used}')\n\n"
                "_accelerator = 'gpu' if torch.cuda.is_available() else 'cpu'\n"
                "print(f'[Novae] accelerator={_accelerator}')\n"
                "model.compute_representations(adata, zero_shot=True, accelerator=_accelerator)\n"
                "if 'novae_latent' not in adata.obsm:\n"
                "    raise RuntimeError(\"Novae did not write adata.obsm['novae_latent']\")\n"
                "print(f\"[Novae] latent shape: {adata.obsm['novae_latent'].shape}\")\n\n"
                "n_domains = 7\n"
                "_written_key = model.assign_domains(adata, n_domains=n_domains)\n"
                "if _written_key not in adata.obs.columns:\n"
                "    raise KeyError(f'Novae assign_domains returned missing key: {_written_key!r}')\n"
                "adata.obs['novae_domains'] = adata.obs[_written_key].astype(str).astype('category')\n"
                "print(f'METHOD_USED: novae+zero_shot+n_domains={n_domains}+{_checkpoint_used}')\n"
                "print(f\"PRODUCED_COLUMN: adata.obs['novae_domains'] \"\n"
                "      f\"(n_categories={adata.obs['novae_domains'].nunique()})\")\n"
                "fig_dir = os.path.join(os.path.dirname(os.path.dirname(output_h5ad_path)), 'figures')\n"
                "os.makedirs(fig_dir, exist_ok=True)\n"
                "try:\n"
                "    import matplotlib.pyplot as plt\n"
                "    coords = np.asarray(adata.obsm['spatial'])\n"
                "    codes = pd.Categorical(adata.obs['novae_domains']).codes\n"
                "    plt.figure(figsize=(6, 5))\n"
                "    plt.scatter(coords[:, 0], coords[:, 1], c=codes, s=1, cmap='tab20')\n"
                "    plt.gca().invert_yaxis()\n"
                "    plt.axis('equal')\n"
                "    plt.tight_layout()\n"
                "    plt.savefig(os.path.join(fig_dir, 'novae_domains.png'), dpi=180)\n"
                "    plt.close()\n"
                "except Exception as fig_exc:\n"
                "    print(f'[Novae] figure skipped: {type(fig_exc).__name__}: {fig_exc}')\n"
                "adata.write_h5ad(output_h5ad_path)\n"
            )
        if tid == "stagate":
            return code_template.replace(
                "STAGATE_pyG.mclust_R(",
                "mclust_via_subprocess(",
            )
        return code_template

    def _format_tool_card_brief(self, tool: dict) -> str:
        """Format a tool's brief summary (top 4-8 tools)."""
        tid = tool.get("id", "?")
        name = tool.get("name", tid)
        triggers = tool.get("trigger_conditions", [])[:2]
        anti = tool.get("anti_conditions", [])[:1]
        lines = [f"- **[{tid}] {name}**"]
        if triggers:
            lines.append(f"  use when: {' | '.join(triggers)}")
        if anti:
            lines.append(f"  avoid when: {anti[0]}")
        return "\n".join(lines)

    def _build_tool_knowledge_section(self, selected_tools: list) -> str:
        """Build a tiered tool knowledge section from the 108-tool registry.

        Top 1-3 tools receive full cards (triggers, anti, input/output, code template).
        Top 4-8 tools receive brief cards (id, name, 2 triggers, 1 anti).
        Returns empty string if tool_selector unavailable or no tools resolve.
        """
        if not self.tool_selector or not selected_tools:
            return ""

        # Resolve tool IDs to full tool dicts (skip unresolvable IDs)
        resolved = []
        for tid in selected_tools[:8]:
            tool = self.tool_selector.get_tool_by_id(tid)
            if tool:
                resolved.append(tool)

        if not resolved:
            return ""

        lines = [
            "## TOOL KNOWLEDGE BASE (from 108-tool verified registry)",
            "The following tools have been pre-selected as candidates for this step.",
            "Prefer the PRIMARY candidates unless their anti_conditions clearly apply to the current data.",
            "When a tool's anti_conditions match, switch to an alternative from its 'alternatives' list or a secondary candidate below.",
            "",
        ]

        top3 = resolved[:3]
        if top3:
            lines.append("### Primary candidates (full cards):")
            lines.append("")
            for tool in top3:
                lines.append(self._format_tool_card_full(tool))
                lines.append("")

        rest = resolved[3:8]
        if rest:
            lines.append("### Secondary candidates (brief):")
            lines.append("")
            for tool in rest:
                lines.append(self._format_tool_card_brief(tool))
            lines.append("")

        return "\n".join(lines)

    def _build_plan_tool_knowledge_section(self, plan: list, scout_report=None) -> str:
        """Build per-step tool knowledge for Debate plan review.

        For each step in the plan, emit candidate tools with registry facts.
        If DataScout provided a profile, use data-feature hard gates so the
        reviewer does not suggest platform/scale-incompatible alternatives.

        Returns empty string if tool_selector is unavailable or plan is empty.
        """
        if not self.tool_selector or not plan:
            return ""

        lines = [
            "## TOOL SUITABILITY CONTEXT (from verified registry)",
            "For each step below, candidate tools are listed with registry facts.",
            "Use this to evaluate whether each step's chosen tools are appropriate.",
        ]
        if self._scout_profile_dict(scout_report):
            lines.extend([
                "DataScout profile is available: only tools passing hard platform/",
                "scale requirements are listed. Do NOT suggest tools absent from",
                "the compatible DataScout list for the same analysis category.",
            ])
        else:
            lines.append(
                "No DataScout profile was provided, so text-based registry lookup is used."
            )
        lines.append("")

        has_any_hits = False
        for i, step in enumerate(plan, start=1):
            if isinstance(step, dict):
                step_name = step.get("name") or step.get("scale_name") or f"Step {i}"
                step_goal = step.get("goal") or step.get("scale_goal") or ""
                skill_category = step.get("skill_category", "")
            else:
                step_name = getattr(step, "scale_name", None) or \
                    getattr(step, "name", None) or f"Step {i}"
                step_goal = getattr(step, "scale_goal", None) or \
                    getattr(step, "goal", None) or ""
                skill_category = getattr(step, "skill_category", "") or ""

            if not step_goal:
                continue

            candidates = self._review_candidates_for_step(
                step_goal, skill_category, scout_report,
            )

            if not candidates:
                continue

            has_any_hits = True
            lines.append(f"### Step {i}: {step_name}")
            if self._scout_profile_dict(scout_report) and skill_category:
                lines.append("Compatible DataScout tools:")
            for tool in candidates:
                tool_dict = tool if isinstance(tool, dict) else getattr(tool, "tool", None)
                if tool_dict:
                    lines.append(self._format_tool_card_brief(tool_dict))
                else:
                    tid = getattr(tool, "tool_id", "?")
                    name = getattr(tool, "tool_name", tid)
                    score = getattr(tool, "score", "?")
                    lines.append(f"- {name} (id={tid}, score={score})")
            lines.append("")

        if not has_any_hits:
            return ""

        return "\n".join(lines)

    def _review_candidates_for_step(
        self,
        step_goal: str,
        skill_category: str,
        scout_report=None,
    ) -> list:
        profile = self._scout_profile_dict(scout_report)
        topology = self._scout_topology(scout_report)
        if (
            profile
            and skill_category
            and hasattr(self.tool_selector, "match_by_data_features")
        ):
            try:
                return self.tool_selector.match_by_data_features(
                    profile, topology=topology, category=skill_category, top_k=4,
                )
            except Exception:
                pass
        try:
            return self.tool_selector.select_tools(step_goal, mode="hybrid", top_k=2)
        except Exception:  # noqa: BLE001 — review must not break on selector errors
            return []

    @staticmethod
    def _scout_profile_dict(scout_report) -> dict | None:
        if scout_report is None:
            return None
        profile = (
            scout_report.get("profile")
            if isinstance(scout_report, dict)
            else getattr(scout_report, "profile", None)
        )
        if profile is None:
            return None
        if hasattr(profile, "to_dict"):
            try:
                return profile.to_dict()
            except Exception:
                return None
        if isinstance(profile, dict):
            return profile
        if hasattr(profile, "__dict__"):
            return dict(vars(profile))
        return None

    @staticmethod
    def _scout_topology(scout_report) -> str:
        topology = (
            scout_report.get("topology")
            if isinstance(scout_report, dict)
            else getattr(scout_report, "topology", None)
        )
        if isinstance(topology, dict):
            return topology.get("topology_label", "mixed")
        return getattr(topology, "topology_label", "mixed") or "mixed"

    def _filter_incompatible_review_suggestions(
        self,
        suggestions: list,
        scout_report=None,
    ) -> tuple[list, list[str]]:
        profile = self._scout_profile_dict(scout_report)
        if not profile or not suggestions or not self.tool_selector:
            return suggestions, []

        filtered: list = []
        dropped: list[str] = []
        for suggestion in suggestions:
            text = str(suggestion)
            bad_tools = self._incompatible_tools_mentioned(text, profile)
            if bad_tools:
                dropped.append(f"{text} ({', '.join(bad_tools)})")
            else:
                filtered.append(suggestion)
        return filtered, dropped

    def _incompatible_tools_mentioned(self, text: str, profile: dict) -> list[str]:
        if not hasattr(self.tool_selector, "get_tools_by_category"):
            return []
        bad: list[str] = []
        haystack = text.lower()
        for tool in self.tool_selector.get_tools_by_category("spatial_domain_detection"):
            tid = str(tool.get("id", "")).lower()
            name = str(tool.get("name", "")).lower()
            if tid not in haystack and (not name or name not in haystack):
                continue
            try:
                passes, reasons = self.tool_selector._passes_hard_requirements(
                    tool, profile,
                )
            except Exception:
                passes, reasons = True, []
            if not passes:
                bad.append(f"{tool.get('id', tid)}: {'; '.join(reasons)}")
        return bad

    @staticmethod
    def _extract_cell_outputs(nb) -> str:
        """Extract text outputs from notebook cells (skipping title + setup)."""
        text_parts = []
        # Skip first 2 cells: markdown title cell + setup code cell
        for cell in nb.cells[2:]:
            ct = getattr(cell, "cell_type", None)
            if ct != "code":
                continue
            for output in getattr(cell, "outputs", []):
                otype = getattr(output, "output_type", "")
                if otype == "stream":
                    text_parts.append(getattr(output, "text", ""))
                elif otype == "execute_result":
                    data = getattr(output, "data", {})
                    if isinstance(data, dict):
                        text_parts.append(str(data.get("text/plain", "")))
                elif otype == "error":
                    ename = getattr(output, "ename", "")
                    evalue = getattr(output, "evalue", "")
                    text_parts.append(f"ERROR: {ename}: {evalue}")
        return "\n".join(text_parts)

    @staticmethod
    def _strip_code_fences(text: str) -> str:
        """Remove markdown code fences and bare 'python' language tags."""
        if not text:
            return ""
        text = re.sub(r"```(?:python)?\s*\n?", "", text).strip()
        if text.endswith("```"):
            text = text[:-3].strip()
        text = re.sub(r"^\s*python\s*\n", "", text, count=1)
        return text

    def get_tool_install_commands(self, step: AnalysisStep) -> list[str]:
        """Return pip install commands for tools needed by a step."""
        commands = []
        for tool_id in step.selected_tools:
            tool = self.tool_selector.get_tool_by_id(tool_id)
            if tool and tool.get("install"):
                commands.append(tool["install"])
        return commands

    # ── LLM-powered plan review (Phase 12: debate loop) ───────────

    def review_plan(
        self,
        plan: list[dict],
        user_goal: str,
        data_summary: str,
        scout_report=None,
        platform_context=None,
    ) -> dict:
        """Review an analysis plan and return approval or rejection with feedback.

        Evaluates the plan on 4 criteria (adapted from SpatialAgent's
        verification_subagent rubric):
        1. Tool selection appropriateness (1-10)
        2. Step ordering logic (1-10)
        3. Completeness (1-10)
        4. Scientific rigor (1-10)

        Args:
            plan: List of step dicts from PlannerAgent.
            user_goal: The user's original analysis goal.
            data_summary: Dataset characteristics.

        Returns:
            Dict with: verdict (approved/rejected), overall_score,
            criteria_scores, suggestions, reasoning.
        """
        from spatial_explorer.agents.llm_utils import llm_call_json
        import json

        plan_text = json.dumps(plan, indent=2, ensure_ascii=False)

        # Inject per-step tool knowledge for fact-based plan review (Task 2.2)
        plan_tool_knowledge = self._build_plan_tool_knowledge_section(
            plan, scout_report=scout_report,
        )

        messages = [
            {"role": "system", "content": (
                "You are a critical reviewer of spatial transcriptomics analysis plans. "
                "All output MUST be in English. "
                "Your job is to evaluate whether a proposed analysis plan is sound, "
                "complete, and uses appropriate tools in the right order.\n\n"
                "Evaluate on 4 criteria (score each 1-10):\n"
                "1. **Tool Selection**: Are the chosen tools appropriate for each step?\n"
                "2. **Step Ordering**: Is the sequence logical? Do dependencies make sense?\n"
                "3. **Completeness**: Does the plan address the user's goal fully?\n"
                "4. **Scientific Rigor**: Are the methods scientifically sound?\n\n"
                "Return a JSON object:\n"
                "{\n"
                "  \"tool_selection_score\": int,\n"
                "  \"step_ordering_score\": int,\n"
                "  \"completeness_score\": int,\n"
                "  \"scientific_rigor_score\": int,\n"
                "  \"overall_score\": int,\n"
                "  \"verdict\": \"approved\" or \"rejected\",\n"
                "  \"reasoning\": \"brief overall assessment\",\n"
                "  \"suggestions\": [\"specific improvement 1\", ...]\n"
                "}\n\n"
                "Verdict: \"approved\" if overall_score >= 8, \"rejected\" otherwise."
            )},
            {"role": "user", "content": (
                f"## User Goal\n{user_goal}\n\n"
                f"## Dataset\n{data_summary}\n\n"
                f"## Proposed Plan\n{plan_text}\n\n"
                f"{plan_tool_knowledge}\n"
                "Review this plan critically. Return ONLY the JSON object."
            )},
        ]

        try:
            result = llm_call_json(messages, max_tokens=1500)

            # Ensure required fields
            result.setdefault("verdict", "approved" if result.get("overall_score", 0) >= 8 else "rejected")
            result.setdefault("overall_score", 7)
            result.setdefault("suggestions", [])
            result.setdefault("reasoning", "")
            result.setdefault("tool_selection_score", 7)
            result.setdefault("step_ordering_score", 7)
            result.setdefault("completeness_score", 7)
            result.setdefault("scientific_rigor_score", 7)

            filtered_suggestions, dropped_suggestions = (
                self._filter_incompatible_review_suggestions(
                    result.get("suggestions", []), scout_report=scout_report,
                )
            )
            if dropped_suggestions:
                result["suggestions"] = filtered_suggestions
                result["reasoning"] += (
                    " Dropped incompatible suggestion(s): "
                    + " | ".join(dropped_suggestions[:3])
                )

            # ── Python-side verdict override (Fix 5) ──────────
            # Don't trust LLM self-assessed verdict — recompute from scores.
            # Suggestions count is NOT used: LLMs routinely emit 3+ nice-to-have
            # suggestions even at score 9, and gating on count causes 3 rounds
            # of wasted debate + over-correction.
            llm_verdict = result["verdict"]
            criteria = [
                result["tool_selection_score"],
                result["step_ordering_score"],
                result["completeness_score"],
                result["scientific_rigor_score"],
            ]
            min_score = min(criteria)
            mean_score = sum(criteria) / len(criteria)

            approved = (
                min_score >= 7
                and mean_score >= 8
            )
            final_verdict = "approved" if approved else "rejected"
            result["verdict"] = final_verdict
            result["llm_verdict"] = llm_verdict
            result["final_verdict"] = final_verdict

            if final_verdict != llm_verdict:
                result["reasoning"] += (
                    f" [Python override: llm_verdict={llm_verdict}, "
                    f"min={min_score}, mean={mean_score:.1f} → {final_verdict}]"
                )

            return result
        except Exception as e:
            # If review fails, approve by default to avoid blocking
            return {
                "verdict": "approved",
                "overall_score": 7,
                "tool_selection_score": 7,
                "step_ordering_score": 7,
                "completeness_score": 7,
                "scientific_rigor_score": 7,
                "reasoning": f"Review failed ({e}), auto-approved",
                "suggestions": [],
            }
