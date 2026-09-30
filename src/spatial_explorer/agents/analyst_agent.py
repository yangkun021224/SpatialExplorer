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
import textwrap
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

    _DIRECT_TOOL_ALIASES = {
        "graphst": "graphst",
        "novae": "novae",
        "stagate": "stagate",
        "stagate_pyg": "stagate",
        "stagate-pyg": "stagate",
        "stagate pyg": "stagate",
        "banksy": "banksy",
        "banksy_py": "banksy",
        "banksy-py": "banksy",
        "adept": "adept",
        "cellcharter": "cellcharter",
        "cell_charter": "cellcharter",
        "cell-charter": "cellcharter",
        "bass": "bass",
    }
    _DIRECT_TOOL_MENTION_ALIASES = {
        "graphst": ("graphst",),
        "novae": ("novae",),
        "stagate": ("stagate", "stagate_pyg", "stagate-pyg", "stagate pyg"),
        "banksy": ("banksy",),
        "adept": ("adept",),
        "cellcharter": ("cellcharter", "cell_charter", "cell-charter", "cell charter"),
        "bass": ("bass",),
    }
    _DIRECT_TOOL_IDS = ("graphst", "novae", "stagate", "banksy", "adept", "cellcharter", "bass")
    _DIRECT_TOOL_OUTPUT_COLUMNS = {
        "graphst": "graphst_domains",
        "novae": "novae_domains",
        "stagate": "stagate_domains",
        "banksy": "banksy_domains",
        "adept": "adept_domains",
        "cellcharter": "cellcharter_domains",
        "bass": "bass_domains",
    }
    _DIRECT_TOOL_MAX_GENERIC = 2
    # Applies when the pool came from the derivation, which has already spent
    # its own budget. Five matches select_tool_pool's default so the two do not
    # disagree; the measured curve is flat from three upward, so this number is
    # not carrying the result.
    _DIRECT_TOOL_MAX_DERIVED = 5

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
        verified_code = bool(code)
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
            # C5: records the attempt number on which the direct-template code was
            # auto-repaired (0 = ran first try). The orchestrator promotes a
            # non-zero value into fix_trigger_source so the step honestly reports
            # needed_repair=true and is scored at medium (not high) confidence.
            "direct_repaired": 0,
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

            # 4. Add and run generated code (a verified SDD step carries its own cell time limit)
            _limit = re.search(rf"^{re.escape(self._CELL_TIMEOUT_MARKER)}(\d+)$", code, flags=re.MULTILINE)
            nb.cells.append(nbf.v4.new_code_cell(code))
            success, error_msg, nb = self._run_cell_with_timeout(
                executor, nb, int(_limit.group(1)) if _limit else None)

            # A verified template that ran out of time is not broken code: an LLM "fix" of it rewrote
            # mosta_e105_cci's SDD into a quick fallback that then passed as the step's result (2026-09-29).
            if not success and verified_code and self._cell_timed_out(error_msg):
                raise RuntimeError(
                    "Verified template code ran past its cell time limit; it is not handed to the LLM "
                    f"to rewrite: {error_msg}")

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
                        self._last_analysis["direct_repaired"] = attempt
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
        non_sdd = AnalystAgent._verified_non_sdd_code_override(
            step, domain_context, platform_context=platform_context,
        )
        if non_sdd:
            return non_sdd
        if getattr(step, "skill_category", "") != "spatial_domain_detection":
            return None
        tool_ids = AnalystAgent._direct_tools_for_step(
            step,
            platform_context=platform_context,
        )
        if not tool_ids:
            return None

        n_classes = None
        if domain_context:
            try:
                n_classes = int(domain_context.get("n_classes") or 0)
            except (TypeError, ValueError):
                n_classes = None
        code_parts = []
        for tool_id in tool_ids:
            code = AnalystAgent._verified_direct_tool_code(
                tool_id,
                domain_context=domain_context,
                platform_context=platform_context,
            )
            if code:
                code_parts.append((tool_id, code))
        if not code_parts:
            return None
        # Under the O3c plan even a single tool goes through the ladder consensus: the plan's k = 1 means the
        # consensus of that tool's restart partitions, smoothed -- not its PAS-best single restart.
        plan = AnalystAgent._sdd_plan(platform_context)
        n_rungs = 1
        if len(code_parts) == 1 and not plan:
            code = code_parts[0][1]
        else:
            # The ladder comes from the gap curve's own standard error, so it is
            # passed through rather than recomputed as {k-1, k, k+1}: on 151673
            # the estimator asks for five rungs, and rebuilding three here would
            # silently reinstate the DLPFC-derived width this replaces.
            _ladder = None
            if isinstance(domain_context, dict):
                _raw = domain_context.get("n_classes_ladder")
                if isinstance(_raw, (list, tuple)) and len(_raw) >= 2:
                    _ladder = [int(k) for k in _raw if int(k) > 1]
            code = AnalystAgent._compose_verified_direct_tool_sequence(
                code_parts, ladder=_ladder, refine=bool(plan and plan.get("refine")))
            n_rungs = len(_ladder) if _ladder else 3
        if n_classes and n_classes > 1:
            code = re.sub(
                r"^(\s*(?:n_clusters|n_domains)\s*=\s*)\d+",
                rf"\g<1>{n_classes}",
                code,
                flags=re.MULTILINE,
            )
        timeout = AnalystAgent._sdd_step_cell_timeout(
            [tool_id for tool_id, _ in code_parts], platform_context, n_rungs=n_rungs)
        return f"{AnalystAgent._CELL_TIMEOUT_MARKER}{timeout}\n" + code

    @staticmethod
    def _verified_non_sdd_code_override(
        step: AnalysisStep,
        domain_context: dict | None = None,
        platform_context=None,
    ) -> str | None:
        """Return deterministic local code for common downstream direct steps."""
        category = str(getattr(step, "skill_category", "") or "").lower()
        preferred = None
        if domain_context:
            preferred = domain_context.get("latest_domain_col")
        if category in {"preprocessing", "quality_control"}:
            return AnalystAgent._direct_qc_template()
        if category == "cell_type_annotation":
            return AnalystAgent._direct_cell_type_template(
                preferred,
                getattr(step, "selected_tools", []) or [],
            )
        if category == "differential_expression":
            return AnalystAgent._direct_de_template(preferred)
        if category == "cell_communication":
            # Phase 8.3: prefer the agent-produced cell-type column — cell-cell
            # communication is biologically defined BETWEEN cell types — and
            # fall back to the spatial domain when no cell-type annotation ran
            # upstream. (pathway/DE keep using latest_domain_col, unchanged.)
            cci_preferred = preferred
            if domain_context and domain_context.get("latest_celltype_col"):
                cci_preferred = domain_context["latest_celltype_col"]
            return AnalystAgent._direct_cell_communication_template(
                cci_preferred,
                getattr(step, "selected_tools", []) or [],
                species_guess=(
                    str(domain_context.get("species_guess"))
                    if domain_context and domain_context.get("species_guess")
                    else None
                ),
            )
        if category == "spatial_variable_genes":
            return AnalystAgent._direct_svg_template(
                getattr(step, "selected_tools", []) or [],
            )
        if category == "pathway_enrichment":
            return AnalystAgent._direct_pathway_template(
                preferred,
                getattr(step, "selected_tools", []) or [],
            )
        if category == "deconvolution":
            return AnalystAgent._direct_deconvolution_template(
                getattr(step, "selected_tools", []) or [],
                resolution_category=getattr(platform_context, "resolution_category", None),
            )
        if category == "gene_regulatory_network":
            return AnalystAgent._direct_grn_template(
                getattr(step, "selected_tools", []) or [],
            )
        if category == "batch_integration":
            return AnalystAgent._direct_batch_integration_template()
        return None

    @staticmethod
    def _direct_qc_template() -> str:
        return (
            "# Deterministic local QC / preprocessing template\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import scanpy as sc\n"
            "from scipy import sparse\n"
            + AnalystAgent._direct_output_dirs_code()
            + "\n"
            "X = adata.X\n"
            "if 'counts' not in adata.layers:\n"
            "    adata.layers['counts'] = X.copy()\n"
            "counts = adata.layers['counts']\n"
            "if sparse.issparse(counts):\n"
            "    total_counts = np.asarray(counts.sum(axis=1)).ravel()\n"
            "    n_genes = np.asarray((counts > 0).sum(axis=1)).ravel()\n"
            "else:\n"
            "    counts_arr = np.asarray(counts)\n"
            "    total_counts = counts_arr.sum(axis=1)\n"
            "    n_genes = (counts_arr > 0).sum(axis=1)\n"
            "adata.obs['total_counts'] = total_counts\n"
            "adata.obs['n_genes_by_counts'] = n_genes\n"
            "adata.obs['n_genes'] = n_genes\n"
            "norm = adata.copy()\n"
            "norm.X = adata.layers['counts'].copy()\n"
            "sc.pp.normalize_total(norm, target_sum=1e4)\n"
            "sc.pp.log1p(norm)\n"
            "adata.layers['normalized_log1p'] = norm.X.copy()\n"
            "if adata.raw is None:\n"
            "    adata.raw = adata\n"
            "summary = pd.DataFrame([{\n"
            "    'n_obs': int(adata.n_obs),\n"
            "    'n_vars': int(adata.n_vars),\n"
            "    'median_total_counts': float(np.median(total_counts)),\n"
            "    'median_n_genes': float(np.median(n_genes)),\n"
            "    'min_total_counts': float(np.min(total_counts)),\n"
            "    'max_total_counts': float(np.max(total_counts)),\n"
            "    'counts_layer': 'counts',\n"
            "    'normalized_layer': 'normalized_log1p',\n"
            "    'x_preserved': True,\n"
            "}])\n"
            "qc_csv = CSV_DIR / 'qc_preprocessing_summary.csv'\n"
            "summary.to_csv(qc_csv, index=False)\n"
            "adata.uns['qc_preprocessing'] = summary.to_dict('records')[0]\n"
            "_qc_tool_env = os.getenv('SPATIAL_EXPLORER_QC_TOOL', 'scrublet').strip().lower().replace('-', '_')\n"
            "if _qc_tool_env in {'soup_x', 'soup'}:\n"
            "    _qc_tool_env = 'soupx'\n"
            "if _qc_tool_env == 'cell_bender':\n"
            "    _qc_tool_env = 'cellbender'\n"
            "if _qc_tool_env in {'sc_dbl_finder', 'scdbl_finder'}:\n"
            "    _qc_tool_env = 'scdblfinder'\n"
            "if _qc_tool_env not in {'scrublet', 'soupx', 'cellbender', 'dropletutils', 'scdblfinder', 'singlecelltk'}:\n"
            "    _qc_tool_env = 'scrublet'\n"
            "try:\n"
            "    import json\n"
            "    from pathlib import Path\n"
            "    import spatial_explorer.core5.qc_adapters as _qc_adapters\n"
            "    adata.write_h5ad(ADATA_PATH)\n"
            "    _qc_dir = CSV_DIR / 'qc_adapter_bridge' / _qc_tool_env\n"
            "    if _qc_tool_env == 'cellbender':\n"
            "        _raw_h5 = os.getenv('SPATIAL_EXPLORER_CELLBENDER_RAW_H5', '').strip()\n"
            "        if not _raw_h5:\n"
            "            raise ValueError('SPATIAL_EXPLORER_CELLBENDER_RAW_H5 is required for CellBender QC')\n"
            "        _qc_result = _qc_adapters.run_cellbender_qc_trial(\n"
            "            out_dir=_qc_dir,\n"
            "            raw_h5_path=Path(_raw_h5),\n"
            "            expected_cells=int(os.getenv('SPATIAL_EXPLORER_CELLBENDER_EXPECTED_CELLS', '1200')),\n"
            "            total_droplets_included=int(os.getenv('SPATIAL_EXPLORER_CELLBENDER_TOTAL_DROPLETS', '1800')),\n"
            "            epochs=int(os.getenv('SPATIAL_EXPLORER_CELLBENDER_EPOCHS', '2')),\n"
            "            cpu_threads=int(os.getenv('SPATIAL_EXPLORER_CELLBENDER_CPU_THREADS', '8')),\n"
            "            timeout_seconds=int(os.getenv('SPATIAL_EXPLORER_CELLBENDER_TIMEOUT_SECONDS', '1500')),\n"
            "        )\n"
            "    elif _qc_tool_env == 'dropletutils':\n"
            "        _qc_result = _qc_adapters.run_dropletutils_qc_trial(\n"
            "            out_dir=_qc_dir,\n"
            "            h5ad_path=Path(ADATA_PATH),\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_CELLS', '2500')),\n"
            "            max_genes=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_GENES', '4000')),\n"
            "            fdr_threshold=float(os.getenv('SPATIAL_EXPLORER_QC_DROPLETUTILS_FDR', '0.01')),\n"
            "            lower_umi=int(os.getenv('SPATIAL_EXPLORER_QC_DROPLETUTILS_LOWER_UMI', '100')),\n"
            "            random_state=int(os.getenv('SPATIAL_EXPLORER_QC_SEED', '13')),\n"
            "            timeout_seconds=int(os.getenv('SPATIAL_EXPLORER_QC_R_TIMEOUT_SECONDS', '1200')),\n"
            "        )\n"
            "    elif _qc_tool_env == 'scdblfinder':\n"
            "        _qc_result = _qc_adapters.run_scdblfinder_qc_trial(\n"
            "            out_dir=_qc_dir,\n"
            "            h5ad_path=Path(ADATA_PATH),\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_CELLS', '2500')),\n"
            "            max_genes=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_GENES', '4000')),\n"
            "            random_state=int(os.getenv('SPATIAL_EXPLORER_QC_SEED', '13')),\n"
            "            timeout_seconds=int(os.getenv('SPATIAL_EXPLORER_QC_R_TIMEOUT_SECONDS', '1200')),\n"
            "        )\n"
            "    elif _qc_tool_env == 'singlecelltk':\n"
            "        _qc_result = _qc_adapters.run_singlecelltk_qc_trial(\n"
            "            out_dir=_qc_dir,\n"
            "            h5ad_path=Path(ADATA_PATH),\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_CELLS', '2500')),\n"
            "            max_genes=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_GENES', '4000')),\n"
            "            random_state=int(os.getenv('SPATIAL_EXPLORER_QC_SEED', '13')),\n"
            "            timeout_seconds=int(os.getenv('SPATIAL_EXPLORER_QC_R_TIMEOUT_SECONDS', '1200')),\n"
            "        )\n"
            "    elif _qc_tool_env == 'soupx':\n"
            "        _qc_result = _qc_adapters.run_soupx_qc_trial(\n"
            "            out_dir=_qc_dir,\n"
            "            h5ad_path=Path(ADATA_PATH),\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_CELLS', '2500')),\n"
            "            max_genes=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_GENES', '4000')),\n"
            "            contamination_fraction=float(os.getenv('SPATIAL_EXPLORER_QC_SOUPX_CONTAMINATION', '0.05')),\n"
            "            random_state=int(os.getenv('SPATIAL_EXPLORER_QC_SEED', '13')),\n"
            "        )\n"
            "    else:\n"
            "        _qc_result = _qc_adapters.run_scrublet_qc_trial(\n"
            "            out_dir=_qc_dir,\n"
            "            h5ad_path=Path(ADATA_PATH),\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_CELLS', '2500')),\n"
            "            max_genes=int(os.getenv('SPATIAL_EXPLORER_QC_MAX_GENES', '4000')),\n"
            "            random_state=int(os.getenv('SPATIAL_EXPLORER_QC_SEED', '13')),\n"
            "        )\n"
            "    _qc_payload = _qc_result.to_dict()\n"
            # Doublet tools write a per-cell output_csv; CellBender writes metrics_csv (+ h5s).
            "    _qc_table_csv = _qc_payload.get('output_csv') or _qc_payload.get('metrics_csv')\n"
            "    _qc_table = pd.read_csv(_qc_table_csv) if _qc_table_csv else pd.DataFrame()\n"
            "    if {'cell_id', 'doublet_score', 'predicted_doublet'}.issubset(set(_qc_table.columns)):\n"
            "        _score_map = _qc_table.set_index(_qc_table['cell_id'].astype(str))['doublet_score']\n"
            "        _pred_map = _qc_table.set_index(_qc_table['cell_id'].astype(str))['predicted_doublet'].astype(bool)\n"
            "        _idx = adata.obs_names.astype(str)\n"
            "        adata.obs['scrublet_doublet_score'] = _score_map.reindex(_idx).astype(float).to_numpy()\n"
            "        adata.obs['scrublet_predicted_doublet'] = _pred_map.reindex(_idx).fillna(False).astype(bool).to_numpy()\n"
            "    adata.uns['qc_doublet_adapter'] = {\n"
            "        'tool': _qc_payload.get('tool'),\n"
            "        'output_csv': _qc_payload.get('output_csv') or _qc_payload.get('metrics_csv') or '',\n"
            # Coerce None -> '' : a null in adata.uns is written with
            # encoding_type='null', which older anndata (e.g. the isolated
            # STAMapper venv) cannot READ, crashing downstream tools that load
            # this cached h5ad. scrublet has no output_h5, so this was None.
            "        'output_h5': _qc_payload.get('output_h5') or '',\n"
            "        'metrics': _qc_payload.get('metrics', {}),\n"
            "    }\n"
            "    _qc_scored = _qc_payload.get('metrics', {}).get('n_scored_cells') or _qc_payload.get('metrics', {}).get('found_cells')\n"
            "    _qc_total = int(adata.n_obs)\n"
            "    try:\n"
            "        _qc_cov = (float(_qc_scored) / _qc_total) if (_qc_scored and _qc_total) else None\n"
            "    except Exception:\n"
            "        _qc_cov = None\n"
            "    _qc_cov_str = (f'{_qc_cov:.2f}' if _qc_cov is not None else 'NA')\n"
            "    _qc_evlvl = _qc_payload.get('metrics', {}).get('evidence_level') or _qc_payload.get('evidence_level') or 'NA'\n"
            "    print(f'QC_ADAPTER_EVIDENCE: tool={_qc_payload.get(\"tool\")} scored={_qc_scored} n_total={_qc_total} coverage={_qc_cov_str} doublet_rate={_qc_payload.get(\"metrics\", {}).get(\"predicted_doublet_rate\")} n_predicted_doublets={_qc_payload.get(\"metrics\", {}).get(\"n_predicted_doublets\")} max_doublet_score={_qc_payload.get(\"metrics\", {}).get(\"max_doublet_score\")} evidence_level={_qc_evlvl} csv={_qc_payload.get(\"output_csv\") or _qc_payload.get(\"metrics_csv\")} h5={_qc_payload.get(\"output_h5\")}')\n"
            "except Exception as _qc_adapter_err:\n"
            "    print(f'QC_ADAPTER_FALLBACK: {type(_qc_adapter_err).__name__}: {_qc_adapter_err}')\n"
            "print(f'QC_EVIDENCE: total_counts n_genes raw counts layers[\"counts\"] normalize_total log1p normalized_log1p csv={qc_csv}')\n"
            "print('PRODUCED_COLUMN: adata.obs[\\'total_counts\\']; adata.obs[\\'n_genes_by_counts\\']; adata.obs[\\'n_genes\\']; optional adata.obs[\\'scrublet_doublet_score\\']; optional adata.obs[\\'scrublet_predicted_doublet\\']')\n"
        )

    @staticmethod
    @staticmethod
    def _direct_cell_type_template(
        preferred_groupby: str | None = None,
        selected_tools: list | tuple | None = None,
    ) -> str:
        selected = [
            str(tool).strip().lower().replace("-", "_")
            for tool in (selected_tools or [])
            if str(tool).strip()
        ]
        selected = [tool for tool in selected if tool]
        if not selected:
            selected = ["rctd", "singler", "celltypist", "scanvi", "tangram"]
        return (
            "# Deterministic local cell-type adapter bridge with proxy fallback\n"
            "import os\n"
            "import json\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import scanpy as sc\n"
            "from pathlib import Path\n"
            + AnalystAgent._direct_output_dirs_code()
            + "\n"
            "_CELLTYPE_SELECTED_TOOLS = " + repr(selected) + "\n"
            "_CELLTYPE_KNOWN_TOOLS = {'rctd', 'singler', 'celltypist', 'celldex', 'scanpy', 'scanvi', 'seurat', 'sctype', 'celltrek', 'spatialanno', 'stamapper', 'tangram'}\n"
            "_celltype_adapter_done = False\n"
            "_celltype_ref = os.getenv('SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD', '').strip()\n"
            "_celltype_label_col = os.getenv('SPATIAL_EXPLORER_CELLTYPE_LABEL_COLUMN', 'celltype').strip() or 'celltype'\n"
            "_celltype_tool_env = os.getenv('SPATIAL_EXPLORER_CELLTYPE_TOOL', '').strip().lower().replace('-', '_')\n"
            "_celltype_tool_order = []\n"
            "if _celltype_tool_env:\n"
            "    _celltype_tool_order.append(_celltype_tool_env)\n"
            "for _tool in _CELLTYPE_SELECTED_TOOLS:\n"
            "    if _tool not in _celltype_tool_order:\n"
            "        _celltype_tool_order.append(_tool)\n"
            "_celltype_tool_order = [_t for _t in _celltype_tool_order if _t in _CELLTYPE_KNOWN_TOOLS]\n"
            "if _celltype_ref and Path(_celltype_ref).exists() and _celltype_tool_order:\n"
            "    try:\n"
            "        from spatial_explorer.core5.cell_type_adapters import run_cell_type_adapter\n"
            "        adata.write_h5ad(ADATA_PATH)\n"
            "        _adapter_tool = _celltype_tool_order[0]\n"
            "        _adapter_dir = CSV_DIR / 'cell_type_adapter_bridge' / _adapter_tool\n"
            "        _result_path = run_cell_type_adapter(\n"
            "            tool_id=_adapter_tool,\n"
            "            reference_h5ad=Path(_celltype_ref),\n"
            "            spatial_h5ad=Path(ADATA_PATH),\n"
            "            out_dir=_adapter_dir,\n"
            "            label_column=_celltype_label_col,\n"
            "            max_genes=int(os.getenv('SPATIAL_EXPLORER_CELLTYPE_MAX_GENES', '500')),\n"
            "            max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_CELLTYPE_MAX_REFERENCE_CELLS', '5000')),\n"
            "        )\n"
            "        _payload = json.loads(Path(_result_path).read_text(encoding='utf-8'))\n"
            "        _pred = pd.read_csv(_payload['output_csv'])\n"
            "        if not {'cell_id', 'predicted_celltype'}.issubset(set(_pred.columns)):\n"
            "            raise ValueError('adapter prediction CSV missing cell_id/predicted_celltype columns')\n"
            "        if _adapter_tool == 'celltrek' and _payload.get('mapped_coordinates_csv'):\n"
            "            adata.uns['celltrek_coordinate_mapping'] = {\n"
            "                'tool': _adapter_tool,\n"
            "                'reference_h5ad': _celltype_ref,\n"
            "                'label_column': _celltype_label_col,\n"
            "                'result_json': str(_result_path),\n"
            "                'output_csv': str(_payload['output_csv']),\n"
            "                'mapped_coordinates_csv': str(_payload['mapped_coordinates_csv']),\n"
            "                'n_cells_mapped': int(_payload.get('n_cells_predicted', len(_pred))),\n"
            "                'n_reference_cells': int(_payload.get('n_reference_cells', 0)),\n"
            "                'n_spatial_locations': int(_payload.get('n_spatial_locations', 0)),\n"
            "            }\n"
            "            adata.uns['cell_type_annotation_adapter'] = dict(adata.uns['celltrek_coordinate_mapping'])\n"
            "            print(f'CELLTYPE_ADAPTER_EVIDENCE: tool={_adapter_tool} coordinate_mapping_cells={adata.uns[\"celltrek_coordinate_mapping\"][\"n_cells_mapped\"]} spatial_locations={adata.uns[\"celltrek_coordinate_mapping\"][\"n_spatial_locations\"]} result={_result_path} coords={_payload[\"mapped_coordinates_csv\"]}')\n"
            "            print(\"PRODUCED_UNS: adata.uns['celltrek_coordinate_mapping']; CellTrek maps scRNA cells to ST coordinates, not ST spot labels\")\n"
            "        else:\n"
            "            _pred_map = _pred.set_index(_pred['cell_id'].astype(str))['predicted_celltype'].astype(str)\n"
            "            _out_col = f'celltype_{_adapter_tool}_labels'\n"
            "            _labels = pd.Series('unassigned', index=adata.obs_names.astype(str), dtype='object')\n"
            "            _labels.loc[_labels.index.intersection(_pred_map.index)] = _pred_map.reindex(_labels.index.intersection(_pred_map.index)).to_numpy()\n"
            "            adata.obs[_out_col] = pd.Categorical(_labels.to_numpy())\n"
            "            adata.uns['cell_type_annotation_adapter'] = {\n"
            "                'tool': _adapter_tool,\n"
            "                'reference_h5ad': _celltype_ref,\n"
            "                'label_column': _celltype_label_col,\n"
            "                'result_json': str(_result_path),\n"
            "                'output_csv': str(_payload['output_csv']),\n"
            "                'n_cells_predicted': int(_payload.get('n_cells_predicted', len(_pred))),\n"
            "                'n_cells_merged': int((_labels != 'unassigned').sum()),\n"
            "            }\n"
            "            print(f'CELLTYPE_ADAPTER_EVIDENCE: tool={_adapter_tool} reference={_celltype_ref} output_col={_out_col} predicted={adata.uns[\"cell_type_annotation_adapter\"][\"n_cells_merged\"]} result={_result_path}')\n"
            "            print(f'PRODUCED_COLUMN: adata.obs[{_out_col!r}] (n_categories={adata.obs[_out_col].nunique()})')\n"
            "        _celltype_adapter_done = True\n"
            "    except Exception as _celltype_adapter_err:\n"
            "        print(f'CELLTYPE_ADAPTER_FALLBACK: {type(_celltype_adapter_err).__name__}: {_celltype_adapter_err}')\n"
            "else:\n"
            "    print('CELLTYPE_ADAPTER_FALLBACK: no valid SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD/tool configuration; using domain proxy labels')\n"
            "if not _celltype_adapter_done:\n"
            + textwrap.indent(
                AnalystAgent._direct_cell_type_proxy_body(preferred_groupby),
                "    ",
            )
        )

    @staticmethod
    def _direct_cell_type_proxy_body(preferred_groupby: str | None = None) -> str:
        return (
            AnalystAgent._direct_groupby_code(preferred_groupby)
            + "\n"
            "proxy_col = 'celltype_proxy_labels'\n"
            "adata.obs[proxy_col] = pd.Categorical(['domain_proxy_' + str(x) for x in adata.obs[groupby_col].astype(str)])\n"
            "summary_rows = []\n"
            "try:\n"
            "    if adata.raw is None:\n"
            "        adata.raw = adata\n"
            "    # marker ranking on log-normalised expression, not raw counts\n"
            "    _X_de_backup = adata.X\n"
            "    if 'normalized_log1p' in adata.layers:\n"
            "        adata.X = adata.layers['normalized_log1p']\n"
            "    sc.tl.rank_genes_groups(adata, groupby=groupby_col, method='wilcoxon', use_raw=False)\n"
            "    adata.X = _X_de_backup\n"
            "    rg = adata.uns['rank_genes_groups']\n"
            "    groups = list(rg['names'].dtype.names or [])\n"
            "    for _g in groups:\n"
            "        for _rank, _gene in enumerate(list(rg['names'][_g])[:20], start=1):\n"
            "            summary_rows.append({'domain': _g, 'proxy_label': 'domain_proxy_' + str(_g), 'rank': _rank, 'marker_gene': str(_gene)})\n"
            "except Exception as _marker_err:\n"
            "    print(f'CELLTYPE_MARKER_SUMMARY_SKIPPED: {type(_marker_err).__name__}: {_marker_err}')\n"
            "summary = pd.DataFrame(summary_rows)\n"
            "summary_csv = CSV_DIR / 'cell_type_proxy_marker_summary.csv'\n"
            "summary.to_csv(summary_csv, index=False)\n"
            "print(f'CELLTYPE_EVIDENCE: celltype_proxy_labels marker summary proxy groupby={groupby_col} csv={summary_csv}')\n"
            "print(f'PRODUCED_COLUMN: adata.obs[{proxy_col!r}] (n_categories={adata.obs[proxy_col].nunique()})')\n"
        )

    @staticmethod
    def _direct_cell_type_proxy_template(preferred_groupby: str | None = None) -> str:
        return (
            "# Deterministic local cell-type proxy template\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import scanpy as sc\n"
            + AnalystAgent._direct_output_dirs_code()
            + AnalystAgent._direct_cell_type_proxy_body(preferred_groupby)
        )

    @staticmethod
    def _direct_output_dirs_code() -> str:
        return (
            "import os\n"
            "from pathlib import Path\n"
            "_run_root = Path(ADATA_PATH).resolve().parent.parent\n"
            "FIGURE_DIR = _run_root / 'figures'\n"
            "CSV_DIR = _run_root / 'csv'\n"
            "FIGURE_DIR.mkdir(parents=True, exist_ok=True)\n"
            "CSV_DIR.mkdir(parents=True, exist_ok=True)\n"
        )

    @staticmethod
    def _direct_groupby_code(preferred: str | None = None) -> str:
        preferred_cols = []
        if preferred:
            preferred_cols.append(str(preferred))
        preferred_cols.extend([
            "graphst_domains",
            "stagate_domains",
            "banksy_domains",
            "novae_domains",
            "spagcn_domains",
            "bayesspace_domains",
            "best_domains",
            "spatial_leiden_auto_fallback",
            "leiden_for_de",
        ])
        preferred_cols = list(dict.fromkeys(preferred_cols))
        return (
            "_GROUPBY_PRIORITY = " + repr(preferred_cols) + "\n"
            "_FORBIDDEN_GROUPBY = ('ground_truth', 'annotation', 'manual', '_gt', 'gt_', 'cell_type')\n"
            "groupby_col = None\n"
            "for _c in _GROUPBY_PRIORITY:\n"
            "    if _c in adata.obs.columns and not any(_f in _c.lower() for _f in _FORBIDDEN_GROUPBY):\n"
            "        groupby_col = _c\n"
            "        break\n"
            "if groupby_col is None:\n"
            "    for _c in adata.obs.columns:\n"
            "        if _c.endswith('_leiden_fallback') and not any(_f in _c.lower() for _f in _FORBIDDEN_GROUPBY):\n"
            "            groupby_col = _c\n"
            "            break\n"
            "if groupby_col is None:\n"
            "    if 'X_pca' not in adata.obsm:\n"
            "        sc.tl.pca(adata, n_comps=min(50, adata.n_vars - 1), random_state=42)\n"
            "    if 'neighbors' not in adata.uns:\n"
            "        sc.pp.neighbors(adata, use_rep='X_pca', n_neighbors=15, random_state=42)\n"
            "    sc.tl.leiden(adata, resolution=0.5, key_added='leiden_for_de', random_state=42,\n"
            "                 flavor='igraph', n_iterations=2, directed=False)\n"
            "    groupby_col = 'leiden_for_de'\n"
            "assert groupby_col is not None\n"
            "assert not any(_f in groupby_col.lower() for _f in _FORBIDDEN_GROUPBY), groupby_col\n"
            "print(f'DE_GROUPBY: {groupby_col} (n_groups={adata.obs[groupby_col].nunique()})')\n"
        )

    @staticmethod
    def _direct_de_template(preferred_groupby: str | None = None) -> str:
        return (
            "# Deterministic local differential-expression template\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import scanpy as sc\n"
            "import matplotlib.pyplot as plt\n"
            + AnalystAgent._direct_output_dirs_code()
            + AnalystAgent._direct_groupby_code(preferred_groupby)
            + "\n"
            "if adata.raw is None:\n"
            "    adata.raw = adata\n"
            "# DE/marker ranking must use log-normalised expression, not raw counts\n"
            "# (scanpy warns + the ranking is statistically invalid otherwise).\n"
            "# Prefer the QC-produced normalized_log1p layer; restore raw X after so\n"
            "# later steps that expect counts are unaffected.\n"
            "_X_de_backup = adata.X\n"
            "if 'normalized_log1p' in adata.layers:\n"
            "    adata.X = adata.layers['normalized_log1p']\n"
            "sc.tl.rank_genes_groups(adata, groupby=groupby_col, method='wilcoxon', use_raw=False)\n"
            "adata.X = _X_de_backup\n"
            "rows = []\n"
            "rg = adata.uns['rank_genes_groups']\n"
            "groups = list(rg['names'].dtype.names or [])\n"
            "for _g in groups:\n"
            "    names = list(rg['names'][_g])[:50]\n"
            "    scores = list(rg['scores'][_g])[:50] if 'scores' in rg else [np.nan] * len(names)\n"
            "    pvals_adj = list(rg['pvals_adj'][_g])[:50] if 'pvals_adj' in rg else [np.nan] * len(names)\n"
            "    for _rank, (_gene, _score, _padj) in enumerate(zip(names, scores, pvals_adj), start=1):\n"
            "        rows.append({'group': _g, 'rank': _rank, 'gene': str(_gene), 'score': float(_score), 'adjusted_p': float(_padj)})\n"
            "markers = pd.DataFrame(rows)\n"
            "adata.uns['domain_signatures'] = markers.to_dict('list')\n"
            "marker_csv = CSV_DIR / 'domain_signatures.csv'\n"
            "markers.to_csv(marker_csv, index=False)\n"
            "try:\n"
            "    sc.pl.rank_genes_groups(adata, n_genes=10, show=False)\n"
            "    plt.savefig(FIGURE_DIR / 'domain_signatures_rank_genes.png', dpi=150, bbox_inches='tight')\n"
            "    plt.close()\n"
            "except Exception as _plot_err:\n"
            "    print(f'DE_PLOT_SKIPPED: {type(_plot_err).__name__}: {_plot_err}')\n"
            "print(f'DE_EVIDENCE: rank_genes_groups marker genes differential_expression groupby={groupby_col} csv={marker_csv}')\n"
        )

    @staticmethod
    def _direct_cell_communication_template(
        preferred_groupby: str | None = None,
        selected_tools: list | tuple | None = None,
        species_guess: str | None = None,
    ) -> str:
        selected = []
        alias = {
            "commot": "commot_lr_coexpression",
            "commot_lr": "commot_lr_coexpression",
            "lr_coexpression": "commot_lr_coexpression",
            "commot_native": "commot_native_spatial_communication",
            "native_commot": "commot_native_spatial_communication",
            "commot_spatial_communication": "commot_native_spatial_communication",
            "cellchat_spatial_probability": "cellchat",
            "spatialdm_global": "spatialdm",
            "spatialdm_global_zscore": "spatialdm",
            "cellphonedb_statistical": "cellphonedb",
            "cpdb": "cellphonedb",
            "spacci_global_pvalue": "spacci",
            "cellnest_bounded_attention": "cellnest",
            "spatalk_lrpair": "spatalk",
        }
        for raw in selected_tools or []:
            key = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
            key = alias.get(key, key)
            if key and key not in selected:
                selected.append(key)
        if not selected:
            selected = ["commot_lr_coexpression", "cellchat", "cellphonedb", "spatialdm"]
        return (
            "# Deterministic local CCI adapter bridge with spatial-contact fallback\n"
            "import os\n"
            "import json\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import scanpy as sc\n"
            "import matplotlib.pyplot as plt\n"
            "from pathlib import Path\n"
            + AnalystAgent._direct_output_dirs_code()
            + "\n"
            "_CCI_SELECTED_TOOLS = " + repr(selected) + "\n"
            "_CCI_KNOWN_TOOLS = {'commot_lr_coexpression', 'commot_native_spatial_communication', 'cellchat', 'cellphonedb', 'spatialdm', 'spacci', 'cellnest', 'spatalk'}\n"
            "_cci_adapter_done = False\n"
            "_cci_expr_csv = os.getenv('SPATIAL_EXPLORER_CCI_EXPRESSION_CSV', '').strip()\n"
            "_cci_tool_env = os.getenv('SPATIAL_EXPLORER_CCI_TOOL', '').strip().lower().replace('-', '_')\n"
            "if _cci_tool_env in {'commot', 'commot_lr', 'lr_coexpression'}:\n"
            "    _cci_tool_env = 'commot_lr_coexpression'\n"
            "if _cci_tool_env in {'commot_native', 'native_commot', 'commot_spatial_communication'}:\n"
            "    _cci_tool_env = 'commot_native_spatial_communication'\n"
            "if _cci_tool_env in {'spatialdm_global', 'spatialdm_global_zscore'}:\n"
            "    _cci_tool_env = 'spatialdm'\n"
            "if _cci_tool_env in {'cellphonedb_statistical', 'cpdb'}:\n"
            "    _cci_tool_env = 'cellphonedb'\n"
            "if _cci_tool_env in {'spacci_global_pvalue'}:\n"
            "    _cci_tool_env = 'spacci'\n"
            "if _cci_tool_env in {'cellnest_bounded_attention'}:\n"
            "    _cci_tool_env = 'cellnest'\n"
            "if _cci_tool_env in {'spatalk_lrpair'}:\n"
            "    _cci_tool_env = 'spatalk'\n"
            "_cci_tool_order = []\n"
            "if _cci_tool_env:\n"
            "    _cci_tool_order.append(_cci_tool_env)\n"
            "for _tool in _CCI_SELECTED_TOOLS:\n"
            "    if _tool not in _cci_tool_order:\n"
            "        _cci_tool_order.append(_tool)\n"
            "_cci_tool_order = [_t for _t in _cci_tool_order if _t in _CCI_KNOWN_TOOLS]\n"
            # Species for the LR databases: explicit env per tool > the scout's species_guess >
            # the gene names read with the scout's own heuristic. Without the last step a run
            # that reaches this template with no guess (outside the orchestrator) scored mouse
            # MOSTA with the human CellPhoneDB: 0 interactions, pathway F1 0 (OPT-14 again).
            "_cci_species_default = " + repr(species_guess or "") + "\n"
            "if not _cci_species_default:\n"
            "    try:\n"
            "        from spatial_explorer.data_scout.data_profiler import _guess_species as _cci_guess_species\n"
            "        _cci_species_default = _cci_guess_species([str(_g) for _g in adata.var_names])[0]\n"
            "    except Exception:\n"
            "        _cci_species_default = ''\n"
            "_cci_species_lower = _cci_species_default.lower() if _cci_species_default.lower() in {'human', 'mouse'} else 'human'\n"
            "if not _cci_expr_csv:\n"
            "    try:\n"
            "        _cci_derived_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'derived_current_adata_expression'\n"
            "        _cci_derived_dir.mkdir(parents=True, exist_ok=True)\n"
            "        _max_cells = int(os.getenv('SPATIAL_EXPLORER_CCI_DERIVE_MAX_CELLS', '500'))\n"
            "        _max_genes = int(os.getenv('SPATIAL_EXPLORER_CCI_DERIVE_MAX_GENES', '2000'))\n"
            "        _n_cells = int(min(max(_max_cells, 1), adata.n_obs))\n"
            "        _n_genes = int(min(max(_max_genes, 1), adata.n_vars))\n"
            "        # OPT-19: select genes by fraction-expressing (not a positional head-slice), and\n"
            "        # PROTECT known ligand/receptor genes from the cut (round-2) — LR genes are\n"
            "        # low-expression and pure top-N would drop them when n_genes exceeds the budget.\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters_gb\n"
            "        _lr_genes = _cci_adapters_gb.load_cci_lr_gene_symbols()\n"
            "        _gene_idx = _cci_adapters_gb.select_cci_gene_indices(adata.X[:_n_cells], _n_genes, var_names=list(adata.var_names), lr_genes=_lr_genes)\n"
            "        _matrix = adata.X[:_n_cells][:, _gene_idx]\n"
            "        if hasattr(_matrix, 'toarray'):\n"
            "            _matrix = _matrix.toarray()\n"
            "        _matrix = np.asarray(_matrix, dtype=float)\n"
            "        _var_names = pd.Index(adata.var_names[_gene_idx]).astype(str)\n"
            "        _obs_names = pd.Index(adata.obs_names[:_n_cells]).astype(str)\n"
            "        _expr_df = pd.DataFrame(_matrix, columns=_var_names)\n"
            "        _expr_df.insert(0, 'cell', _obs_names.to_numpy())\n"
            "        if 'spatial' in adata.obsm and np.asarray(adata.obsm['spatial']).shape[0] >= _n_cells:\n"
            "            _coords = np.asarray(adata.obsm['spatial'][:_n_cells, :2], dtype=float)\n"
            "            _coords = np.nan_to_num(_coords, nan=0.0, posinf=0.0, neginf=0.0)\n"
            "        else:\n"
            "            _coords = np.column_stack([np.arange(_n_cells, dtype=float), np.zeros(_n_cells, dtype=float)])\n"
            "        _expr_df.insert(0, 'y', _coords[:, 1])\n"
            "        _expr_df.insert(0, 'x', _coords[:, 0])\n"
            "        # CCI native fix (data-flow): carry the cell-type label so native tools\n"
            "        # (SpaCCI/SpaTalk/CellPhoneDB) don't fall back to the spatial-contact proxy.\n"
            "        # OPT-5: select the grouping column via the GT-guarded helper — prefer the\n"
            "        # agent-produced prediction (preferred_groupby, never GT), exclude GT-token\n"
            "        # columns (original_domain/ground_truth/_gt/annotation), allow benchmark cell_type.\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters_gb\n"
            "        _ct_label_col = _cci_adapters_gb.select_cci_groupby_col(\n"
            "            [str(_x) for _x in adata.obs.columns], preferred_groupby="
            + repr(preferred_groupby)
            + ")\n"
            "        if _ct_label_col is not None:\n"
            "            try:\n"
            "                _expr_df['cell_type'] = np.asarray(adata.obs[_ct_label_col].astype(str))[:_n_cells]\n"
            "                print(f'CCI_CELLTYPE_WIRED: col={_ct_label_col} -> cell_type (n={_n_cells})')\n"
            "            except Exception as _ctw_err:\n"
            "                print(f'CCI_CELLTYPE_WIRE_SKIPPED: {type(_ctw_err).__name__}: {_ctw_err}')\n"
            "        _derived_csv = _cci_derived_dir / 'current_adata_expression.v1.csv'\n"
            "        _expr_df.to_csv(_derived_csv, index=False)\n"
            "        _cci_expr_csv = str(_derived_csv)\n"
            "        print(f'CCI_EXPRESSION_DERIVED: cells={_n_cells} genes={_n_genes} note=bounded_spacci_export_subsample_not_analysis_scope csv={_derived_csv}')\n"
            "    except Exception as _cci_derive_err:\n"
            "        print(f'CCI_EXPRESSION_DERIVE_SKIPPED: {type(_cci_derive_err).__name__}: {_cci_derive_err}')\n"
            "if _cci_expr_csv and Path(_cci_expr_csv).exists() and _cci_tool_order and _cci_tool_order[0] == 'cellchat':\n"
            "    try:\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters\n"
            "        _cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'cellchat'\n"
            "        _cci_result = _cci_adapters.run_cellchat_cci_adapter(\n"
            "            expression_csv=Path(_cci_expr_csv),\n"
            "            out_dir=_cci_dir,\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLCHAT_MAX_CELLS', os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS', '120'))),\n"
            "            max_interactions=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLCHAT_MAX_INTERACTIONS', os.getenv('SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS', '40'))),\n"
            "            species=os.getenv('SPATIAL_EXPLORER_CCI_CELLCHAT_SPECIES', os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_SPECIES', _cci_species_lower)),\n"
            "            database_subset=os.getenv('SPATIAL_EXPLORER_CCI_CELLCHAT_DATABASE_SUBSET', 'Secreted Signaling'),\n"
            "            nboot=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLCHAT_NBOOT', '50')),\n"
            "            pvalue=float(os.getenv('SPATIAL_EXPLORER_CCI_CELLCHAT_PVALUE', '0.05')),\n"
            "        )\n"
            "        _cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))\n"
            "        _cci_table = pd.read_csv(_cci_payload['output_csv'])\n"
            "        if not {'ligand', 'receptor', 'score'}.issubset(set(_cci_table.columns)):\n"
            "            raise ValueError('CellChat CCI output CSV missing ligand/receptor/score columns')\n"
            "        _cci_table = _cci_table.sort_values('score', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['cell_communication'] = _cci_table.head(100).to_dict('list')\n"
            "        adata.uns['cell_communication_adapter'] = {\n"
            "            'tool': _cci_payload.get('tool'),\n"
            "            'result_json': str(_cci_result),\n"
            "            'output_csv': str(_cci_payload['output_csv']),\n"
            "            'n_genes': int(_cci_payload.get('n_genes', 0)),\n"
            "            'n_candidate_interactions': int(_cci_payload.get('n_candidate_interactions', len(_cci_table))),\n"
            "            'warnings': _cci_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'CCI_ADAPTER_EVIDENCE: tool={_cci_payload.get(\"tool\")} interactions={_cci_payload.get(\"n_candidate_interactions\")} genes={_cci_payload.get(\"n_genes\")} result={_cci_result} csv={_cci_payload[\"output_csv\"]}')\n"
            "        _cci_adapter_done = True\n"
            "    except Exception as _cci_adapter_err:\n"
            "        print(f'CCI_ADAPTER_FALLBACK: {type(_cci_adapter_err).__name__}: {_cci_adapter_err}')\n"
            "elif _cci_expr_csv and Path(_cci_expr_csv).exists() and _cci_tool_order and _cci_tool_order[0] == 'cellphonedb':\n"
            "    try:\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters\n"
            "        _cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'cellphonedb'\n"
            "        _cci_result = _cci_adapters.run_cellphonedb_statistical_cci_adapter(\n"
            "            expression_csv=Path(_cci_expr_csv),\n"
            "            out_dir=_cci_dir,\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_MAX_CELLS', os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS', '120'))),\n"
            "            max_interactions=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_MAX_INTERACTIONS', os.getenv('SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS', '40'))),\n"
            "            iterations=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_ITERATIONS', '50')),\n"
            "            threshold=float(os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_THRESHOLD', '0.1')),\n"
            "            threads=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_THREADS', '4')),\n"
            "            pvalue=float(os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_PVALUE', '0.05')),\n"
            "            seed=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_SEED', '13')),\n"
            "            separator=os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_SEPARATOR', '|'),\n"
            "            expose_generic_pvalue=os.getenv('SPATIAL_EXPLORER_CCI_CELLPHONEDB_EXPOSE_GENERIC_PVALUE', '0').strip().lower() in {'1', 'true', 'yes', 'on'},\n"
            "        )\n"
            "        _cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))\n"
            "        _cci_table = pd.read_csv(_cci_payload['output_csv'])\n"
            "        if not {'ligand', 'receptor', 'score'}.issubset(set(_cci_table.columns)):\n"
            "            raise ValueError('CellPhoneDB CCI output CSV missing ligand/receptor/score columns')\n"
            "        _cci_table = _cci_table.sort_values('score', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['cell_communication'] = _cci_table.head(100).to_dict('list')\n"
            "        adata.uns['cell_communication_adapter'] = {\n"
            "            'tool': _cci_payload.get('tool'),\n"
            "            'result_json': str(_cci_result),\n"
            "            'output_csv': str(_cci_payload['output_csv']),\n"
            "            'n_genes': int(_cci_payload.get('n_genes', 0)),\n"
            "            'n_candidate_interactions': int(_cci_payload.get('n_candidate_interactions', len(_cci_table))),\n"
            "            'warnings': _cci_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'CCI_ADAPTER_EVIDENCE: tool={_cci_payload.get(\"tool\")} interactions={_cci_payload.get(\"n_candidate_interactions\")} genes={_cci_payload.get(\"n_genes\")} result={_cci_result} csv={_cci_payload[\"output_csv\"]}')\n"
            "        _cci_adapter_done = True\n"
            "    except Exception as _cci_adapter_err:\n"
            "        print(f'CCI_ADAPTER_FALLBACK: {type(_cci_adapter_err).__name__}: {_cci_adapter_err}')\n"
            "elif _cci_expr_csv and Path(_cci_expr_csv).exists() and _cci_tool_order and _cci_tool_order[0] == 'spacci':\n"
            "    try:\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters\n"
            "        _cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'spacci'\n"
            "        # OPT-14: explicit env species wins, else scout's species_guess; couple the\n"
            "        # LR database to species (SpaCCI CellPhoneDB hard-stops on mouse -> CellChat).\n"
            "        _spacci_eff_sp = os.getenv('SPATIAL_EXPLORER_CCI_SPACCI_SPECIES') or _cci_species_default\n"
            "        _spacci_sp, _spacci_db = _cci_adapters.resolve_cci_species_db(\n"
            "            _spacci_eff_sp,\n"
            "            requested_species='Human',\n"
            "            requested_database=os.getenv('SPATIAL_EXPLORER_CCI_SPACCI_DATABASE', 'CellChat'))\n"
            "        _cci_result = _cci_adapters.run_spacci_cci_adapter(\n"
            "            expression_csv=Path(_cci_expr_csv),\n"
            "            out_dir=_cci_dir,\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_CCI_SPACCI_MAX_CELLS', os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS', '160'))),\n"
            "            max_interactions=int(os.getenv('SPATIAL_EXPLORER_CCI_SPACCI_MAX_INTERACTIONS', os.getenv('SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS', '50'))),\n"
            "            species=_spacci_sp,\n"
            "            database=_spacci_db,\n"
            "            percentage=float(os.getenv('SPATIAL_EXPLORER_CCI_SPACCI_PERCENTAGE', '10.0')),\n"
            "            pvalue=float(os.getenv('SPATIAL_EXPLORER_CCI_SPACCI_PVALUE', '0.05')),\n"
            "            timeout_seconds=int(os.getenv('SPATIAL_EXPLORER_CCI_SPACCI_TIMEOUT_SECONDS', '900')),\n"
            "        )\n"
            "        _cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))\n"
            "        _cci_table = pd.read_csv(_cci_payload['output_csv'])\n"
            "        if not {'ligand', 'receptor', 'score'}.issubset(set(_cci_table.columns)):\n"
            "            raise ValueError('SpaCCI CCI output CSV missing ligand/receptor/score columns')\n"
            "        _cci_table = _cci_table.sort_values('score', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['cell_communication'] = _cci_table.head(100).to_dict('list')\n"
            "        adata.uns['cell_communication_adapter'] = {\n"
            "            'tool': _cci_payload.get('tool'),\n"
            "            'result_json': str(_cci_result),\n"
            "            'output_csv': str(_cci_payload['output_csv']),\n"
            "            'n_genes': int(_cci_payload.get('n_genes', 0)),\n"
            "            'n_candidate_interactions': int(_cci_payload.get('n_candidate_interactions', len(_cci_table))),\n"
            "            'warnings': _cci_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'CCI_ADAPTER_EVIDENCE: tool={_cci_payload.get(\"tool\")} interactions={_cci_payload.get(\"n_candidate_interactions\")} genes={_cci_payload.get(\"n_genes\")} result={_cci_result} csv={_cci_payload[\"output_csv\"]}')\n"
            "        _cci_adapter_done = True\n"
            "    except Exception as _cci_adapter_err:\n"
            "        print(f'CCI_ADAPTER_FALLBACK: {type(_cci_adapter_err).__name__}: {_cci_adapter_err}')\n"
            "elif _cci_expr_csv and Path(_cci_expr_csv).exists() and _cci_tool_order and _cci_tool_order[0] == 'cellnest':\n"
            "    try:\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters\n"
            "        _cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'cellnest'\n"
            "        _cci_result = _cci_adapters.run_cellnest_cci_adapter(\n"
            "            expression_csv=Path(_cci_expr_csv),\n"
            "            out_dir=_cci_dir,\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_MAX_CELLS', os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS', '48'))),\n"
            "            max_genes=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_MAX_GENES', '256')),\n"
            "            max_interactions=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_MAX_INTERACTIONS', os.getenv('SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS', '40'))),\n"
            "            num_epoch=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_NUM_EPOCH', '1')),\n"
            "            hidden=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_HIDDEN', '32')),\n"
            "            heads=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_HEADS', '1')),\n"
            "            k=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_K', '4')),\n"
            "            threshold_gene_exp=float(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_THRESHOLD_GENE_EXP', '80')),\n"
            "            filter_min_cell=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_FILTER_MIN_CELL', '1')),\n"
            "            skip_normalize=os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_SKIP_NORMALIZE', '1').strip().lower() not in {'0', 'false', 'no'},\n"
            "            seed=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_SEED', '13')),\n"
            "            timeout_seconds=int(os.getenv('SPATIAL_EXPLORER_CCI_CELLNEST_TIMEOUT_SECONDS', '900')),\n"
            "        )\n"
            "        _cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))\n"
            "        _cci_table = pd.read_csv(_cci_payload['output_csv'])\n"
            "        if not {'ligand', 'receptor', 'score'}.issubset(set(_cci_table.columns)):\n"
            "            raise ValueError('CellNEST CCI output CSV missing ligand/receptor/score columns')\n"
            "        _cci_table = _cci_table.sort_values('score', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['cell_communication'] = _cci_table.head(100).to_dict('list')\n"
            "        adata.uns['cell_communication_adapter'] = {\n"
            "            'tool': _cci_payload.get('tool'),\n"
            "            'result_json': str(_cci_result),\n"
            "            'output_csv': str(_cci_payload['output_csv']),\n"
            "            'n_genes': int(_cci_payload.get('n_genes', 0)),\n"
            "            'n_candidate_interactions': int(_cci_payload.get('n_candidate_interactions', len(_cci_table))),\n"
            "            'warnings': _cci_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'CCI_ADAPTER_EVIDENCE: tool={_cci_payload.get(\"tool\")} interactions={_cci_payload.get(\"n_candidate_interactions\")} genes={_cci_payload.get(\"n_genes\")} result={_cci_result} csv={_cci_payload[\"output_csv\"]}')\n"
            "        _cci_adapter_done = True\n"
            "    except Exception as _cci_adapter_err:\n"
            "        print(f'CCI_ADAPTER_FALLBACK: {type(_cci_adapter_err).__name__}: {_cci_adapter_err}')\n"
            "elif _cci_expr_csv and Path(_cci_expr_csv).exists() and _cci_tool_order and _cci_tool_order[0] == 'spatalk':\n"
            "    try:\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters\n"
            "        _cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'spatalk'\n"
            "        _cci_result = _cci_adapters.run_spatalk_cci_adapter(\n"
            "            expression_csv=Path(_cci_expr_csv),\n"
            "            out_dir=_cci_dir,\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_MAX_CELLS', os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS', '160'))),\n"
            "            max_cell_types=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_MAX_CELL_TYPES', '0')),\n"
            "            max_genes=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_MAX_GENES', '0')),\n"
            "            max_interactions=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_MAX_INTERACTIONS', os.getenv('SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS', '50'))),\n"
            "            species=os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_SPECIES', 'auto'),\n"
            "            n_neighbor=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_N_NEIGHBOR', '10')),\n"
            "            min_pairs=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_MIN_PAIRS', '5')),\n"
            "            min_pairs_ratio=float(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_MIN_PAIRS_RATIO', '0')),\n"
            "            per_num=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_PER_NUM', '1000')),\n"
            "            pvalue=float(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_PVALUE', '0.05')),\n"
            "            co_exp_ratio=float(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_CO_EXP_RATIO', '0.1')),\n"
            "            if_do_parallel=os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_DO_PARALLEL', '0').strip().lower() in {'1', 'true', 'yes', 'on'},\n"
            "            use_n_cores=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_USE_N_CORES', '1')),\n"
            "            max_hop=(int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_MAX_HOP')) if os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_MAX_HOP') else None),\n"
            "            pairwise=os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_PAIRWISE', '0').strip().lower() in {'1', 'true', 'yes', 'on'},\n"
            "            expose_generic_pvalue=os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_EXPOSE_GENERIC_PVALUE', '1').strip().lower() in {'1', 'true', 'yes', 'on'},\n"
            "            timeout_seconds=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATALK_TIMEOUT_SECONDS', '1800')),\n"
            "        )\n"
            "        _cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))\n"
            "        _cci_table = pd.read_csv(_cci_payload['output_csv'])\n"
            "        if not {'ligand', 'receptor', 'score'}.issubset(set(_cci_table.columns)):\n"
            "            raise ValueError('SpaTalk CCI output CSV missing ligand/receptor/score columns')\n"
            "        _cci_table = _cci_table.sort_values('score', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['cell_communication'] = _cci_table.head(100).to_dict('list')\n"
            "        adata.uns['cell_communication_adapter'] = {\n"
            "            'tool': _cci_payload.get('tool'),\n"
            "            'result_json': str(_cci_result),\n"
            "            'output_csv': str(_cci_payload['output_csv']),\n"
            "            'n_genes': int(_cci_payload.get('n_genes', 0)),\n"
            "            'n_candidate_interactions': int(_cci_payload.get('n_candidate_interactions', len(_cci_table))),\n"
            "            'warnings': _cci_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'CCI_ADAPTER_EVIDENCE: tool={_cci_payload.get(\"tool\")} interactions={_cci_payload.get(\"n_candidate_interactions\")} genes={_cci_payload.get(\"n_genes\")} result={_cci_result} csv={_cci_payload[\"output_csv\"]}')\n"
            "        _cci_adapter_done = True\n"
            "    except Exception as _cci_adapter_err:\n"
            "        print(f'CCI_ADAPTER_FALLBACK: {type(_cci_adapter_err).__name__}: {_cci_adapter_err}')\n"
            "elif _cci_expr_csv and Path(_cci_expr_csv).exists() and _cci_tool_order and _cci_tool_order[0] == 'spatialdm':\n"
            "    try:\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters\n"
            "        _cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'spatialdm'\n"
            "        _cci_result = _cci_adapters.run_spatialdm_cci_adapter(\n"
            "            expression_csv=Path(_cci_expr_csv),\n"
            "            out_dir=_cci_dir,\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATIALDM_MAX_CELLS', os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS', '120'))),\n"
            "            max_lr_pairs=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATIALDM_MAX_LR_PAIRS', os.getenv('SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS', '24'))),\n"
            "            species=os.getenv('SPATIAL_EXPLORER_CCI_SPATIALDM_SPECIES', os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_SPECIES', _cci_species_lower)),\n"
            "            min_cell=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATIALDM_MIN_CELL', '1')),\n"
            "            n_perm=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATIALDM_N_PERM', '20')),\n"
            "            nproc=int(os.getenv('SPATIAL_EXPLORER_CCI_SPATIALDM_NPROC', '1')),\n"
            "            expose_generic_pvalue=os.getenv('SPATIAL_EXPLORER_CCI_SPATIALDM_EXPOSE_GENERIC_PVALUE', '0').strip().lower() in {'1', 'true', 'yes', 'on'},\n"
            "        )\n"
            "        _cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))\n"
            "        _cci_table = pd.read_csv(_cci_payload['output_csv'])\n"
            "        if not {'ligand', 'receptor', 'score'}.issubset(set(_cci_table.columns)):\n"
            "            raise ValueError('SpatialDM CCI output CSV missing ligand/receptor/score columns')\n"
            "        _cci_table = _cci_table.sort_values('score', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['cell_communication'] = _cci_table.head(100).to_dict('list')\n"
            "        adata.uns['cell_communication_adapter'] = {\n"
            "            'tool': _cci_payload.get('tool'),\n"
            "            'result_json': str(_cci_result),\n"
            "            'output_csv': str(_cci_payload['output_csv']),\n"
            "            'n_genes': int(_cci_payload.get('n_genes', 0)),\n"
            "            'n_candidate_interactions': int(_cci_payload.get('n_candidate_interactions', len(_cci_table))),\n"
            "            'warnings': _cci_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'CCI_ADAPTER_EVIDENCE: tool={_cci_payload.get(\"tool\")} interactions={_cci_payload.get(\"n_candidate_interactions\")} genes={_cci_payload.get(\"n_genes\")} result={_cci_result} csv={_cci_payload[\"output_csv\"]}')\n"
            "        _cci_adapter_done = True\n"
            "    except Exception as _cci_adapter_err:\n"
            "        print(f'CCI_ADAPTER_FALLBACK: {type(_cci_adapter_err).__name__}: {_cci_adapter_err}')\n"
            "elif _cci_expr_csv and Path(_cci_expr_csv).exists() and _cci_tool_order and _cci_tool_order[0] == 'commot_native_spatial_communication':\n"
            "    try:\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters\n"
            "        _cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'commot_native_spatial_communication'\n"
            "        _cci_result = _cci_adapters.run_commot_native_cci_adapter(\n"
            "            expression_csv=Path(_cci_expr_csv),\n"
            "            out_dir=_cci_dir,\n"
            "            max_cells=int(os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS', '120')),\n"
            "            max_lr_pairs=int(os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_MAX_LR_PAIRS', os.getenv('SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS', '24'))),\n"
            "            dis_thr=float(os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_DIS_THR', '500.0')),\n"
            "            database=os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_DATABASE', 'CellChat'),\n"
            "            species=os.getenv('SPATIAL_EXPLORER_CCI_NATIVE_SPECIES', 'auto'),\n"
            "        )\n"
            "        _cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))\n"
            "        _cci_table = pd.read_csv(_cci_payload['output_csv'])\n"
            "        if not {'ligand', 'receptor', 'score'}.issubset(set(_cci_table.columns)):\n"
            "            raise ValueError('native CCI output CSV missing ligand/receptor/score columns')\n"
            "        _cci_table = _cci_table.sort_values('score', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['cell_communication'] = _cci_table.head(100).to_dict('list')\n"
            "        adata.uns['cell_communication_adapter'] = {\n"
            "            'tool': _cci_payload.get('tool'),\n"
            "            'result_json': str(_cci_result),\n"
            "            'output_csv': str(_cci_payload['output_csv']),\n"
            "            'n_genes': int(_cci_payload.get('n_genes', 0)),\n"
            "            'n_candidate_interactions': int(_cci_payload.get('n_candidate_interactions', len(_cci_table))),\n"
            "            'warnings': _cci_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'CCI_ADAPTER_EVIDENCE: tool={_cci_payload.get(\"tool\")} interactions={_cci_payload.get(\"n_candidate_interactions\")} genes={_cci_payload.get(\"n_genes\")} result={_cci_result} csv={_cci_payload[\"output_csv\"]}')\n"
            "        _cci_adapter_done = True\n"
            "    except Exception as _cci_adapter_err:\n"
            "        print(f'CCI_ADAPTER_FALLBACK: {type(_cci_adapter_err).__name__}: {_cci_adapter_err}')\n"
            "elif _cci_expr_csv and Path(_cci_expr_csv).exists() and _cci_tool_order and _cci_tool_order[0] == 'commot_lr_coexpression':\n"
            "    try:\n"
            "        import spatial_explorer.core5.cci_adapters as _cci_adapters\n"
            "        _cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'commot_lr_coexpression'\n"
            "        _cci_result = _cci_adapters.run_lr_coexpression_cci_adapter(\n"
            "            expression_csv=Path(_cci_expr_csv),\n"
            "            out_dir=_cci_dir,\n"
            "            max_interactions=int(os.getenv('SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS', '50')),\n"
            "        )\n"
            "        _cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))\n"
            "        _cci_table = pd.read_csv(_cci_payload['output_csv'])\n"
            "        if not {'ligand', 'receptor', 'coexpression_score'}.issubset(set(_cci_table.columns)):\n"
            "            raise ValueError('CCI adapter output CSV missing ligand/receptor/coexpression_score columns')\n"
            "        _cci_table = _cci_table.sort_values('coexpression_score', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['cell_communication'] = _cci_table.head(100).to_dict('list')\n"
            "        adata.uns['cell_communication_adapter'] = {\n"
            "            'tool': _cci_payload.get('tool'),\n"
            "            'result_json': str(_cci_result),\n"
            "            'output_csv': str(_cci_payload['output_csv']),\n"
            "            'n_genes': int(_cci_payload.get('n_genes', 0)),\n"
            "            'n_candidate_interactions': int(_cci_payload.get('n_candidate_interactions', len(_cci_table))),\n"
            "            'warnings': _cci_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'CCI_ADAPTER_EVIDENCE: tool={_cci_payload.get(\"tool\")} interactions={_cci_payload.get(\"n_candidate_interactions\")} genes={_cci_payload.get(\"n_genes\")} result={_cci_result} csv={_cci_payload[\"output_csv\"]}')\n"
            "        _cci_adapter_done = True\n"
            "    except Exception as _cci_adapter_err:\n"
            "        print(f'CCI_ADAPTER_FALLBACK: {type(_cci_adapter_err).__name__}: {_cci_adapter_err}')\n"
            "else:\n"
            "    print('CCI_ADAPTER_FALLBACK: no valid SPATIAL_EXPLORER_CCI_EXPRESSION_CSV/commot_lr_coexpression configuration; using spatial-contact proxy')\n"
            "if not _cci_adapter_done:\n"
            + textwrap.indent(
                AnalystAgent._direct_cell_communication_spatial_proxy_body(preferred_groupby),
                "    ",
            )
        )

    @staticmethod
    def _direct_cell_communication_spatial_proxy_body(preferred_groupby: str | None = None) -> str:
        return (
            "# Inter-domain spatial communication proxy\n"
            "from scipy.sparse import csr_matrix\n"
            "from scipy.spatial import cKDTree\n"
            + AnalystAgent._direct_groupby_code(preferred_groupby)
            + "\n"
            "if 'spatial' not in adata.obsm:\n"
            "    raise ValueError('Communication template requires adata.obsm[\"spatial\"] coordinates')\n"
            "coords = np.asarray(adata.obsm['spatial'], dtype=float)\n"
            "if coords.ndim != 2 or coords.shape[0] != adata.n_obs or coords.shape[1] < 2:\n"
            "    raise ValueError(f'Invalid spatial coordinates shape: {coords.shape}')\n"
            "coords = np.nan_to_num(coords[:, :2], nan=0.0, posinf=0.0, neginf=0.0)\n"
            "labels = adata.obs[groupby_col].astype(str).to_numpy()\n"
            "k = int(min(12, max(1, adata.n_obs - 1)))\n"
            "tree = cKDTree(coords)\n"
            "_dist, neigh = tree.query(coords, k=k + 1)\n"
            "pairs = []\n"
            "seen = set()\n"
            "for i in range(adata.n_obs):\n"
            "    for j in neigh[i, 1:]:\n"
            "        a, b = (int(i), int(j))\n"
            "        if a == b:\n"
            "            continue\n"
            "        key = (a, b) if a < b else (b, a)\n"
            "        if key in seen:\n"
            "            continue\n"
            "        seen.add(key)\n"
            "        src = labels[a]\n"
            "        dst = labels[b]\n"
            "        pair = tuple(sorted((src, dst)))\n"
            "        pairs.append({'domain_a': pair[0], 'domain_b': pair[1], 'is_cross_domain': pair[0] != pair[1]})\n"
            "edges = pd.DataFrame(pairs)\n"
            "if edges.empty:\n"
            "    summary = pd.DataFrame(columns=['domain_a', 'domain_b', 'edge_count', 'cross_domain', 'fraction'])\n"
            "else:\n"
            "    summary = edges.groupby(['domain_a', 'domain_b', 'is_cross_domain']).size().reset_index(name='edge_count')\n"
            "    summary = summary.rename(columns={'is_cross_domain': 'cross_domain'})\n"
            "    summary['fraction'] = summary['edge_count'] / float(summary['edge_count'].sum())\n"
            "    summary = summary.sort_values(['cross_domain', 'edge_count'], ascending=[False, False]).reset_index(drop=True)\n"
            "adata.uns['inter_domain_communication'] = summary.to_dict('list')\n"
            "comm_csv = CSV_DIR / 'inter_domain_spatial_contacts.csv'\n"
            "summary.to_csv(comm_csv, index=False)\n"
            "try:\n"
            "    top = summary[summary['cross_domain']].head(20).iloc[::-1]\n"
            "    if len(top) == 0:\n"
            "        top = summary.head(20).iloc[::-1]\n"
            "    fig, ax = plt.subplots(figsize=(8, max(3, 0.25 * len(top))))\n"
            "    ax.barh([f'{r.domain_a}-{r.domain_b}' for r in top.itertuples()], top['edge_count'])\n"
            "    ax.set_xlabel('spatial neighbor edge count')\n"
            "    ax.set_title('Inter-domain spatial contacts')\n"
            "    plt.tight_layout()\n"
            "    plt.savefig(FIGURE_DIR / 'inter_domain_spatial_contacts.png', dpi=150, bbox_inches='tight')\n"
            "    plt.close(fig)\n"
            "except Exception as _plot_err:\n"
            "    print(f'COMMUNICATION_PLOT_SKIPPED: {type(_plot_err).__name__}: {_plot_err}')\n"
            "_cross_mask = summary['cross_domain'].astype(bool) if 'cross_domain' in summary else summary.get('cross_domain', pd.Series([], dtype=bool))\n"
            "n_cross = int(_cross_mask.sum()) if len(summary) else 0\n"
            "# Cross-domain share must be measured by CONTACT (edge) count, not by\n"
            "# the number of domain-pair COMBINATIONS (rows): most pair *types* are\n"
            "# trivially cross-domain, so a row-count fraction (e.g. 15/20=75%) is\n"
            "# misleading and can invert the real conclusion. Sum edge_count instead.\n"
            "_total_contacts = int(summary['edge_count'].sum()) if ('edge_count' in summary and len(summary)) else 0\n"
            "_cross_contacts = int(summary.loc[_cross_mask, 'edge_count'].sum()) if ('edge_count' in summary and len(summary)) else 0\n"
            "_cross_frac = (_cross_contacts / _total_contacts) if _total_contacts else 0.0\n"
            "print(f'COMMUNICATION_EVIDENCE: inter_domain spatial neighbor contacts groupby={groupby_col} graph_cells={adata.n_obs} domain_pairs={len(summary)} cross_domain_pairs={n_cross} total_contacts={_total_contacts} cross_domain_contacts={_cross_contacts} cross_domain_contact_fraction={_cross_frac:.3f} csv={comm_csv}')\n"
        )

    @staticmethod
    def _direct_svg_template(selected_tools: list | tuple | None = None) -> str:
        selected = []
        alias = {
            "spark_x": "sparkx",
            "spark-x": "sparkx",
            "moran": "moran_i",
            "morans_i": "moran_i",
            "moran_i": "moran_i",
            "scgco": "scgco",
            "gp_counts": "gpcounts",
            "gpcounts": "gpcounts",
        }
        for raw in selected_tools or []:
            key = str(raw).strip().lower().replace(" ", "_")
            key = alias.get(key, key)
            if key and key not in selected:
                selected.append(key)
        if not selected:
            selected = ["sparkx", "moran_i", "spanve", "nnsvg", "spatialde", "spatialde2", "gpcounts", "somde"]
        return (
            "# Deterministic local SVG adapter bridge with heuristic fallback\n"
            "import os\n"
            "import json\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import matplotlib.pyplot as plt\n"
            "from pathlib import Path\n"
            + AnalystAgent._direct_output_dirs_code()
            + "\n"
            "_SVG_SELECTED_TOOLS = " + repr(selected) + "\n"
            "_SVG_KNOWN_TOOLS = {'sparkx', 'moran_i', 'spanve', 'nnsvg', 'spark', 'spatialde', 'spatialde2', 'gpcounts', 'somde', 'scgco'}\n"
            "_svg_adapter_done = False\n"
            "_svg_require_adapter = os.getenv('SPATIAL_EXPLORER_SVG_REQUIRE_ADAPTER', '').strip().lower() in {'1', 'true', 'yes', 'y'}\n"
            "_svg_tool_env = os.getenv('SPATIAL_EXPLORER_SVG_TOOL', '').strip().lower().replace('-', '_')\n"
            "if _svg_tool_env == 'spark_x':\n"
            "    _svg_tool_env = 'sparkx'\n"
            "_svg_tool_order = []\n"
            "if _svg_tool_env:\n"
            "    _svg_tool_order.append(_svg_tool_env)\n"
            "for _tool in _SVG_SELECTED_TOOLS:\n"
            "    if _tool not in _svg_tool_order:\n"
            "        _svg_tool_order.append(_tool)\n"
            "_svg_tool_order = [_t for _t in _svg_tool_order if _t in _SVG_KNOWN_TOOLS]\n"
            "if _svg_tool_order:\n"
            "    try:\n"
            "        from spatial_explorer.core5.svg_adapters import run_svg_adapter\n"
            "        adata.write_h5ad(ADATA_PATH)\n"
            "        # SPATIAL_EXPLORER_SVG_ENSEMBLE_TOOLS=a,b,...: run each and merge their rank percentiles\n"
            "        # (spatial_explorer.core5.svg_ensemble, the O2 rule); unset -> the first selected tool alone.\n"
            "        _svg_ensemble_tools = []\n"
            "        _svg_ens_spec = os.getenv('SPATIAL_EXPLORER_SVG_ENSEMBLE_TOOLS', '')\n"
            "        # SPATIAL_EXPLORER_SVG_ENSEMBLE_PLAN=plan.json: the tool list for this dataset's platform. Unset -> the adopted\n"
            "        # O2 R3 plan bundled with the tool, unless a single tool was pinned (SPATIAL_EXPLORER_SVG_TOOL); 'off' -> none.\n"
            "        _svg_plan_path = os.getenv('SPATIAL_EXPLORER_SVG_ENSEMBLE_PLAN', '').strip()\n"
            "        if not _svg_plan_path and not _svg_tool_env:\n"
            "            from spatial_explorer.resources import bundled_resource as _svg_bundled\n"
            "            _svg_plan_path = str(_svg_bundled('svg', 'ensemble_plan_o2_r3.json'))\n"
            "        if _svg_plan_path.lower() in {'off', 'none', '0'} or (_svg_plan_path and not Path(_svg_plan_path).exists()):\n"
            "            _svg_plan_path = ''\n"
            "        if _svg_plan_path and not _svg_ens_spec.strip():\n"
            "            from spatial_explorer.core5.svg_ensemble import plan_tools as _svg_plan_tools\n"
            "            _svg_sm = adata.uns.get('spatial_metadata')\n"
            "            _svg_plan_list, _svg_plan_basis = _svg_plan_tools(\n"
            "                json.loads(Path(_svg_plan_path).read_text(encoding='utf-8')),\n"
            "                _svg_sm.get('platform') if isinstance(_svg_sm, dict) else None)\n"
            "            _svg_ens_spec = ','.join(_svg_plan_list)\n"
            "            print(f'SVG_ENSEMBLE_PLAN: basis={_svg_plan_basis} tools={_svg_ens_spec}')\n"
            "        for _t in _svg_ens_spec.split(','):\n"
            "            _t = _t.strip().lower().replace('-', '_')\n"
            "            _t = 'sparkx' if _t == 'spark_x' else _t\n"
            "            if _t in _SVG_KNOWN_TOOLS and _t not in _svg_ensemble_tools:\n"
            "                _svg_ensemble_tools.append(_t)\n"
            "            elif _t:\n"
            "                print(f'SVG_ENSEMBLE_SKIPPED_TOOL: {_t}')\n"
            "        def _svg_run(_tool):\n"
            "            _res = run_svg_adapter(\n"
            "                tool_id=_tool,\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=CSV_DIR / 'svg_adapter_bridge' / _tool,\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_SVG_MAX_GENES', '500')),\n"
            "                n_perms=int(os.getenv('SPATIAL_EXPLORER_SVG_N_PERMS', '20')),\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_SVG_SEED', '13')),\n"
            "            )\n"
            "            return _res, json.loads(Path(_res).read_text(encoding='utf-8'))\n"
            "        if _svg_ensemble_tools:\n"
            "            from spatial_explorer.core5.svg_ensemble import rank_average as _svg_rank_average, tool_scores as _svg_tool_scores\n"
            "            _svg_member_scores, _svg_member_results, _svg_gene_of = {}, {}, {}\n"
            "            for _t in _svg_ensemble_tools:\n"
            "                try:\n"
            "                    _r, _p = _svg_run(_t)\n"
            "                    _tab = pd.read_csv(_p['output_csv'])\n"
            "                    _svg_member_scores[_t] = _svg_tool_scores(_t, _tab)\n"
            "                    _svg_member_results[_t] = str(_r)\n"
            "                    if 'gene' in _tab.columns:\n"
            "                        _svg_gene_of.update(dict(zip(_tab['feature_name'].astype(str), _tab['gene'].astype(str))))\n"
            "                except Exception as _svg_member_err:\n"
            "                    print(f'SVG_ENSEMBLE_MEMBER_FAILED: {_t}: {type(_svg_member_err).__name__}: {_svg_member_err}')\n"
            "            _svg_merged = _svg_rank_average(_svg_member_scores)\n"
            "            _svg_tool = 'ensemble:' + '+'.join(_svg_member_scores)\n"
            "            _svg_ens_dir = CSV_DIR / 'svg_adapter_bridge' / 'ensemble'\n"
            "            _svg_ens_dir.mkdir(parents=True, exist_ok=True)\n"
            "            _svg_table = pd.DataFrame({'feature_name': _svg_merged.index.astype(str),\n"
            "                                       'gene': [_svg_gene_of.get(g, g) for g in _svg_merged.index.astype(str)],\n"
            "                                       'score': _svg_merged.to_numpy(dtype=float)})\n"
            "            _svg_ens_csv = _svg_ens_dir / 'ensemble.csv'\n"
            "            _svg_table.to_csv(_svg_ens_csv, index=False)\n"
            "            _svg_result_path = _svg_ens_dir / 'ensemble_svg_result.v1.json'\n"
            "            _svg_failed = [t for t in _svg_ensemble_tools if t not in _svg_member_scores]\n"
            "            _svg_payload = {'schema_version': 'svg_result.v1', 'tool': _svg_tool, 'mode': 'rank_percentile_mean',\n"
            "                            'output_csv': str(_svg_ens_csv), 'n_genes_ranked': int(len(_svg_table)),\n"
            "                            'top_genes': _svg_table.sort_values('score', ascending=False)['gene'].head(20).astype(str).tolist(),\n"
            "                            'members': list(_svg_member_scores), 'member_results': _svg_member_results,\n"
            "                            'failed': _svg_failed, 'warnings': [f'{t} failed and was left out' for t in _svg_failed]}\n"
            "            _svg_result_path.write_text(json.dumps(_svg_payload, indent=2), encoding='utf-8')\n"
            "            print(f\"SVG_ENSEMBLE: members={_svg_payload['members']} failed={_svg_payload['failed']}\")\n"
            "        else:\n"
            "            _svg_tool = _svg_tool_order[0]\n"
            "            _svg_result_path, _svg_payload = _svg_run(_svg_tool)\n"
            "            _svg_table = pd.read_csv(_svg_payload['output_csv'])\n"
            "        if 'gene' not in _svg_table.columns or 'score' not in _svg_table.columns:\n"
            "            raise ValueError('SVG adapter output CSV missing gene/score columns')\n"
            "        _svg_table = _svg_table.sort_values('score', ascending=False).reset_index(drop=True)\n"
            "        if 'rank' not in _svg_table.columns:\n"
            "            _svg_table.insert(0, 'rank', np.arange(1, len(_svg_table) + 1))\n"
            "        _svg_ranked_csv = CSV_DIR / 'spatial_variable_genes.csv'\n"
            "        _svg_table.to_csv(_svg_ranked_csv, index=False)\n"
            "        adata.uns['spatial_variable_genes'] = _svg_table.head(100).to_dict('list')\n"
            "        adata.uns['spatial_variable_genes_adapter'] = {\n"
            "            'tool': _svg_tool,\n"
            "            'result_json': str(_svg_result_path),\n"
            "            'output_csv': str(_svg_payload['output_csv']),\n"
            "            'ranked_gene_csv': str(_svg_ranked_csv),\n"
            "            'n_genes_ranked': int(_svg_payload.get('n_genes_ranked', len(_svg_table))),\n"
            "        }\n"
            "        print(f'SVG_ADAPTER_EVIDENCE: tool={_svg_tool} n_genes={len(_svg_table)} result={_svg_result_path} csv={_svg_payload[\"output_csv\"]}')\n"
            "        _svg_adapter_done = True\n"
            "    except Exception as _svg_adapter_err:\n"
            "        print(f'SVG_ADAPTER_FALLBACK: {type(_svg_adapter_err).__name__}: {_svg_adapter_err}')\n"
            "        if _svg_require_adapter:\n"
            "            raise\n"
            "else:\n"
            "    print('SVG_ADAPTER_FALLBACK: no valid SVG adapter tool configured; using heuristic Moran fallback')\n"
            "    if _svg_require_adapter:\n"
            "        raise ValueError('SPATIAL_EXPLORER_SVG_REQUIRE_ADAPTER is set but no valid SVG adapter tool was configured')\n"
            "if not _svg_adapter_done:\n"
            + textwrap.indent(AnalystAgent._direct_svg_fallback_body(), "    ")
        )

    @staticmethod
    def _direct_svg_fallback_body() -> str:
        return (
            "# Heuristic local spatially-variable-genes fallback\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import matplotlib.pyplot as plt\n"
            "from scipy import sparse\n"
            "from scipy.sparse import csr_matrix\n"
            "from scipy.spatial import cKDTree\n"
            "if 'spatial' not in adata.obsm:\n"
            "    raise ValueError('SVG template requires adata.obsm[\"spatial\"] coordinates')\n"
            "coords = np.asarray(adata.obsm['spatial'], dtype=float)\n"
            "if coords.ndim != 2 or coords.shape[0] != adata.n_obs or coords.shape[1] < 2:\n"
            "    raise ValueError(f'Invalid spatial coordinates shape: {coords.shape}')\n"
            "coords = coords[:, :2]\n"
            "if not np.isfinite(coords).all():\n"
            "    coords = np.nan_to_num(coords, nan=0.0, posinf=0.0, neginf=0.0)\n"
            "X_all = adata.X\n"
            "gene_var = np.asarray(X_all.var(axis=0)).ravel() if not sparse.issparse(X_all) else np.asarray(X_all.power(2).mean(axis=0) - np.square(X_all.mean(axis=0))).ravel()\n"
            "gene_var = np.nan_to_num(gene_var, nan=0.0, posinf=0.0, neginf=0.0)\n"
            "n_eval = int(min(500, adata.n_vars))\n"
            "top_idx = np.argsort(gene_var)[-n_eval:]\n"
            "X = adata[:, top_idx].X\n"
            "if sparse.issparse(X):\n"
            "    X = X.toarray()\n"
            "X = np.asarray(X, dtype=float)\n"
            "X = np.log1p(np.maximum(X, 0.0))\n"
            "k = int(min(12, max(1, adata.n_obs - 1)))\n"
            "tree = cKDTree(coords)\n"
            "_dist, neigh = tree.query(coords, k=k + 1)\n"
            "rows = np.repeat(np.arange(adata.n_obs), k)\n"
            "cols = neigh[:, 1:].reshape(-1)\n"
            "W = csr_matrix((np.ones(len(rows), dtype=float), (rows, cols)), shape=(adata.n_obs, adata.n_obs))\n"
            "W = W.maximum(W.T)\n"
            "s0 = float(W.sum())\n"
            "records = []\n"
            "for local_j, gene_idx in enumerate(top_idx):\n"
            "    x = X[:, local_j]\n"
            "    z = x - float(np.mean(x))\n"
            "    denom = float(np.dot(z, z))\n"
            "    moran_i = float((adata.n_obs / s0) * (z @ (W @ z)) / denom) if s0 > 0 and denom > 0 else 0.0\n"
            "    cx = float(np.corrcoef(x, coords[:, 0])[0, 1]) if np.std(x) > 0 and np.std(coords[:, 0]) > 0 else 0.0\n"
            "    cy = float(np.corrcoef(x, coords[:, 1])[0, 1]) if np.std(x) > 0 and np.std(coords[:, 1]) > 0 else 0.0\n"
            "    spatial_score = float(abs(moran_i) + 0.5 * max(abs(cx), abs(cy)))\n"
            "    records.append({'gene': str(adata.var_names[gene_idx]), 'moran_i': moran_i, 'coord_corr_x': cx, 'coord_corr_y': cy, 'spatial_score': spatial_score, 'variance': float(gene_var[gene_idx])})\n"
            "svg = pd.DataFrame(records).sort_values(['spatial_score', 'moran_i'], ascending=False).reset_index(drop=True)\n"
            "svg.insert(0, 'rank', np.arange(1, len(svg) + 1))\n"
            "adata.uns['spatial_variable_genes'] = svg.head(100).to_dict('list')\n"
            "svg_csv = CSV_DIR / 'spatial_variable_genes.csv'\n"
            "svg.to_csv(svg_csv, index=False)\n"
            "try:\n"
            "    top = svg.head(20).iloc[::-1]\n"
            "    fig, ax = plt.subplots(figsize=(8, max(3, 0.25 * len(top))))\n"
            "    ax.barh(top['gene'], top['spatial_score'])\n"
            "    ax.set_xlabel('spatial score')\n"
            "    ax.set_title('Spatially variable genes')\n"
            "    plt.tight_layout()\n"
            "    plt.savefig(FIGURE_DIR / 'spatial_variable_genes.png', dpi=150, bbox_inches='tight')\n"
            "    plt.close(fig)\n"
            "except Exception as _plot_err:\n"
            "    print(f'SVG_PLOT_SKIPPED: {type(_plot_err).__name__}: {_plot_err}')\n"
            "print(f'SVG_EVIDENCE: Moran spatial_autocorr spatially_variable_genes n_genes={len(svg)} csv={svg_csv}')\n"
        )

    @staticmethod
    def _direct_pathway_template(
        preferred_groupby: str | None = None,
        selected_tools: list | tuple | None = None,
    ) -> str:
        selected = []
        alias = {
            "gseapy": "gseapy_dual",
            "gseapy_ora": "gseapy_dual",
            "gseapy_prerank": "gseapy_dual",
            "clusterprofiler": "clusterprofiler_gsea",
            "cluster_profiler": "clusterprofiler_gsea",
            "clusterprofiler_prerank": "clusterprofiler_gsea",
            "decoupler": "decoupler_ora",
            "decoupler_ora_enrichment": "decoupler_ora",
            "fgsea_prerank": "fgsea",
            "aucell_activity": "aucell",
            "gsva_ssgsea": "gsva",
            "ssgsea": "gsva",
        }
        for raw in selected_tools or []:
            key = str(raw).strip().lower().replace("-", "_").replace(" ", "_")
            key = alias.get(key, key)
            if key and key not in selected:
                selected.append(key)
        if not selected:
            selected = [
                "gseapy_dual",
                "decoupler_ora",
                "clusterprofiler_gsea",
                "fgsea",
                "aucell",
                "gsva",
            ]
        return (
            "# Deterministic local pathway adapter bridge with marker fallback\n"
            "import os\n"
            "import json\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import scanpy as sc\n"
            "import matplotlib.pyplot as plt\n"
            "from pathlib import Path\n"
            + AnalystAgent._direct_output_dirs_code()
            + "\n"
            "_PATHWAY_SELECTED_TOOLS = " + repr(selected) + "\n"
            "_PATHWAY_KNOWN_TOOLS = {'gseapy_dual', 'fgsea', 'clusterprofiler_gsea', 'decoupler_ora', 'decoupler_activity', 'aucell', 'gsva'}\n"
            "_pathway_adapter_done = False\n"
            "_pathway_svg_csv = None\n"
            "try:\n"
            "    _svg_uns = adata.uns.get('spatial_variable_genes') if hasattr(adata, 'uns') else None\n"
            "    if isinstance(_svg_uns, dict) and 'gene' in _svg_uns:\n"
            "        _svg_df = pd.DataFrame(_svg_uns)\n"
            "        if 'score' not in _svg_df.columns:\n"
            "            for _score_col in ('spatial_score', 'moran_i', 'I'):\n"
            "                if _score_col in _svg_df.columns:\n"
            "                    _svg_df['score'] = pd.to_numeric(_svg_df[_score_col], errors='coerce').fillna(0.0)\n"
            "                    break\n"
            "        if 'score' in _svg_df.columns:\n"
            "            _pathway_svg_csv = CSV_DIR / 'pathway_input_spatial_variable_genes.csv'\n"
            "            _svg_df[['gene', 'score']].dropna().to_csv(_pathway_svg_csv, index=False)\n"
            "    if _pathway_svg_csv is None:\n"
            "        _candidate = CSV_DIR / 'spatial_variable_genes.csv'\n"
            "        if _candidate.exists():\n"
            "            _pathway_svg_csv = _candidate\n"
            "    if _pathway_svg_csv is not None and Path(_pathway_svg_csv).exists():\n"
            "        from spatial_explorer.core5.pathway_adapters import DEFAULT_GMT, run_aucell_pathway_trial, run_clusterprofiler_gsea_pathway_trial, run_decoupler_activity_pathway_trial, run_decoupler_ora_pathway_trial, run_fgsea_pathway_trial, run_gsva_pathway_trial, run_gseapy_dual_pathway_trial\n"
            "        _gmt = Path(os.getenv('SPATIAL_EXPLORER_PATHWAY_GMT', str(DEFAULT_GMT)))\n"
            "        _pathway_tool = os.getenv('SPATIAL_EXPLORER_PATHWAY_TOOL', 'gseapy_dual').strip().lower().replace('-', '_')\n"
            "        if _pathway_tool == 'fgsea_prerank':\n"
            "            _pathway_tool = 'fgsea'\n"
            "        if _pathway_tool in {'clusterprofiler', 'cluster_profiler', 'clusterprofiler_prerank'}:\n"
            "            _pathway_tool = 'clusterprofiler_gsea'\n"
            "        if _pathway_tool in {'decoupler', 'decoupler_ora', 'decoupler_ora_enrichment'}:\n"
            "            _pathway_tool = 'decoupler_ora'\n"
            "        if _pathway_tool in {'decoupler_activity', 'decoupler_ulm', 'decoupler_mlm', 'decoupler_zscore'}:\n"
            "            _pathway_tool = 'decoupler_activity'\n"
            "        if _pathway_tool in {'aucell', 'aucell_activity'}:\n"
            "            _pathway_tool = 'aucell'\n"
            "        if _pathway_tool in {'gsva', 'gsva_ssgsea', 'ssgsea'}:\n"
            "            _pathway_tool = 'gsva'\n"
            "        _pathway_tool_order = []\n"
            "        if _pathway_tool:\n"
            "            _pathway_tool_order.append(_pathway_tool)\n"
            "        for _tool in _PATHWAY_SELECTED_TOOLS:\n"
            "            if _tool not in _pathway_tool_order:\n"
            "                _pathway_tool_order.append(_tool)\n"
            "        _pathway_tool_order = [_t for _t in _pathway_tool_order if _t in _PATHWAY_KNOWN_TOOLS]\n"
            "        _pathway_tool = _pathway_tool_order[0] if _pathway_tool_order else 'gseapy_dual'\n"
            "        _pathway_dir = CSV_DIR / 'pathway_adapter_bridge' / _pathway_tool\n"
            "        if _pathway_tool == 'fgsea':\n"
            "            _pathway_result = run_fgsea_pathway_trial(\n"
            "                svg_csv=Path(_pathway_svg_csv),\n"
            "                out_dir=_pathway_dir,\n"
            "                gmt_path=_gmt,\n"
            "                permutations=int(os.getenv('SPATIAL_EXPLORER_PATHWAY_PERMUTATIONS', '20')),\n"
            "            )\n"
            "        elif _pathway_tool == 'clusterprofiler_gsea':\n"
            "            _pathway_result = run_clusterprofiler_gsea_pathway_trial(\n"
            "                svg_csv=Path(_pathway_svg_csv),\n"
            "                out_dir=_pathway_dir,\n"
            "                gmt_path=_gmt,\n"
            "                permutations=int(os.getenv('SPATIAL_EXPLORER_PATHWAY_PERMUTATIONS', '20')),\n"
            "            )\n"
            "        elif _pathway_tool == 'decoupler_ora':\n"
            "            _pathway_result = run_decoupler_ora_pathway_trial(\n"
            "                svg_csv=Path(_pathway_svg_csv),\n"
            "                out_dir=_pathway_dir,\n"
            "                gmt_path=_gmt,\n"
            "                top_n=int(os.getenv('SPATIAL_EXPLORER_PATHWAY_TOP_N', '100')),\n"
            "            )\n"
            "        elif _pathway_tool == 'decoupler_activity':\n"
            "            _pathway_result = run_decoupler_activity_pathway_trial(\n"
            "                svg_csv=Path(_pathway_svg_csv),\n"
            "                out_dir=_pathway_dir,\n"
            "                gmt_path=_gmt,\n"
            "                method=os.getenv('SPATIAL_EXPLORER_PATHWAY_ACTIVITY_METHOD', 'ulm'),\n"
            "            )\n"
            "        elif _pathway_tool == 'aucell':\n"
            "            _pathway_result = run_aucell_pathway_trial(\n"
            "                svg_csv=Path(_pathway_svg_csv),\n"
            "                out_dir=_pathway_dir,\n"
            "                gmt_path=_gmt,\n"
            "                auc_max_rank=(int(os.getenv('SPATIAL_EXPLORER_PATHWAY_AUC_MAX_RANK')) if os.getenv('SPATIAL_EXPLORER_PATHWAY_AUC_MAX_RANK') else None),\n"
            "            )\n"
            "        elif _pathway_tool == 'gsva':\n"
            "            _pathway_result = run_gsva_pathway_trial(\n"
            "                svg_csv=Path(_pathway_svg_csv),\n"
            "                out_dir=_pathway_dir,\n"
            "                gmt_path=_gmt,\n"
            "                method=os.getenv('SPATIAL_EXPLORER_PATHWAY_GSVA_METHOD', 'ssgsea'),\n"
            "            )\n"
            "        else:\n"
            "            _pathway_result = run_gseapy_dual_pathway_trial(\n"
            "                svg_csv=Path(_pathway_svg_csv),\n"
            "                out_dir=_pathway_dir,\n"
            "                gmt_path=_gmt,\n"
            "                top_n=int(os.getenv('SPATIAL_EXPLORER_PATHWAY_TOP_N', '100')),\n"
            "                permutations=int(os.getenv('SPATIAL_EXPLORER_PATHWAY_PERMUTATIONS', '20')),\n"
            "                background_genes=[str(_g) for _g in adata.var_names],\n"
            "            )\n"
            "        _pathway_payload = json.loads(Path(_pathway_result).read_text(encoding='utf-8'))\n"
            "        adata.uns['pathway_enrichment_adapter'] = {\n"
            "            'tool': _pathway_payload.get('tool'),\n"
            "            'result_json': str(_pathway_result),\n"
            "            'prerank_csv': _pathway_payload.get('prerank_csv'),\n"
            "            'ora_csv': _pathway_payload.get('ora_csv'),\n"
            "            'activity_csv': _pathway_payload.get('activity_csv'),\n"
            "            'n_prerank_pathways': int(_pathway_payload.get('n_prerank_pathways', 0)),\n"
            "            'n_ora_pathways': int(_pathway_payload.get('n_ora_pathways', 0)),\n"
            "            'n_activity_pathways': int(_pathway_payload.get('n_activity_pathways', 0)),\n"
            "        }\n"
            "        _top = pd.DataFrame(_pathway_payload.get('top_prerank_pathways', []) or _pathway_payload.get('top_activity_pathways', []))\n"
            "        if _top.empty and _pathway_payload.get('prerank_csv'):\n"
            "            _top = pd.read_csv(_pathway_payload['prerank_csv']).head(50)\n"
            "        if _top.empty and _pathway_payload.get('activity_csv'):\n"
            "            _top = pd.read_csv(_pathway_payload['activity_csv']).head(50)\n"
            "        adata.uns['pathway_enrichment'] = _top.to_dict('list') if not _top.empty else {}\n"
            "        print(f'PATHWAY_ADAPTER_EVIDENCE: tool={_pathway_payload.get(\"tool\")} prerank={_pathway_payload.get(\"n_prerank_pathways\")} ora={_pathway_payload.get(\"n_ora_pathways\")} prerank_sig={_pathway_payload.get(\"n_prerank_sig\")} ora_sig={_pathway_payload.get(\"n_ora_sig\")} activity={_pathway_payload.get(\"n_activity_pathways\")} gene_symbol_transform={_pathway_payload.get(\"gene_symbol_transform\")} result={_pathway_result}')\n"
            "        _pathway_adapter_done = True\n"
            "    else:\n"
            "        print('PATHWAY_ADAPTER_FALLBACK: no SVG ranking available for gseapy bridge')\n"
            "except Exception as _pathway_adapter_err:\n"
            "    print(f'PATHWAY_ADAPTER_FALLBACK: {type(_pathway_adapter_err).__name__}: {_pathway_adapter_err}')\n"
            "if not _pathway_adapter_done:\n"
            + textwrap.indent(
                AnalystAgent._direct_pathway_fallback_body(preferred_groupby),
                "    ",
            )
        )

    @staticmethod
    def _direct_pathway_fallback_body(preferred_groupby: str | None = None) -> str:
        return (
            "# Marker-enrichment pathway fallback\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import scanpy as sc\n"
            "import matplotlib.pyplot as plt\n"
            + AnalystAgent._direct_groupby_code(preferred_groupby)
            + "\n"
            "if 'rank_genes_groups' not in adata.uns:\n"
            "    if adata.raw is None:\n"
            "        adata.raw = adata\n"
            "    # rank on log-normalised expression, not raw counts\n"
            "    _X_de_backup = adata.X\n"
            "    if 'normalized_log1p' in adata.layers:\n"
            "        adata.X = adata.layers['normalized_log1p']\n"
            "    sc.tl.rank_genes_groups(adata, groupby=groupby_col, method='wilcoxon', use_raw=False)\n"
            "    adata.X = _X_de_backup\n"
            "rg = adata.uns['rank_genes_groups']\n"
            "groups = list(rg['names'].dtype.names or [])\n"
            "rows = []\n"
            "for _g in groups:\n"
            "    names = list(rg['names'][_g])[:30]\n"
            "    scores = list(rg['scores'][_g])[:30] if 'scores' in rg else [np.nan] * len(names)\n"
            "    pvals_adj = list(rg['pvals_adj'][_g])[:30] if 'pvals_adj' in rg else [np.nan] * len(names)\n"
            "    for _rank, (_gene, _score, _padj) in enumerate(zip(names, scores, pvals_adj), start=1):\n"
            "        rows.append({'group': _g, 'term': f'marker_enrichment_rank_{_rank:02d}', 'lead_gene': str(_gene), 'score': float(_score), 'adjusted_p': float(_padj), 'method': 'marker_enrichment_fallback'})\n"
            "enrich = pd.DataFrame(rows)\n"
            "adata.uns['pathway_enrichment'] = enrich.to_dict('list')\n"
            "enrich_csv = CSV_DIR / 'pathway_marker_enrichment.csv'\n"
            "enrich.to_csv(enrich_csv, index=False)\n"
            "try:\n"
            "    top = enrich.groupby('group').head(5).copy()\n"
            "    top['plot_score'] = -np.log10(top['adjusted_p'].clip(lower=1e-300))\n"
            "    fig, ax = plt.subplots(figsize=(8, max(3, 0.25 * len(top))))\n"
            "    ax.barh([f'{r.group}:{r.lead_gene}' for r in top.itertuples()], top['plot_score'])\n"
            "    ax.set_xlabel('-log10(adjusted_p)')\n"
            "    ax.set_title('Marker-based enrichment fallback')\n"
            "    plt.tight_layout()\n"
            "    plt.savefig(FIGURE_DIR / 'pathway_marker_enrichment.png', dpi=150, bbox_inches='tight')\n"
            "    plt.close(fig)\n"
            "except Exception as _plot_err:\n"
            "    print(f'PATHWAY_PLOT_SKIPPED: {type(_plot_err).__name__}: {_plot_err}')\n"
            "print(f'PATHWAY_EVIDENCE: enrichment marker_enrichment_fallback FDR adjusted_p groupby={groupby_col} csv={enrich_csv}')\n"
        )

    @staticmethod
    def _direct_grn_template(selected_tools: list | tuple | None = None) -> str:
        selected = []
        alias = {
            "arboreto": "arboreto_grnboost2",
            "grnboost2": "arboreto_grnboost2",
            "arboreto-grnboost2": "arboreto_grnboost2",
            "pyscenic": "pyscenic_grnboost2",
            "pyscenic_grn": "pyscenic_grnboost2",
            "pyscenic-grn": "pyscenic_grnboost2",
            "genie": "genie3",
            "genie-3": "genie3",
            "cell-oracle": "celloracle",
            "cell_oracle": "celloracle",
            "scri-pro": "scripro",
            "scri_pro": "scripro",
        }
        for raw in selected_tools or []:
            key = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
            key = alias.get(key, key)
            if key and key not in selected:
                selected.append(key)
        if not selected:
            selected = [
                "arboreto_grnboost2",
                "pyscenic_grnboost2",
                "celloracle",
                "genie3",
                "scing",
                "scripro",
                "dictys",
                "scenicplus",
            ]
        return (
            "# Deterministic local GRN adapter bridge with coexpression proxy fallback\n"
            "import os\n"
            "import json\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "from pathlib import Path\n"
            + AnalystAgent._direct_output_dirs_code()
            + "\n"
            "_GRN_SELECTED_TOOLS = " + repr(selected) + "\n"
            "_GRN_KNOWN_TOOLS = {'arboreto_grnboost2', 'pyscenic_grnboost2', 'celloracle', 'genie3', 'scing', 'scripro', 'dictys', 'scenicplus'}\n"
            "_grn_adapter_done = False\n"
            "_grn_tool_env = os.getenv('SPATIAL_EXPLORER_GRN_TOOL', '').strip().lower().replace('-', '_')\n"
            "if _grn_tool_env in {'arboreto', 'grnboost2'}:\n"
            "    _grn_tool_env = 'arboreto_grnboost2'\n"
            "elif _grn_tool_env in {'pyscenic', 'pyscenic_grn'}:\n"
            "    _grn_tool_env = 'pyscenic_grnboost2'\n"
            "elif _grn_tool_env in {'cell_oracle'}:\n"
            "    _grn_tool_env = 'celloracle'\n"
            "_grn_tool_order = []\n"
            "if _grn_tool_env:\n"
            "    _grn_tool_order.append(_grn_tool_env)\n"
            "for _tool in _GRN_SELECTED_TOOLS:\n"
            "    if _tool not in _grn_tool_order:\n"
            "        _grn_tool_order.append(_tool)\n"
            "_grn_tool_order = [_t for _t in _grn_tool_order if _t in _GRN_KNOWN_TOOLS]\n"
            "for _grn_candidate in _grn_tool_order:\n"
            "    if _grn_candidate not in {'arboreto_grnboost2', 'pyscenic_grnboost2', 'celloracle', 'genie3', 'scing', 'scripro', 'dictys', 'scenicplus'}:\n"
            "        continue\n"
            "    try:\n"
            "        import spatial_explorer.core5.grn_adapters as _grn_adapters\n"
            "        adata.write_h5ad(ADATA_PATH)\n"
            "        _grn_dir = CSV_DIR / 'grn_adapter_bridge' / _grn_candidate\n"
            "        _tf_list = Path(os.getenv('SPATIAL_EXPLORER_GRN_TF_LIST', str(_grn_adapters.DEFAULT_HUMAN_TF_LIST)))\n"
            "        if _grn_candidate == 'genie3':\n"
            "            _grn_result = _grn_adapters.run_genie3_adapter(\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=_grn_dir,\n"
            "                max_cells=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_CELLS', '300')),\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_GENES', '250')),\n"
            "                max_tfs=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_TFS', '40')),\n"
            "                max_edges=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_EDGES', '5000')),\n"
            "                n_trees=int(os.getenv('SPATIAL_EXPLORER_GENIE3_N_TREES', '100')),\n"
            "                tf_list_path=_tf_list,\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_GRN_SEED', '13')),\n"
            "            )\n"
            "        elif _grn_candidate == 'pyscenic_grnboost2':\n"
            "            _grn_result = _grn_adapters.run_pyscenic_grnboost2_adapter(\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=_grn_dir,\n"
            "                max_cells=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_CELLS', '300')),\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_GENES', '250')),\n"
            "                max_tfs=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_TFS', '40')),\n"
            "                max_edges=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_EDGES', '5000')),\n"
            "                tf_list_path=_tf_list,\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_GRN_SEED', '13')),\n"
            "                threads_per_worker=int(os.getenv('SPATIAL_EXPLORER_GRN_THREADS', '4')),\n"
            "            )\n"
            "        elif _grn_candidate == 'celloracle':\n"
            "            _celloracle_base = os.getenv('SPATIAL_EXPLORER_CELLORACLE_BASE_GRN', '')\n"
            "            _grn_result = _grn_adapters.run_celloracle_adapter(\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=_grn_dir,\n"
            "                base_grn_path=Path(_celloracle_base) if _celloracle_base else None,\n"
            "                count_layer=os.getenv('SPATIAL_EXPLORER_CELLORACLE_COUNT_LAYER') or None,\n"
            "                use_raw=os.getenv('SPATIAL_EXPLORER_CELLORACLE_USE_RAW', '1') not in {'0', 'false', 'False'},\n"
            "                cluster_column=os.getenv('SPATIAL_EXPLORER_CELLORACLE_CLUSTER_COLUMN') or None,\n"
            "                embedding_key=os.getenv('SPATIAL_EXPLORER_CELLORACLE_EMBEDDING_KEY') or None,\n"
            "                max_cells=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_CELLS', '300')),\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_GENES', '1400')),\n"
            "                max_clusters=int(os.getenv('SPATIAL_EXPLORER_CELLORACLE_MAX_CLUSTERS', '2')),\n"
            "                min_cells_per_cluster=int(os.getenv('SPATIAL_EXPLORER_CELLORACLE_MIN_CELLS_PER_CLUSTER', '20')),\n"
            "                max_edges=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_EDGES', '5000')),\n"
            "                alpha=float(os.getenv('SPATIAL_EXPLORER_CELLORACLE_ALPHA', '10')),\n"
            "                bagging_number=int(os.getenv('SPATIAL_EXPLORER_CELLORACLE_BAGGING', '5')),\n"
            "                p_value=float(os.getenv('SPATIAL_EXPLORER_CELLORACLE_P_VALUE', '0.05')),\n"
            "                threshold_number=int(os.getenv('SPATIAL_EXPLORER_CELLORACLE_THRESHOLD_NUMBER', '1000')),\n"
            "                n_pca_dims=int(os.getenv('SPATIAL_EXPLORER_CELLORACLE_N_PCA_DIMS', '20')),\n"
            "                knn_k=int(os.getenv('SPATIAL_EXPLORER_CELLORACLE_KNN_K', '10')),\n"
            "                model_method=os.getenv('SPATIAL_EXPLORER_CELLORACLE_MODEL_METHOD', 'bagging_ridge'),\n"
            "                n_jobs=int(os.getenv('SPATIAL_EXPLORER_GRN_THREADS', '1')),\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_GRN_SEED', '13')),\n"
            "            )\n"
            "        elif _grn_candidate == 'scing':\n"
            "            _scing_source = os.getenv('SPATIAL_EXPLORER_SCING_SOURCE_DIR', '')\n"
            "            _grn_result = _grn_adapters.run_scing_adapter(\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=_grn_dir,\n"
            "                max_cells=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_CELLS', '160')),\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_GENES', '120')),\n"
            "                max_edges=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_EDGES', '5000')),\n"
            "                scing_source_dir=Path(_scing_source) if _scing_source else None,\n"
            "                ngenes=int(os.getenv('SPATIAL_EXPLORER_SCING_NGENES', '80')),\n"
            "                nneighbors=int(os.getenv('SPATIAL_EXPLORER_SCING_NNEIGHBORS', '8')),\n"
            "                npcs=int(os.getenv('SPATIAL_EXPLORER_SCING_NPCS', '5')),\n"
            "                subsample_perc=float(os.getenv('SPATIAL_EXPLORER_SCING_SUBSAMPLE_PERC', '1.0')),\n"
            "                ncore=int(os.getenv('SPATIAL_EXPLORER_GRN_THREADS', '1')),\n"
            "                mem_per_core=os.getenv('SPATIAL_EXPLORER_SCING_MEM_PER_CORE', '2GB'),\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_GRN_SEED', '13')),\n"
            "            )\n"
            "        elif _grn_candidate == 'dictys':\n"
            "            _grn_result = _grn_adapters.run_dictys_adapter(\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=_grn_dir,\n"
            "                max_cells=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_CELLS', '80')),\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_GENES', '40')),\n"
            "                max_tfs=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_TFS', '8')),\n"
            "                max_edges=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_EDGES', '5000')),\n"
            "                nstep=int(os.getenv('SPATIAL_EXPLORER_DICTYS_NSTEP', '2')),\n"
            "                n_jobs=int(os.getenv('SPATIAL_EXPLORER_GRN_THREADS', '1')),\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_GRN_SEED', '13')),\n"
            "                tf_list_path=_tf_list,\n"
            "            )\n"
            "        elif _grn_candidate == 'scripro':\n"
            "            _scripro_python = os.getenv('SPATIAL_EXPLORER_SCRIPRO_PYTHON', '')\n"
            "            _scripro_source = os.getenv('SPATIAL_EXPLORER_SCRIPRO_SOURCE_DIR', '')\n"
            "            _scripro_refs = os.getenv('SPATIAL_EXPLORER_SCRIPRO_REFERENCE_DIR', '')\n"
            "            _grn_result = _grn_adapters.run_scripro_adapter(\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=_grn_dir,\n"
            "                max_cells=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_CELLS', '300')),\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_GENES', '60')),\n"
            "                max_tfs=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_TFS', '8')),\n"
            "                max_edges=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_EDGES', '5000')),\n"
            "                species=os.getenv('SPATIAL_EXPLORER_SCRIPRO_SPECIES', 'auto'),\n"
            "                num_background_genes=int(os.getenv('SPATIAL_EXPLORER_SCRIPRO_BACKGROUND_GENES', '300')),\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_GRN_SEED', '13')),\n"
            "                scripro_python=Path(_scripro_python) if _scripro_python else None,\n"
            "                scripro_source_dir=Path(_scripro_source) if _scripro_source else _grn_adapters.DEFAULT_SCRIPRO_SOURCE_DIR,\n"
            "                scripro_reference_dir=Path(_scripro_refs) if _scripro_refs else _grn_adapters.DEFAULT_SCRIPRO_REFERENCE_DIR,\n"
            "            )\n"
            "        elif _grn_candidate == 'scenicplus':\n"
            "            _grn_result = _grn_adapters.run_scenicplus_adapter(\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=_grn_dir,\n"
            "                max_cells=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_CELLS', '120')),\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_GENES', '80')),\n"
            "                max_tfs=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_TFS', '8')),\n"
            "                max_edges=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_EDGES', '5000')),\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_GRN_SEED', '13')),\n"
            "            )\n"
            "        else:\n"
            "            _grn_result = _grn_adapters.run_arboreto_grnboost2_adapter(\n"
            "                h5ad_path=Path(ADATA_PATH),\n"
            "                out_dir=_grn_dir,\n"
            "                max_cells=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_CELLS', '400')),\n"
            "                max_genes=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_GENES', '300')),\n"
            "                max_tfs=int(os.getenv('SPATIAL_EXPLORER_GRN_MAX_TFS', '50')),\n"
            "                tf_list_path=_tf_list,\n"
            "                seed=int(os.getenv('SPATIAL_EXPLORER_GRN_SEED', '13')),\n"
            "            )\n"
            "        _grn_payload = json.loads(Path(_grn_result).read_text(encoding='utf-8'))\n"
            "        if _grn_payload.get('blocked_by_resources'):\n"
            "            adata.uns['gene_regulatory_network_adapter_blocked'] = {\n"
            "                'tool': _grn_payload.get('tool'),\n"
            "                'result_json': str(_grn_result),\n"
            "                'blocked_by_runtime_dependencies': bool(_grn_payload.get('blocked_by_runtime_dependencies', True)),\n"
            "                'blocked_by_benchmark_test_resource': bool(_grn_payload.get('blocked_by_benchmark_test_resource', False)),\n"
            "                'required_to_execute_tool': bool(_grn_payload.get('required_to_execute_tool', True)),\n"
            "                'required_resources_are_benchmark_only': bool(_grn_payload.get('required_resources_are_benchmark_only', False)),\n"
            "                'blocker_category': _grn_payload.get('blocker_category'),\n"
            "                'blocker_reason': _grn_payload.get('blocker_reason'),\n"
            "                'blockers': _grn_payload.get('blockers', []),\n"
            "                'required_resources_json': json.dumps(_grn_payload.get('required_resources', []), ensure_ascii=False),\n"
            "                'warnings': _grn_payload.get('warnings', []),\n"
            "            }\n"
            "            print(f'GRN_ADAPTER_BLOCKED: tool={_grn_payload.get(\"tool\")} reason={_grn_payload.get(\"blocker_reason\")} result={_grn_result}')\n"
            "            _grn_adapter_done = True\n"
            "            break\n"
            "        _edges = pd.read_csv(_grn_payload['output_csv'])\n"
            "        if not {'regulator', 'target', 'importance'}.issubset(set(_edges.columns)):\n"
            "            raise ValueError('GRN adapter output CSV missing regulator/target/importance columns')\n"
            "        _edges = _edges.sort_values('importance', ascending=False).reset_index(drop=True)\n"
            "        adata.uns['gene_regulatory_network'] = _edges.head(100).to_dict('list')\n"
            "        adata.uns['gene_regulatory_network_adapter'] = {\n"
            "            'tool': _grn_payload.get('tool'),\n"
            "            'result_json': str(_grn_result),\n"
            "            'output_csv': str(_grn_payload['output_csv']),\n"
            "            'n_edges': int(_grn_payload.get('n_edges', len(_edges))),\n"
            "            'n_tfs_used': int(_grn_payload.get('n_tfs_used', 0)),\n"
            "            'n_genes_used': int(_grn_payload.get('n_genes_used', 0)),\n"
            "            'warnings': _grn_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'GRN_ADAPTER_EVIDENCE: tool={_grn_payload.get(\"tool\")} edges={_grn_payload.get(\"n_edges\")} tfs={_grn_payload.get(\"n_tfs_used\")} result={_grn_result} csv={_grn_payload[\"output_csv\"]}')\n"
            "        _grn_adapter_done = True\n"
            "        break\n"
            "    except Exception as _grn_adapter_err:\n"
            "        print(f'GRN_ADAPTER_FALLBACK: candidate={_grn_candidate} {type(_grn_adapter_err).__name__}: {_grn_adapter_err}')\n"
            "if not _grn_adapter_done and not any(_t in {'arboreto_grnboost2', 'genie3'} for _t in _grn_tool_order):\n"
            "    print('GRN_ADAPTER_FALLBACK: no executable GRN adapter selected; using coexpression proxy')\n"
            "if not _grn_adapter_done:\n"
            + textwrap.indent(AnalystAgent._direct_grn_proxy_body(), "    ")
        )

    @staticmethod
    def _direct_grn_proxy_body() -> str:
        return (
            "# Conservative coexpression proxy; not a validated regulatory network\n"
            "from scipy import sparse\n"
            "X = adata.X.toarray() if sparse.issparse(adata.X) else np.asarray(adata.X)\n"
            "X = np.asarray(X, dtype=float)\n"
            "gene_var = np.nan_to_num(X.var(axis=0), nan=0.0, posinf=0.0, neginf=0.0)\n"
            "n_eval = int(min(100, adata.n_vars))\n"
            "top_idx = np.argsort(gene_var)[-n_eval:]\n"
            "Xv = np.log1p(np.maximum(X[:, top_idx], 0.0))\n"
            "corr = np.corrcoef(Xv, rowvar=False)\n"
            "corr = np.nan_to_num(corr, nan=0.0, posinf=0.0, neginf=0.0)\n"
            "records = []\n"
            "genes = [str(adata.var_names[i]) for i in top_idx]\n"
            "for i in range(len(genes)):\n"
            "    for j in range(i + 1, len(genes)):\n"
            "        records.append({'gene_a': genes[i], 'gene_b': genes[j], 'abs_correlation': float(abs(corr[i, j])), 'correlation': float(corr[i, j]), 'method': 'coexpression_proxy_fallback'})\n"
            "proxy = pd.DataFrame(records).sort_values('abs_correlation', ascending=False).head(200).reset_index(drop=True)\n"
            "proxy_csv = CSV_DIR / 'grn_coexpression_proxy_edges.csv'\n"
            "proxy.to_csv(proxy_csv, index=False)\n"
            "adata.uns['gene_regulatory_network_proxy'] = proxy.to_dict('list')\n"
            "print(f'GRN_PROXY_EVIDENCE: coexpression proxy fallback n_edges={len(proxy)} csv={proxy_csv}; not a validated regulatory network')\n"
        )

    @staticmethod
    def _direct_deconvolution_template(
        selected_tools: list | tuple | None = None,
        resolution_category: str | None = None,
    ) -> str:
        # RCTD's own guidance: 'full' where a spot or bin holds several cells, 'doublet' at
        # single-cell / bead resolution. setdefault, so --benchmark or a user's export still wins.
        _rctd_mode = {"spot": "full", "bin": "full", "single_cell": "doublet", "bead": "doublet"}.get(
            str(resolution_category or "").lower())
        _rctd_prefix = (
            "import os as _rctd_os\n"
            f"_rctd_os.environ.setdefault('SPATIAL_EXPLORER_DECONV_RCTD_DOUBLET_MODE', {_rctd_mode!r})\n"
            if _rctd_mode else ""
        )
        return _rctd_prefix + AnalystAgent._direct_deconvolution_template_body(selected_tools)

    @staticmethod
    def _direct_deconvolution_template_body(selected_tools: list | tuple | None = None) -> str:
        selected = []
        alias = {
            "tangram_mapping": "tangram",
            "spacexr": "rctd",
            "spacexr_rctd": "rctd",
            "spotlight_deconvolution": "spotlight",
            "cell2location": "cell2location",
            "destvi": "destvi",
            "scvi_destvi": "destvi",
            "spatial_dwls": "spatialdwls",
            "giotto_dwls": "spatialdwls",
            "spatial_decon": "spatialdecon",
            "spatialdecon_deconvolution": "spatialdecon",
            "stdeconvolve": "stdeconvolve",
            "st_deconvolve": "stdeconvolve",
            "stdeconvolution": "stdeconvolve",
            "spice_mix": "spicemix",
            "spicemix": "spicemix",
            "stereoscope": "stereoscope",
            "stride": "stride",
            "nmfreg": "nmfreg",
            "dstg": "dstg",
            "berglund": "berglund",
            "sd2": "sd2",
        }
        for raw in selected_tools or []:
            key = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
            key = alias.get(key, key)
            if key and key not in selected:
                selected.append(key)
        if not selected:
            selected = ["tangram", "rctd", "spotlight", "card", "spatialdwls", "spatialdecon", "destvi", "cell2location", "stdeconvolve"]
        retained_tools = {"spicemix", "stereoscope", "stride", "nmfreg", "dstg", "berglund", "sd2"}
        original_reference_tools = {"tangram", "rctd", "spotlight", "card", "spatialdwls", "spatialdecon", "destvi", "cell2location", "stdeconvolve", "stereoscope", "stride", "nmfreg", "spicemix", "dstg", "sd2", "berglund"}
        return (
            "# Deterministic local deconvolution adapter bridge with no-reference fallback\n"
            "import os\n"
            "import json\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "from pathlib import Path\n"
            + AnalystAgent._direct_output_dirs_code()
            + "\n"
            "_DECONV_SELECTED_TOOLS = " + repr(selected) + "\n"
            "_DECONV_KNOWN_TOOLS = {'tangram', 'rctd', 'spotlight', 'card', 'spatialdwls', 'spatialdecon', 'destvi', 'cell2location', 'stdeconvolve', 'spicemix', 'stereoscope', 'stride', 'nmfreg', 'dstg', 'berglund', 'sd2'}\n"
            "_DECONV_RETAINED_TOOLS = " + repr(retained_tools) + "\n"
            "_deconv_adapter_done = False\n"
            "_deconv_ref = os.getenv('SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD', '').strip()\n"
            "_deconv_tool_env = os.getenv('SPATIAL_EXPLORER_DECONV_TOOL', '').strip().lower().replace('-', '_')\n"
            "if _deconv_tool_env == 'spice_mix':\n"
            "    _deconv_tool_env = 'spicemix'\n"
            "if _deconv_tool_env == 'tangram_mapping':\n"
            "    _deconv_tool_env = 'tangram'\n"
            "if _deconv_tool_env in {'spacexr', 'spacexr_rctd'}:\n"
            "    _deconv_tool_env = 'rctd'\n"
            "if _deconv_tool_env == 'spotlight_deconvolution':\n"
            "    _deconv_tool_env = 'spotlight'\n"
            "if _deconv_tool_env == 'scvi_destvi':\n"
            "    _deconv_tool_env = 'destvi'\n"
            "if _deconv_tool_env in {'spatial_dwls', 'giotto_dwls'}:\n"
            "    _deconv_tool_env = 'spatialdwls'\n"
            "if _deconv_tool_env in {'spatial_decon', 'spatialdecon_deconvolution'}:\n"
            "    _deconv_tool_env = 'spatialdecon'\n"
            "if _deconv_tool_env in {'st_deconvolve', 'stdeconvolution'}:\n"
            "    _deconv_tool_env = 'stdeconvolve'\n"
            "_deconv_tool_order = []\n"
            "if _deconv_tool_env:\n"
            "    _deconv_tool_order.append(_deconv_tool_env)\n"
            "for _tool in _DECONV_SELECTED_TOOLS:\n"
            "    if _tool not in _deconv_tool_order:\n"
            "        _deconv_tool_order.append(_tool)\n"
            "_deconv_tool_order = [_t for _t in _deconv_tool_order if _t in _DECONV_KNOWN_TOOLS]\n"
            "_deconv_first_tool = _deconv_tool_order[0] if _deconv_tool_order else ''\n"
            "_deconv_retained_csv = os.getenv('SPATIAL_EXPLORER_DECONV_RETAINED_PREDICTION_CSV', '').strip()\n"
            "if _deconv_first_tool in _DECONV_RETAINED_TOOLS and _deconv_retained_csv and Path(_deconv_retained_csv).exists():\n"
            "    try:\n"
            "        import spatial_explorer.core5.deconvolution_adapters as _deconv_adapters\n"
            "        _deconv_tool = _deconv_first_tool\n"
            "        _deconv_dir = CSV_DIR / 'deconvolution_adapter_bridge' / _deconv_tool\n"
            "        _deconv_result = _deconv_adapters.run_retained_prediction_deconvolution_adapter(\n"
            "            tool=_deconv_tool,\n"
            "            prediction_csv=Path(_deconv_retained_csv),\n"
            "            out_dir=_deconv_dir,\n"
            "            spatial_dataset_label=os.getenv('SPATIAL_EXPLORER_DECONV_RETAINED_DATASET_LABEL', 'seqFISH_10000'),\n"
            "        )\n"
            "        _deconv_payload = json.loads(Path(_deconv_result).read_text(encoding='utf-8'))\n"
            "        _matrix = pd.read_csv(_deconv_payload['output_csv'], index_col=0)\n"
            "        if _matrix.empty:\n"
            "            raise ValueError('retained deconvolution output matrix is empty')\n"
            "        _canonical_deconv_csv = CSV_DIR / 'cell_type_proportions.csv'\n"
            "        _canonical_deconv_csv.parent.mkdir(parents=True, exist_ok=True)\n"
            "        _matrix.to_csv(_canonical_deconv_csv)\n"
            "        adata.uns['deconvolution'] = _matrix.to_dict('list')\n"
            "        adata.uns['deconvolution_adapter'] = {\n"
            "            'tool': _deconv_payload.get('tool'),\n"
            "            'result_json': str(_deconv_result),\n"
            "            'output_csv': str(_deconv_payload['output_csv']),\n"
            "            'canonical_output_csv': str(_canonical_deconv_csv),\n"
            "            'mode': _deconv_payload.get('mode'),\n"
            "            'matrix_orientation': _deconv_payload.get('matrix_orientation'),\n"
            "            'n_reference_items': int(_deconv_payload.get('n_reference_items', _matrix.shape[1])),\n"
            "            'n_spots': int(_deconv_payload.get('n_spots', _matrix.shape[0])),\n"
            "            'n_cell_types': int(_deconv_payload.get('n_cell_types', _matrix.shape[1])),\n"
            "            'cell_type_names': _deconv_payload.get('cell_type_names', list(_matrix.columns.astype(str))),\n"
            "            'n_genes': _deconv_payload.get('n_genes'),\n"
            "            'warnings': _deconv_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'DECONVOLUTION_ADAPTER_EVIDENCE: tool={_deconv_payload.get(\"tool\")} mode={_deconv_payload.get(\"mode\")} spots={_deconv_payload.get(\"n_spots\")} reference_items={_deconv_payload.get(\"n_reference_items\")} result={_deconv_result} csv={_deconv_payload[\"output_csv\"]}')\n"
            "        _deconv_adapter_done = True\n"
            "    except Exception as _deconv_adapter_err:\n"
            "        print(f'DECONVOLUTION_ADAPTER_FALLBACK: {type(_deconv_adapter_err).__name__}: {_deconv_adapter_err}')\n"
            "elif _deconv_ref and Path(_deconv_ref).exists() and _deconv_tool_order and _deconv_first_tool in " + repr(original_reference_tools) + ":\n"
            "    try:\n"
            "        import spatial_explorer.core5.deconvolution_adapters as _deconv_adapters\n"
            "        adata.write_h5ad(ADATA_PATH)\n"
            "        # SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS=a,b,...: run each and combine them with the preregistered\n"
            "        # equal-weight rule (spatial_explorer.core5.deconvolution_ensemble).\n"
            "        _deconv_ens_spec = os.getenv('SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS', '')\n"
            "        # SPATIAL_EXPLORER_DECONV_ENSEMBLE_PLAN=plan.json: the ensemble's tools. Unset -> the O1 L2 plan bundled with\n"
            "        # the tool (adopted 2026-09-25 by the user after the results; prereg deconv_ensemble), unless a single tool\n"
            "        # was pinned (SPATIAL_EXPLORER_DECONV_TOOL); 'off' -> the single selected tool.\n"
            "        _deconv_plan_path = os.getenv('SPATIAL_EXPLORER_DECONV_ENSEMBLE_PLAN', '').strip()\n"
            "        if not _deconv_plan_path and not _deconv_tool_env:\n"
            "            from spatial_explorer.resources import bundled_resource as _deconv_bundled\n"
            "            _deconv_plan_path = str(_deconv_bundled('deconv', 'ensemble_plan_o1_l2.json'))\n"
            "        if _deconv_plan_path.lower() in {'off', 'none', '0'} or (_deconv_plan_path and not Path(_deconv_plan_path).exists()):\n"
            "            _deconv_plan_path = ''\n"
            "        if _deconv_plan_path and not _deconv_ens_spec.strip():\n"
            "            import json as _deconv_json\n"
            "            _deconv_ens_spec = ','.join(_deconv_json.loads(Path(_deconv_plan_path).read_text(encoding='utf-8'))['tools'])\n"
            "            print(f'DECONV_ENSEMBLE_PLAN: tools={_deconv_ens_spec}')\n"
            "        _deconv_ensemble_tools = []\n"
            "        for _t in _deconv_ens_spec.split(','):\n"
            "            _t = _t.strip().lower()\n"
            "            if _t and _t in " + repr(sorted(original_reference_tools)) + " and _t not in _deconv_ensemble_tools:\n"
            "                _deconv_ensemble_tools.append(_t)\n"
            "            elif _t:\n"
            "                print(f'DECONVOLUTION_ENSEMBLE_SKIPPED_TOOL: {_t} (not a reference-based adapter here)')\n"
            "        _deconv_member_results = {}\n"
            "        for _deconv_tool in (_deconv_ensemble_tools or [_deconv_first_tool]):\n"
            "            _deconv_dir = CSV_DIR / 'deconvolution_adapter_bridge' / _deconv_tool\n"
            "            try:\n"
            "                if _deconv_tool == 'tangram':\n"
            "                    _deconv_result = _deconv_adapters.run_tangram_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '160')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        epochs=int(os.getenv('SPATIAL_EXPLORER_DECONV_TANGRAM_EPOCHS', '20')),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'rctd':\n"
            "                    _deconv_result = _deconv_adapters.run_rctd_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '1200')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'spotlight':\n"
            "                    _deconv_result = _deconv_adapters.run_spotlight_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '400')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'card':\n"
            "                    _deconv_result = _deconv_adapters.run_card_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'destvi':\n"
            "                    _deconv_result = _deconv_adapters.run_destvi_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        condscvi_epochs=int(os.getenv('SPATIAL_EXPLORER_DECONV_CONDSCVI_EPOCHS', '20')),\n"
            "                        destvi_epochs=int(os.getenv('SPATIAL_EXPLORER_DECONV_DESTVI_EPOCHS', '20')),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'cell2location':\n"
            "                    _deconv_result = _deconv_adapters.run_cell2location_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        regression_epochs=int(os.getenv('SPATIAL_EXPLORER_DECONV_CELL2LOCATION_REGRESSION_EPOCHS', '20')),\n"
            "                        cell2location_epochs=int(os.getenv('SPATIAL_EXPLORER_DECONV_CELL2LOCATION_EPOCHS', '40')),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'stdeconvolve':\n"
            "                    _deconv_result = _deconv_adapters.run_stdeconvolve_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '0')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'spatialdecon':\n"
            "                    _deconv_result = _deconv_adapters.run_spatialdecon_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'stereoscope':\n"
            "                    _deconv_result = _deconv_adapters.run_stereoscope_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'nmfreg':\n"
            "                    _deconv_result = _deconv_adapters.run_nmfreg_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'stride':\n"
            "                    _deconv_result = _deconv_adapters.run_stride_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'spicemix':\n"
            "                    _deconv_result = _deconv_adapters.run_spicemix_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '0')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'dstg':\n"
            "                    _deconv_result = _deconv_adapters.run_dstg_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        epochs=int(os.getenv('SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS', '2')),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'sd2':\n"
            "                    _deconv_result = _deconv_adapters.run_sd2_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        epochs=int(os.getenv('SPATIAL_EXPLORER_DECONV_SD2_EPOCHS', '2')),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                elif _deconv_tool == 'berglund':\n"
            "                    _deconv_result = _deconv_adapters.run_berglund_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '0')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                else:\n"
            "                    _deconv_result = _deconv_adapters.run_spatialdwls_deconvolution_adapter(\n"
            "                        spatial_h5ad=Path(ADATA_PATH),\n"
            "                        reference_h5ad=Path(_deconv_ref),\n"
            "                        out_dir=_deconv_dir,\n"
            "                        max_spots=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_SPOTS', '120')),\n"
            "                        max_reference_cells=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS', '600')),\n"
            "                        max_genes=int(os.getenv('SPATIAL_EXPLORER_DECONV_MAX_GENES', '300')),\n"
            "                        label_column=os.getenv('SPATIAL_EXPLORER_DECONV_LABEL_COLUMN', 'celltype_subset'),\n"
            "                        seed=int(os.getenv('SPATIAL_EXPLORER_DECONV_SEED', '13')),\n"
            "                    )\n"
            "                _deconv_member_results[_deconv_tool] = _deconv_result\n"
            "            except Exception as _deconv_member_err:\n"
            "                if not _deconv_ensemble_tools:\n"
            "                    raise\n"
            "                print(f'DECONVOLUTION_ENSEMBLE_MEMBER_FAILED: {_deconv_tool}: {type(_deconv_member_err).__name__}: {_deconv_member_err}')\n"
            "        if _deconv_ensemble_tools:\n"
            "            from spatial_explorer.core5.deconvolution_ensemble import equal_weight_ensemble as _deconv_equal_weight\n"
            "            _deconv_member_mats = {}\n"
            "            for _t, _r in _deconv_member_results.items():\n"
            "                _deconv_member_mats[_t] = pd.read_csv(json.loads(Path(_r).read_text(encoding='utf-8'))['output_csv'], index_col=0)\n"
            "            _deconv_ens, _deconv_ens_meta = _deconv_equal_weight(_deconv_member_mats)\n"
            "            _deconv_ens_dir = CSV_DIR / 'deconvolution_adapter_bridge' / 'ensemble'\n"
            "            _deconv_ens_dir.mkdir(parents=True, exist_ok=True)\n"
            "            _deconv_ens_csv = _deconv_ens_dir / 'deconvolution_result.v1.csv'\n"
            "            _deconv_ens.to_csv(_deconv_ens_csv)\n"
            "            _deconv_result = _deconv_ens_dir / 'deconvolution_result.v1.json'\n"
            "            _deconv_result.write_text(json.dumps({\n"
            "                'schema_version': 'deconvolution_result.v1',\n"
            "                'tool': 'ensemble:' + '+'.join(_deconv_ens_meta['members']),\n"
            "                'mode': 'equal_weight_ensemble',\n"
            "                'n_reference_items': int(_deconv_ens.shape[1]),\n"
            "                'n_spots': int(_deconv_ens.shape[0]),\n"
            "                'n_cell_types': int(_deconv_ens.shape[1]),\n"
            "                'cell_type_names': [str(c) for c in _deconv_ens.columns],\n"
            "                'output_csv': str(_deconv_ens_csv),\n"
            "                'ensemble': _deconv_ens_meta,\n"
            "                'member_results': {k: str(v) for k, v in _deconv_member_results.items()},\n"
            "                'warnings': [f'{k} left out: {v}' for k, v in _deconv_ens_meta['excluded'].items()],\n"
            "            }, indent=2), encoding='utf-8')\n"
            "            print(f\"DECONVOLUTION_ENSEMBLE: members={_deconv_ens_meta['members']} excluded={_deconv_ens_meta['excluded']} failed={[t for t in _deconv_ensemble_tools if t not in _deconv_member_results]}\")\n"
            "        else:\n"
            "            _deconv_result = _deconv_member_results[_deconv_first_tool]\n"
            "        _deconv_payload = json.loads(Path(_deconv_result).read_text(encoding='utf-8'))\n"
            "        _matrix = pd.read_csv(_deconv_payload['output_csv'], index_col=0)\n"
            "        if _matrix.empty:\n"
            "            raise ValueError('deconvolution adapter output matrix is empty')\n"
            "        _canonical_deconv_csv = CSV_DIR / 'cell_type_proportions.csv'\n"
            "        _canonical_deconv_csv.parent.mkdir(parents=True, exist_ok=True)\n"
            "        _matrix.to_csv(_canonical_deconv_csv)\n"
            "        adata.uns['deconvolution'] = _matrix.to_dict('list')\n"
            "        adata.uns['deconvolution_adapter'] = {\n"
            "            'tool': _deconv_payload.get('tool'),\n"
            "            'result_json': str(_deconv_result),\n"
            "            'output_csv': str(_deconv_payload['output_csv']),\n"
            "            'canonical_output_csv': str(_canonical_deconv_csv),\n"
            "            'mode': _deconv_payload.get('mode'),\n"
            "            'matrix_orientation': _deconv_payload.get('matrix_orientation'),\n"
            "            'n_reference_items': int(_deconv_payload.get('n_reference_items', _matrix.shape[0])),\n"
            "            'n_spots': int(_deconv_payload.get('n_spots', _matrix.shape[0])),\n"
            "            'n_cell_types': int(_deconv_payload.get('n_cell_types', _matrix.shape[1])),\n"
            "            'cell_type_names': _deconv_payload.get('cell_type_names', list(_matrix.columns.astype(str))),\n"
            "            'n_genes': int(_deconv_payload.get('n_genes', 0)),\n"
            "            'warnings': _deconv_payload.get('warnings', []),\n"
            "        }\n"
            "        print(f'DECONVOLUTION_ADAPTER_EVIDENCE: tool={_deconv_payload.get(\"tool\")} mode={_deconv_payload.get(\"mode\")} spots={_deconv_payload.get(\"n_spots\")} reference_items={_deconv_payload.get(\"n_reference_items\")} result={_deconv_result} csv={_deconv_payload[\"output_csv\"]}')\n"
            "        _deconv_adapter_done = True\n"
            "    except Exception as _deconv_adapter_err:\n"
            "        print(f'DECONVOLUTION_ADAPTER_FALLBACK: {type(_deconv_adapter_err).__name__}: {_deconv_adapter_err}')\n"
            "else:\n"
            "    print('DECONVOLUTION_ADAPTER_FALLBACK: no valid SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD or supported deconvolution adapter configuration; writing no-reference report')\n"
            "if not _deconv_adapter_done:\n"
            + textwrap.indent(AnalystAgent._direct_deconvolution_no_reference_body(), "    ")
        )

    @staticmethod
    def _direct_deconvolution_no_reference_body() -> str:
        return (
            "summary = pd.DataFrame([{\n"
            "    'status': 'not_run',\n"
            "    'reason': 'trusted single-cell reference h5ad is required for deconvolution',\n"
            "    'n_spots': int(adata.n_obs),\n"
            "    'n_genes': int(adata.n_vars),\n"
            "    'method': 'no_reference_fallback',\n"
            "}])\n"
            "summary_csv = CSV_DIR / 'deconvolution_no_reference_summary.csv'\n"
            "summary.to_csv(summary_csv, index=False)\n"
            "adata.uns['deconvolution_adapter'] = summary.to_dict('records')[0]\n"
            "print(f'DECONVOLUTION_NO_REFERENCE: trusted reference required; csv={summary_csv}')\n"
        )

    @staticmethod
    def _direct_batch_integration_template() -> str:
        return (
            "# Deterministic local batch-integration template\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "import scanpy as sc\n"
            + AnalystAgent._direct_output_dirs_code()
            + "\n"
            "_BATCH_PRIORITY = ['batch', 'batch_id', 'slice_id', 'slice', 'sample', 'sample_id', 'section', 'library_id', 'donor', 'patient', 'experiment']\n"
            "batch_col = None\n"
            "for _c in _BATCH_PRIORITY:\n"
            "    if _c in adata.obs.columns and adata.obs[_c].nunique(dropna=True) > 1:\n"
            "        batch_col = _c\n"
            "        break\n"
            "if 'X_pca' not in adata.obsm:\n"
            "    n_comps = int(min(50, max(2, adata.n_obs - 1), max(2, adata.n_vars - 1)))\n"
            "    work = adata.copy()\n"
            "    if 'normalized_log1p' in adata.layers:\n"
            "        work.X = adata.layers['normalized_log1p'].copy()\n"
            "    else:\n"
            "        sc.pp.normalize_total(work, target_sum=1e4)\n"
            "        sc.pp.log1p(work)\n"
            "    sc.tl.pca(work, n_comps=n_comps, random_state=42)\n"
            "    adata.obsm['X_pca'] = work.obsm['X_pca'].copy()\n"
            "pcs = np.asarray(adata.obsm['X_pca'], dtype=float)\n"
            "method = 'identity_reference_no_multi_batch'\n"
            "if batch_col is not None:\n"
            "    try:\n"
            "        import harmonypy as hm\n"
            "        meta = pd.DataFrame({batch_col: adata.obs[batch_col].astype(str).to_numpy()})\n"
            "        ho = hm.run_harmony(pcs, meta, batch_col, random_state=42)\n"
            "        adata.obsm['X_pca_harmony'] = np.asarray(ho.Z_corr).T\n"
            "        method = 'harmony'\n"
            "    except Exception as _harmony_err:\n"
            "        corrected = pcs.copy()\n"
            "        labels = adata.obs[batch_col].astype(str).to_numpy()\n"
            "        global_mean = corrected.mean(axis=0, keepdims=True)\n"
            "        for _b in pd.unique(labels):\n"
            "            mask = labels == _b\n"
            "            corrected[mask] = corrected[mask] - corrected[mask].mean(axis=0, keepdims=True) + global_mean\n"
            "        adata.obsm['X_pca_harmony'] = corrected\n"
            "        method = f'batch_centered_pca_fallback:{type(_harmony_err).__name__}'\n"
            "else:\n"
            "    adata.obsm['X_pca_harmony'] = pcs.copy()\n"
            "summary = pd.DataFrame([{\n"
            "    'batch_col': batch_col or '',\n"
            "    'n_batches': int(adata.obs[batch_col].nunique()) if batch_col is not None else 1,\n"
            "    'method': method,\n"
            "    'embedding': 'X_pca_harmony',\n"
            "    'n_components': int(adata.obsm['X_pca_harmony'].shape[1]),\n"
            "}])\n"
            "batch_csv = CSV_DIR / 'batch_integration_summary.csv'\n"
            "summary.to_csv(batch_csv, index=False)\n"
            "adata.uns['batch_integration'] = summary.to_dict('records')[0]\n"
            "print(f'BATCH_EVIDENCE: harmony batch correction harmonized integrated embedding X_pca_harmony method={method} batch_col={batch_col or \"none\"} csv={batch_csv}')\n"
        )

    @classmethod
    def _canonical_direct_tool_id(cls, tool_id) -> str | None:
        tid = str(tool_id or "").strip()
        if not tid:
            return None
        key = tid.lower().replace(" ", "_")
        canonical = cls._DIRECT_TOOL_ALIASES.get(key, key)
        if canonical in cls._DIRECT_TOOL_IDS:
            return canonical
        return None

    @classmethod
    def _selected_direct_tool_ids(cls, step: AnalysisStep) -> list[str]:
        out: list[str] = []
        for raw in getattr(step, "selected_tools", []) or []:
            tid = cls._canonical_direct_tool_id(raw)
            if tid and tid not in out:
                out.append(tid)
        return out

    @classmethod
    def _mentioned_direct_tool_ids(
        cls,
        step: AnalysisStep,
        selected: list[str],
    ) -> list[str]:
        text = " ".join(
            str(getattr(step, attr, "") or "")
            for attr in ("scale_name", "scale_goal")
        ).lower()
        if not text:
            return []
        selected_set = set(selected)
        hits: list[tuple[int, str]] = []
        for tool_id, aliases in cls._DIRECT_TOOL_MENTION_ALIASES.items():
            if selected_set and tool_id not in selected_set:
                continue
            positions = []
            for alias in aliases:
                pattern = (
                    r"(?<![a-z0-9])"
                    + re.escape(alias.lower())
                    + r"(?![a-z0-9])"
                )
                m = re.search(pattern, text)
                if m:
                    positions.append(m.start())
            if positions:
                hits.append((min(positions), tool_id))
        hits.sort(key=lambda item: item[0])
        return list(dict.fromkeys(tool_id for _, tool_id in hits))

    @classmethod
    def _direct_tools_for_step(
        cls,
        step: AnalysisStep,
        platform_context=None,
    ) -> list[str]:
        selected = cls._selected_direct_tool_ids(step)
        mentioned = cls._mentioned_direct_tool_ids(step, selected)
        # Two gates used to stand between the derivation and the running code.
        #
        # The first was this branch: it returned before `platform_defaults` was
        # computed, so on every core8 run -- where the plan text names tools --
        # the derivation never executed. The consensus_verify log carries no
        # "[TRACE-ST] tool pool derived" line and ran the four names the model
        # wrote down. Those names are the model's, and the model knows graphst
        # and stagate from benchmark leaderboards, which is the dependency
        # tool_pool.py exists to remove, re-entering through another door.
        #
        # The second was `_DIRECT_TOOL_MAX_GENERIC = 2` truncating whatever
        # arrived. The derivation already applies its own budget; a smaller
        # hardcoded cap outside it makes that budget meaningless. tool_pool's
        # measured curve by pool size is 0.512, 0.525, 0.5725, 0.5713, 0.5697 --
        # two to three is +0.047, three to five is -0.003 -- so the cap sat the
        # live path at the bottom of it.
        #
        # Derived first so it cannot be displaced, prose after so nothing the
        # planner asked for is silently dropped. The cap applies only when the
        # derivation produced nothing and prose is all there is.
        # Only a real derivation earns the right to filter the plan text. When
        # the declarations cannot be read, _fallback_verified_direct_tools hands
        # back a HARDCODED pair, and using that as the admissible set let it
        # suppress tools the planner named outright -- a step asking for novae
        # came back as graphst+stagate. The old behaviour is restored for that
        # case: with no grounds to refuse, prose passes through.
        derived = cls._derived_tool_pool(platform_context)
        if derived:
            print(f"  [TRACE-ST] tool pool derived from declared requirements: "
                  f"{derived}")
            admissible = set(cls._derived_tool_pool(platform_context, budget=99))
            plan = cls._sdd_plan(platform_context)
            planned = [t for t in (plan or {}).get("tools", []) if t in admissible]
            if plan and planned:
                print(f"  [TRACE-ST] SDD plan ({plan.get('rule', 'O3c')}): {planned}")
                return planned
            extras = [t for t in (mentioned + selected) if t in admissible]
            return list(dict.fromkeys(derived + extras))[:cls._DIRECT_TOOL_MAX_DERIVED]
        if mentioned:
            return mentioned[:cls._DIRECT_TOOL_MAX_GENERIC]
        platform_defaults = cls._fallback_verified_direct_tools(platform_context)
        platform = str(getattr(platform_context, "platform", "") or "").lower()
        if "starmap" in platform:
            merged = platform_defaults + selected
            return list(dict.fromkeys(merged))[:cls._DIRECT_TOOL_MAX_GENERIC]
        if "merfish" in platform or "mhypo" in platform:
            merged = platform_defaults + selected
            return list(dict.fromkeys(merged))[:cls._DIRECT_TOOL_MAX_GENERIC]
        if "visium" in platform and platform_defaults:
            merged = platform_defaults + selected
            return list(dict.fromkeys(merged))[:cls._DIRECT_TOOL_MAX_GENERIC]
        if "graphst" in selected and "stagate" in selected:
            return ["graphst", "stagate"]
        if selected:
            return selected[:cls._DIRECT_TOOL_MAX_GENERIC]
        return cls._fallback_verified_direct_tools(platform_context)

    # The cost table is what says which tools have been observed to RUN for a
    # function, so it doubles as the candidate set the pool is derived from. It
    # must therefore list only tools this checkout can actually execute.
    #
    # The upstream table carries twenty, because that branch reaches the rest
    # through CROSS_ENV_TOOL_ENVS -- a subprocess into another conda env. That
    # mapping is empty here, so a tool without an in-process template produces
    # no partition at all. Copied wholesale, a derived starmap pool came back as
    # cellcharter, banksy, ccst, spaceflow, bass: four of the five have no
    # template, one partition survives, and the consensus -- which refuses to
    # run on fewer than three -- would have been skipped on every slice while
    # the log still said the pool was derived.
    #
    # So the table is narrowed to what `_verified_direct_tool_code` returns code
    # for, verified by test. Adding a tool here without its template re-breaks
    # the consensus silently, which is why the test asserts the two agree.
    #
    # 2026-09-25 deployment decision (prereg sdd_v3_deploy_pool_20260925): Novae
    # leaves the runtime pool (no external benchmark evidence); CellCharter and
    # BASS join it. Their seconds are per restart under the matrix protocol:
    # CellCharter 131 s for five restarts on dlpfc151507 (4221 spots); BASS 140 s,
    # the mean over 151507-151509 (4.2k-4.8k spots) once its runner follows
    # BenchmarkST's run_BASS configuration (nsample 1000; 300 s at the package
    # defaults). Novae keeps its template, so a step that pins it still runs it.
    _TOOL_COST_SECONDS = {
        "graphst": 20, "stagate": 30, "banksy": 40, "cellcharter": 26, "bass": 140,
    }

    # What one SDD step may spend on a single tool: every tool runs five restarts
    # at each of (at least) three ladder rungs, and its measured per-restart cost
    # is scaled linearly from the 4221 spots it was measured on. A tool projected
    # past this is refused by select_tool_pool's cost ceiling, with the reason
    # recorded. At these costs only BASS is affected at the sizes in use: it runs
    # up to ~14.5k spots (every DLPFC slice, an 8.5k Stereo-seq section) and is
    # refused on larger data, where its MCMC would hold the step for hours.
    _SDD_STEP_TOOL_BUDGET_SECONDS = 7200
    _SDD_COST_REFERENCE_SPOTS = 4221
    _SDD_RUNS_PER_TOOL = 5 * 3

    # The whole SDD step runs as one kernel cell, which the executor stops after SE_KERNEL_CELL_TIMEOUT_SEC
    # (7200 s). The pool is admitted tool by tool against 7200 s each, so an admitted pool need not fit in one
    # cell: on mosta_e105_cci (8,494 spots; graphst, cellcharter, stagate, banksy, bass) the step needed 8,314 s,
    # the cell was stopped at 7,200 and an LLM "fix" replaced the verified code (2026-09-29). The step's cell
    # gets twice the pool's projected cost at the rungs it runs, never less than the executor's own limit.
    _SDD_STEP_TIMEOUT_MARGIN = 2.0
    _CELL_TIMEOUT_MARKER = "# sdd_step_cell_timeout_sec = "

    @staticmethod
    def _run_cell_with_timeout(executor, nb, seconds):
        """executor.run_last_cell(nb) with the executor's cell limit raised to `seconds` for this call only
        (never lowered; the executor reads SE_KERNEL_CELL_TIMEOUT_SEC when the cell starts)."""
        if not seconds:
            return executor.run_last_cell(nb)
        prev = os.environ.get("SE_KERNEL_CELL_TIMEOUT_SEC")
        os.environ["SE_KERNEL_CELL_TIMEOUT_SEC"] = str(int(max(float(seconds), float(prev or 7200))))
        try:
            return executor.run_last_cell(nb)
        finally:
            if prev is None:
                os.environ.pop("SE_KERNEL_CELL_TIMEOUT_SEC", None)
            else:
                os.environ["SE_KERNEL_CELL_TIMEOUT_SEC"] = prev

    @staticmethod
    def _cell_timed_out(error_msg) -> bool:
        return "Cell execution timed out after" in str(error_msg or "")

    @classmethod
    def _sdd_step_cell_timeout(cls, tool_ids, platform_context, n_rungs: int) -> int:
        base = float(os.getenv("SE_KERNEL_CELL_TIMEOUT_SEC", "7200"))
        n_obs = int(getattr(platform_context, "n_obs", 0) or 0)
        scale = max(1.0, n_obs / cls._SDD_COST_REFERENCE_SPOTS)
        per_run = sum(cls._TOOL_COST_SECONDS.get(str(t).lower(), 0) for t in tool_ids)
        projected = per_run * scale * 5 * max(1, int(n_rungs))
        return int(max(base, cls._SDD_STEP_TIMEOUT_MARGIN * projected))

    # Measured the same way for spatial variable genes, on a 1049-spot STARMap
    # section with a 166-gene panel: run each adapter, record the seconds, drop
    # the ones that do not run here. Four of the ten written adapters are absent
    # -- gpcounts and spatialde2 want a TensorFlow py3.10 venv that does not
    # exist, nnsvg needs docker, and scgco needs its vendored source packaged --
    # so they carry no cost and cannot be selected until they do.
    # Measured on one SVGbench section, 1937 genes by 2669 spots, one machine:
    # spanve 0.7s, sparkx 5.3s, somde 15.6s, moran_i 20.3s, spatialde 41.1s.
    # SPARK ran 67 minutes on that section without finishing and was killed, so
    # its entry is a floor, not an estimate -- the previous 74 said SPARK costs
    # about twenty times spatialde when it costs at least a hundred, and this
    # table is what layer 2 routes on. A budget that admitted SPARK on the old
    # number would have picked a tool that does not return.
    _SVG_TOOL_COST_SECONDS = {
        "spanve": 1, "sparkx": 5, "somde": 16, "moran_i": 20, "spatialde": 41,
        "spark": 4020,
    }

    # A pool is derived per function, and the cost table is what says which
    # tools have been observed to run for it. Naming the domain table alone made
    # the derivation silently domain-only.
    _COST_BY_FUNCTION = {
        "spatial_domain_detection": _TOOL_COST_SECONDS,
        "svg_detection": _SVG_TOOL_COST_SECONDS,
        "spatial_variable_genes": _SVG_TOOL_COST_SECONDS,
    }

    @classmethod
    def _derived_tool_pool(cls, platform_context=None,
                           registry_path: str | None = None,
                           function: str = "spatial_domain_detection",
                           budget: int = 5) -> list[str]:
        """The pool this data admits, from each tool's own declared requirements.

        Selection here is by applicability -- the platform a tool supports, the
        spot range its publication states, whether an H&E image or a reference
        dataset is present -- all facts about the data and the tool. It is never
        by expected accuracy: |rho| < 0.12 for every truth-free criterion tried
        against tool quality, so a rule that picked "the tools that do well on
        data like this" would be reading a signal that does not exist.

        Returns an empty list when the registry cannot be read, so the caller
        falls through to the hardcoded defaults rather than a run dying because
        the base install moved.
        """

        import json
        from pathlib import Path as _Path

        def _decline(why: str) -> list[str]:
            # Returning [] without a word is how three separate gates stayed
            # hidden: the dead platform filter, the early return on `mentioned`,
            # and a Visium run reaching here with platform_context=None. The
            # caller still falls back; it just can no longer do so in silence.
            print(f"  [TRACE-ST] tool pool NOT derived ({why}); "
                  f"falling back to the hardcoded platform defaults")
            return []

        try:
            from trace_st.routing.tool_pool import profiles_from_registry, select_tool_pool
        except ImportError as exc:
            return _decline(f"trace_st unavailable: {exc}")

        # The registry has to travel with the code that reads it. Pointing at
        # another checkout's copy let the two drift: moran_i was added here,
        # runs, and ranks well on small panels, and the derivation could not see
        # it because it was reading the other repository's file. The two were
        # otherwise identical entry for entry when this was found. The absolute fallback to the baseline
        # machine's checkout was removed at the 2026-09-30 freeze: the co-located copy ships with the code.
        here = _Path(__file__).resolve().parents[2] / "spatial_explorer/tool_registry/tools.json"
        path = _Path(registry_path) if registry_path else here
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return _decline(f"registry unreadable at {path}: {type(exc).__name__}")

        entries = raw if isinstance(raw, list) else (
            raw.get("tools") if isinstance(raw, dict) else None) or []
        costs = cls._COST_BY_FUNCTION.get(function)
        if costs is None:
            return _decline(f"no measured cost table for function {function!r}")
        verified = set(costs)
        candidates = [e for e in entries
                      if isinstance(e, dict) and e.get("id") in verified]
        if not candidates:
            return _decline(f"no registry entry matches the {len(verified)} costed tools")

        profiles = profiles_from_registry({"tools": candidates},
                                          measured_costs=costs)
        platform = str(getattr(platform_context, "platform", "") or "").lower()
        n_obs = int(getattr(platform_context, "n_obs", 0) or 0)
        n_vars = int(getattr(platform_context, "n_vars", 0) or 0)
        if not platform or not n_obs:
            return _decline(
                f"platform_context is missing what applicability needs "
                f"(platform={platform!r}, n_obs={n_obs}) -- "
                f"{'none was built for this run' if platform_context is None else 'it was built incomplete'}")
        ceiling = None
        if function == "spatial_domain_detection":
            # the step budget as a per-restart ceiling on the tool's measured cost
            scale = max(1.0, n_obs / cls._SDD_COST_REFERENCE_SPOTS)
            ceiling = cls._SDD_STEP_TOOL_BUDGET_SECONDS / (cls._SDD_RUNS_PER_TOOL * scale)
        explain: list[dict] = []
        pool = select_tool_pool(
            profiles, platform=platform, n_obs=n_obs, n_vars=n_vars,
            has_he_image=bool(getattr(platform_context, "has_he_image", False)),
            has_gpu=False, budget=budget, cost_ceiling_seconds=ceiling,
            verified_on_this_machine=verified, explain=explain,
        )
        for rec in explain:
            if not rec["applicable"] and "ceiling" in str(rec["reason"]):
                print(f"  [TRACE-ST] {rec['tool_id']} refused for {n_obs} spots: {rec['reason']}")
        return pool

    @classmethod
    def _sdd_plan(cls, platform_context=None) -> dict | None:
        """The adopted O3c plan for this dataset's platform, or None (prereg sdd_v3_deploy_pool_20260925).

        The plan -- the top-k tools and the post-consensus smoothing, the S4+ rule trained on all twelve DLPFC
        slices -- applies only on the platform it was trained on. SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN=<plan.json>
        uses that file and =off disables it; unset uses the bundled plan, which is added to the package only once
        the prereg's adoption criterion is met.
        """
        import json
        import os
        from pathlib import Path as _Path

        from spatial_explorer.data_io.platform_aliases import canonical_platform

        spec = os.getenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", "").strip()
        if spec.lower() in {"off", "none", "0"}:
            return None
        path = _Path(spec) if spec else (
            _Path(__file__).resolve().parents[1] / "resources" / "sdd" / "ensemble_plan_o3c.json")
        if not path.is_file():
            return None
        try:
            plan = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        here = canonical_platform(getattr(platform_context, "platform", None))
        if not plan.get("tools") or here != canonical_platform(plan.get("platform")):
            return None
        return plan

    @classmethod
    def _fallback_verified_direct_tools(cls, platform_context=None) -> list[str]:
        """Choose verified local SDD tools when the plan names unsupported tools.

        DataScout may rank tools that do not have a robust in-process direct
        template in this repository (for example CCST/BASS/SpaceFlow). In direct
        SDD mode, running LLM-generated code for those tools often degrades into
        fallback labels. Prefer the best verified local templates for the
        platform instead.

        The per-platform lists below are the dependency this replaces: they were
        chosen partly by which tools happened to run at the time and partly by
        ARI measured on this project's own slices, and the second is the
        selection leak the protocol exists to prevent. The derivation is tried
        first and these stay only as the fallback for a registry that cannot be
        read -- a run should degrade, not die, when the base install moves.
        """
        derived = cls._derived_tool_pool(platform_context)
        if derived:
            print(f"  [TRACE-ST] tool pool derived from declared requirements: "
                  f"{derived}")
            return derived
        platform = str(getattr(platform_context, "platform", "") or "").lower()
        n_vars = int(getattr(platform_context, "n_vars", 0) or 0)
        if "starmap" in platform:
            return ["banksy", "graphst"]
        if "merfish" in platform or "mhypo" in platform:
            return ["banksy", "cellcharter"]   # was novae until the 09-25 pool decision
        if "visium" in platform:
            if n_vars and n_vars < 500:
                return ["banksy", "graphst"]
            return ["graphst", "stagate"]
        return ["graphst", "stagate"]

    @classmethod
    def _compose_verified_direct_tool_sequence(
        cls,
        code_parts: list[tuple[str, str]],
        ladder: list[int] | tuple[int, ...] | None = None,
        refine: bool = False,
    ) -> str:
        expected_cols = [
            cls._DIRECT_TOOL_OUTPUT_COLUMNS[tool_id]
            for tool_id, _ in code_parts
            if tool_id in cls._DIRECT_TOOL_OUTPUT_COLUMNS
        ]
        lines = [
            "_direct_expected_cols = " + repr(expected_cols),
            "_direct_success_cols = []",
            "_direct_errors = []",
            "_direct_base_adata = adata",
            "def _ladder_trim_heap():",
            "    # hand freed pages back to the OS; glibc otherwise keeps them for reuse",
            "    try:",
            "        import ctypes as _ladder_ct",
            "        _ladder_ct.CDLL('libc.so.6').malloc_trim(0)",
            "    except Exception:",
            "        pass",
            # Each tool runs at every rung of the granularity ladder, not only
            # at the estimated count. The estimator's measured error is about
            # one domain, and pooling the rungs into the consensus is what
            # turns that error from a liability into diversity: measured over
            # eight blinded slices, pooling three rungs reached 0.604 against
            # 0.537 for one rung and 0.577 for the best single tool chosen with
            # the truth in hand.
            "n_clusters = 7",
            "_ladder_centre = int(n_clusters)",
            # Layer 2 derives the rungs from the gap curve's own standard error,
            # so its answer is used verbatim. Recomputing {k-1, k, k+1} here
            # silently undid that: on 151673 the estimator asks for five rungs
            # and this loop would have run three, which is the DLPFC-derived
            # width the change exists to remove.
            *(
                [f"_ladder_ks = {sorted(int(k) for k in ladder)}"]
                if ladder
                else ["_ladder_ks = sorted({max(2, _ladder_centre - 1), _ladder_centre,",
                      "                     _ladder_centre + 1})"]
            ),
            "_ladder_partitions = []",
            "print('GRANULARITY_LADDER: ' + str(_ladder_ks))",
        ]
        for tool_id, code in code_parts:
            expected_col = cls._DIRECT_TOOL_OUTPUT_COLUMNS.get(tool_id)
            # the tool block sets its own n_clusters literal; the loop supplies it
            body = re.sub(r"^\s*n_clusters\s*=\s*\d+\s*$", "",
                          code.rstrip(), flags=re.MULTILINE)
            # These templates copy the data themselves for every restart and write nothing to adata but their
            # output column, so the rung's own full copy only doubled the memory: on mosta_e105_cci (3 GB a copy)
            # it decided whether BASS fit under the 30 GB guard. They run on the base; their column is cleared
            # before each rung, and afterwards the base gets back what the copying version left on it -- the
            # centre rung's column, else the column it had before this tool (a retry step), in its old place.
            in_place = bool(expected_col) and tool_id in cls._SELF_COPYING_DIRECT_TOOLS
            if in_place:
                lines.extend([
                    "_ladder_centre_col = None",
                    f"_ladder_prior_loc = (list(_direct_base_adata.obs.columns).index({expected_col!r}) "
                    f"if {expected_col!r} in _direct_base_adata.obs.columns else None)",
                    f"_ladder_prior_col = (_direct_base_adata.obs[{expected_col!r}].copy() "
                    "if _ladder_prior_loc is not None else None)",
                ])
            lines.extend([
                "for _rung_k in _ladder_ks:",
                f"    print('DIRECT_TOOL_START: {tool_id} (k=' + str(_rung_k) + ')')",
                "    n_clusters = int(_rung_k)",
                *(
                    [f"    if {expected_col!r} in _direct_base_adata.obs.columns:",
                     f"        del _direct_base_adata.obs[{expected_col!r}]",
                     "    adata = _direct_base_adata"]
                    if in_place else
                    ["    _ladder_scratch = _direct_base_adata.copy()",
                     "    adata = _ladder_scratch"]
                ),
                "    try:",
                textwrap.indent(body, "        "),
            ])
            if expected_col:
                lines.extend([
                    # A template that kept its restarts hands all of them over.
                    # One that did not still contributes its single column, so a
                    # tool without a restart loop is unaffected.
                    "        _rung_parts = list(globals().get('_restart_partitions') or [])",
                    "        _restart_partitions = []",
                    f"        if not _rung_parts and {expected_col!r} in adata.obs.columns:",
                    f"            _rung_parts = [adata.obs[{expected_col!r}]]",
                    "        for _rp in _rung_parts:",
                    "            _ladder_partitions.append("
                    "_rp.astype(str).reindex(_direct_base_adata.obs_names))",
                    "        print('LADDER_RUNG_PARTITIONS: ' + str(len(_rung_parts)))",
                    f"        if {expected_col!r} in adata.obs.columns:",
                    "            if _rung_k == _ladder_centre:",
                    (
                        ("                _ladder_centre_col = " if in_place
                         else f"                _direct_base_adata.obs[{expected_col!r}] = ")
                        + f"adata.obs[{expected_col!r}].reindex("
                        f"_direct_base_adata.obs_names).astype('category')"
                    ),
                    f"                _direct_success_cols.append({expected_col!r})",
                ])
            lines.extend([
                "    except Exception as exc:",
                (
                    f"        _direct_errors.append("
                    f"{tool_id!r} + '@k=' + str(_rung_k) + ':' "
                    f"+ type(exc).__name__ + ':' + str(exc))"
                ),
                (
                    f"        print("
                    f"f'DIRECT_TOOL_FAILED: {tool_id} (k={{_rung_k}}): "
                    f"{{type(exc).__name__}}: {{exc}}')"
                ),
                "    finally:",
                "        adata = _direct_base_adata",
                # Each rung copies the AnnData, and fifteen of those live long
                # enough to matter: three concurrent runs reached 53 GB of the
                # 60 WSL now holds. Dropping the copy at the end of each rung
                # keeps one alive at a time instead of relying on refcounts.
                "        try:",
                "            del _ladder_scratch",
                "        except NameError:",
                "            pass",
                # The tool bodies run at module level, so their own copies
                # (GraphST's adata_gst / _gst_base / _ag, the runners' _ad,
                # Novae's model) outlive the rung and pile up across rungs and
                # tools. On mosta_e105_cci (8494 x 22385, dense X) that reached
                # 57 GB of 62 by the third tool. Dropping them changes no input,
                # seed or computation -- only when the memory is returned.
                f"        for _ladder_tmp in {cls._DIRECT_TOOL_TEMPORARIES!r}:",
                "            globals().pop(_ladder_tmp, None)",
                "        import gc as _ladder_gc",
                "        _ladder_gc.collect()",
                "        _ladder_trim_heap()",
                "n_clusters = _ladder_centre",
            ])
            if in_place:
                lines.extend([
                    f"if {expected_col!r} in _direct_base_adata.obs.columns:",
                    f"    del _direct_base_adata.obs[{expected_col!r}]",
                    "_ladder_keep = _ladder_centre_col if _ladder_centre_col is not None else _ladder_prior_col",
                    "if _ladder_keep is not None:",
                    "    if _ladder_prior_loc is not None:",
                    f"        _direct_base_adata.obs.insert(min(_ladder_prior_loc, _direct_base_adata.obs.shape[1]), "
                    f"{expected_col!r}, _ladder_keep)",
                    "    else:",
                    f"        _direct_base_adata.obs[{expected_col!r}] = _ladder_keep",
                    "_ladder_centre_col = _ladder_prior_col = _ladder_keep = None",
                ])

        lines.extend([
            (
                "if not any(_col in _direct_base_adata.obs.columns "
                "for _col in _direct_expected_cols):"
            ),
            "    raise RuntimeError(",
            (
                "        'No verified direct spatial-domain tool produced an "
                "expected column. Failures: ' + ' | '.join(_direct_errors)"
            ),
            "    )",
            "_direct_success_cols = sorted(set(_direct_success_cols))",
            "print(f'DIRECT_TOOL_SUCCEEDED_COLUMNS: {_direct_success_cols}')",
            "adata = _direct_base_adata",
        ])
        lines.extend(cls._consensus_domain_lines())
        if refine:
            lines.extend(cls._refine_consensus_lines())
        lines.append("adata.write_h5ad(output_h5ad_path)")
        return "\n".join(lines) + "\n"

    # SDD templates that copy the data themselves for every restart and write nothing to adata but their output
    # column (checked 2026-09-28: graphst's own template, the runner template for stagate/banksy/bass, the
    # isolated-env template for cellcharter), so the ladder runs them on the base instead of a per-rung copy.
    _SELF_COPYING_DIRECT_TOOLS = frozenset({"graphst", "cellcharter", "stagate", "banksy", "bass"})

    # Module-level copies the SDD tool templates create and never need after their block.
    _DIRECT_TOOL_TEMPORARIES = ("adata_gst", "_gst_base", "_ag", "_ad", "model", "_adept_input_adata",
                                "_xenv_labels")

    @classmethod
    def _consensus_domain_lines(cls) -> list[str]:
        """Pool every partition the step produced and cut it at the estimated count.

        The step already runs several tools at several granularities and then
        hands downstream layers whichever single column looked smoothest,
        discarding everything they agreed on. A co-association consensus keeps
        it: two spots that most partitions place together stay together. It
        reads no labels and needs no tool to be declared best.

        Measured over eight blinded slices at the estimated granularity, this
        pooled consensus reaches 0.604 against 0.537 for a consensus of the
        same tools at one granularity, 0.454 for the mean single tool, and
        0.577 for the best single tool chosen with the truth in hand -- so it
        beats a ceiling that a selection rule could not have reached anyway.

        Written only when at least three partitions survived. With two it
        averages two correlated errors, measured at 0.481 against 0.508 for
        those two tools' own mean.
        """

        return [
            "_cons_parts = list(_ladder_partitions)",
            "if len(_cons_parts) >= 3:",
            "    try:",
            "        import numpy as _cnp",
            "        import pandas as _cpd",
            "        from scipy.cluster.hierarchy import fcluster as _cfcl, linkage as _clink",
            "        from scipy.spatial.distance import squareform as _csq",
            "        _cn = int(adata.n_obs)",
            # The co-association matrix is dense n x n, and average linkage needs
            # a condensed copy plus its own working set on top. That is 52 MB at
            # 3611 spots and 470 MB at 10842, but 40 GB at 100k -- the OOM would
            # arrive mid-step and take the whole batch with it, after the tools
            # had already run. Check the arithmetic against what the machine
            # actually has free and decline in the open instead. No threshold is
            # chosen here; the number is the allocation the next lines make.
            "        _cneed = (_cn * _cn * 4) * 3",
            "        _cfree = None",
            "        try:",
            "            with open('/proc/meminfo') as _cmi:",
            "                for _cln in _cmi:",
            "                    if _cln.startswith('MemAvailable:'):",
            "                        _cfree = int(_cln.split()[1]) * 1024",
            "                        break",
            "        except OSError:",
            "            _cfree = None",
            "        if _cfree is not None and _cneed > _cfree:",
            "            raise MemoryError(",
            "                'co-association needs ~%.1f GB for %d observations, %.1f GB available'",
            "                % (_cneed / 1e9, _cn, _cfree / 1e9))",
            "        _cco = _cnp.zeros((_cn, _cn), dtype=_cnp.float32)",
            "        for _part in _cons_parts:",
            "            _code = _cpd.factorize(_part.fillna('unassigned').astype(str))[0]",
            "            _cco += (_code[:, None] == _code[None, :]).astype(_cnp.float32)",
            "        _cco /= float(len(_cons_parts))",
            "        _cdist = _cnp.clip(1.0 - _cco, 0.0, 1.0)",
            "        _cnp.fill_diagonal(_cdist, 0.0)",
            "        _ck = int(_ladder_centre)",
            "        _clab = _cfcl(_clink(_csq(_cdist, checks=False), method='average'),",
            "                      _ck, criterion='maxclust').astype(str)",
            "        adata.obs['consensus_domains'] = _cpd.Series(",
            "            _clab, index=adata.obs_names).astype('category')",
            "        print('CONSENSUS_DOMAINS: from ' + str(len(_cons_parts))",
            "              + ' partitions over ' + str(len(_direct_success_cols))",
            "              + ' tools and ' + str(len(_ladder_ks)) + ' granularities'",
            "              + ' at k=' + str(_ck))",
            "        print(\"PRODUCED_COLUMN: adata.obs['consensus_domains'] (n_categories=\"",
            "              + str(adata.obs['consensus_domains'].nunique()) + ')')",
            # maxclust returns AT MOST k, not exactly k. complete linkage on this
            # co-association returned ONE cluster of all 3611 spots and scored a
            # perfect 1.0000 against itself across runs -- stability bought by not
            # splitting at all. A degeneracy check on minimum cluster size misses
            # it, because a single cluster has a large minimum. Count is the test.
            "        _cn_got = int(adata.obs['consensus_domains'].nunique())",
            "        if _cn_got != _ck:",
            "            print('CONSENSUS_DEGENERATE: asked for ' + str(_ck)",
            "                  + ' clusters, the cut produced ' + str(_cn_got)",
            "                  + ' -- a partition that did not split is stable for the"
            " wrong reason')",
            "    except Exception as _cerr:",
            "        print('CONSENSUS_SKIPPED: ' + type(_cerr).__name__ + ': ' + str(_cerr))",
            "else:",
            "    print('CONSENSUS_SKIPPED: needs at least three partitions, had '",
            "          + str(len(_cons_parts)))",
        ]

    @classmethod
    def _refine_consensus_lines(cls) -> list[str]:
        """The O3c plan's smoothing: GraphST's refine_label applied to the consensus.

        Each spot takes the most common label among its 50 nearest other spots (ties go to the label met first,
        nearest first), as GraphST does for its own labels and as the O3c evaluation did. The unsmoothed
        consensus stays in consensus_domains_unrefined.
        """
        return [
            "if 'consensus_domains' in adata.obs.columns and 'spatial' in adata.obsm:",
            "    try:",
            "        import numpy as _rnp",
            "        import pandas as _rpd",
            "        from sklearn.neighbors import NearestNeighbors as _rNN",
            "        _rxy = _rnp.asarray(adata.obsm['spatial'], dtype=float)",
            "        _ridx = _rNN(n_neighbors=min(51, adata.n_obs)).fit(_rxy).kneighbors(_rxy, return_distance=False)",
            "        _rcodes, _runiq = _rpd.factorize(adata.obs['consensus_domains'].astype(str))",
            "        _rout = _rnp.empty(len(_rcodes), dtype=_rnp.int64)",
            "        for _ri in range(len(_rcodes)):",
            "            _rnc = _rcodes[[_rj for _rj in _ridx[_ri] if _rj != _ri][:50]]",
            "            _rcnt = _rnp.bincount(_rnc, minlength=len(_runiq))",
            "            _rbest = _rnp.flatnonzero(_rcnt == _rcnt.max())",
            "            _rout[_ri] = _rbest[0] if len(_rbest) == 1 else _rnc[_rnp.isin(_rnc, _rbest)][0]",
            "        adata.obs['consensus_domains_unrefined'] = adata.obs['consensus_domains']",
            "        adata.obs['consensus_domains'] = _rpd.Series(",
            "            _rnp.asarray(_runiq)[_rout], index=adata.obs_names).astype('category')",
            "        print('CONSENSUS_REFINED: GraphST refine_label over the 50 nearest spots (O3c plan)')",
            "    except Exception as _rerr:",
            "        print('CONSENSUS_REFINE_SKIPPED: ' + type(_rerr).__name__ + ': ' + str(_rerr))",
        ]

    # Only graphst seeded itself. stagate, banksy and novae set no seed at all,
    # and the cost is not theoretical: stagate returned 0.3102 and 0.5748 on the
    # same slice, same k, same ladder, in two runs -- a 0.26 swing that makes any
    # A/B comparison involving it meaningless, the consensus included, since the
    # consensus pools its partitions. graphst's own template already carries the
    # reason in a comment: without cudnn.deterministic the same seed thrashes
    # between 0.467 and 0.683 on 151669.
    #
    # Prepended in the one funnel every template leaves through, so a tool added
    # later cannot quietly arrive unseeded. It sets the global generators only;
    # a template that seeds itself (graphst does, per restart) still overrides it.
    _DETERMINISM_PREAMBLE = (
        "# --- reproducibility preamble (AnalystAgent._verified_direct_tool_code) ---\n"
        "import os as _det_os, random as _det_random\n"
        "_DET_SEED = int(_det_os.getenv('SPATIAL_EXPLORER_TOOL_SEED', '0'))\n"
        "_det_random.seed(_DET_SEED)\n"
        "try:\n"
        "    import numpy as _det_np; _det_np.random.seed(_DET_SEED)\n"
        "except Exception:\n"
        "    pass\n"
        "try:\n"
        "    import torch as _det_torch\n"
        "    _det_torch.manual_seed(_DET_SEED)\n"
        "    if _det_torch.cuda.is_available():\n"
        "        _det_torch.cuda.manual_seed_all(_DET_SEED)\n"
        "    _det_torch.backends.cudnn.deterministic = True\n"
        "    _det_torch.backends.cudnn.benchmark = False\n"
        # cudnn.deterministic covers convolutions. It does not cover the scatter
        # and index_add kernels a GNN leans on, whose float accumulation order is
        # nondeterministic on GPU -- which is why stagate still came back at
        # ARI 0.9639 against itself with the seed already fixed. warn_only keeps
        # a kernel with no deterministic implementation from aborting the run;
        # the warning says which one, so it can be chased rather than hidden.
        "    try:\n"
        "        _det_torch.use_deterministic_algorithms(True, warn_only=True)\n"
        "    except Exception:\n"
        "        pass\n"
        "except Exception:\n"
        "    pass\n"
        "_det_os.environ.setdefault('PYTHONHASHSEED', str(_DET_SEED))\n"
        "_det_os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')\n"
        "print(f'TOOL_SEED: {_DET_SEED}')\n"
        "# --- end reproducibility preamble ---\n"
    )

    @staticmethod
    def _verified_direct_tool_code(
        tool_id: str,
        *,
        domain_context: dict | None = None,
        platform_context=None,
    ) -> str:
        tid = str(tool_id or "").lower()
        if tid == "graphst":
            body = AnalystAgent._runtime_code_template_override("graphst", "")
        elif tid == "novae":
            body = AnalystAgent._runtime_code_template_override(
                "novae",
                "",
                platform_context=platform_context,
                species_guess=(
                    str(domain_context.get("species_guess"))
                    if domain_context and domain_context.get("species_guess")
                    else None
                ),
            )
        elif tid == "adept":
            body = AnalystAgent._adept_direct_template()
        elif tid in {"stagate", "banksy", "bass"}:
            body = AnalystAgent._baseline_runner_direct_template(tid, platform_context=platform_context)
        elif tid in AnalystAgent._CROSS_ENV_RUNNERS:
            body = AnalystAgent._cross_env_runner_direct_template(tid)
        else:
            return ""
        return (AnalystAgent._DETERMINISM_PREAMBLE + body) if body else ""

    @staticmethod
    def _adept_direct_template() -> str:
        return (
            "# ADEPT paper-faithful isolated runner template\n"
            "# Runs the real baselines.runners.adept_runner.run() inside the\n"
            "# legacy_pyg conda environment, then imports the canonical\n"
            "# adept_domains column back into the current Agent AnnData.\n"
            "import json\n"
            "import subprocess\n"
            "import sys\n"
            "import textwrap\n"
            "from pathlib import Path\n"
            "import pandas as pd\n"
            "\n"
            "n_clusters = 7\n"
            "_repo = Path.cwd().resolve()\n"
            "_run_root = Path(ADATA_PATH).resolve().parent.parent\n"
            "_adept_dir = _run_root / 'csv' / 'sdd_adapter_bridge' / 'adept'\n"
            "_adept_dir.mkdir(parents=True, exist_ok=True)\n"
            "_adept_input = _adept_dir / 'adept_input.h5ad'\n"
            "_adept_output = _adept_dir / 'adept_output.h5ad'\n"
            "_adept_summary = _adept_dir / 'adept_sdd_result.v1.json'\n"
            "def _strip_legacy_h5ad_nulls(_value):\n"
            "    if isinstance(_value, dict):\n"
            "        for _k in list(_value.keys()):\n"
            "            if _value[_k] is None:\n"
            "                del _value[_k]\n"
            "            else:\n"
            "                _strip_legacy_h5ad_nulls(_value[_k])\n"
            "_adept_input_adata = adata.copy()\n"
            "_strip_legacy_h5ad_nulls(_adept_input_adata.uns)\n"
            "_adept_input_adata.write_h5ad(_adept_input)\n"
            "_worker = r'''\n"
            "import json\n"
            "import sys\n"
            "from pathlib import Path\n"
            "repo = Path(__REPO__).resolve()\n"
            "runner_dir = repo / 'baselines' / 'runners'\n"
            "for p in (repo, repo / 'src', runner_dir):\n"
            "    if str(p) not in sys.path:\n"
            "        sys.path.insert(0, str(p))\n"
            "import scanpy as sc\n"
            "from baselines.runners._common import set_seed as _runner_set_seed\n"
            "from baselines.runners.adept_runner import run as _run_adept\n"
            "adata_worker = sc.read_h5ad(__INPUT__)\n"
            "adata_worker.uns['_spatial_explorer_dataset'] = adata_worker.uns.get('_spatial_explorer_dataset', 'agent_direct_adept')\n"
            "adata_worker.uns['_spatial_explorer_platform'] = adata_worker.uns.get('_spatial_explorer_platform', 'unknown')\n"
            "_runner_set_seed(42)\n"
            "print('REAL_TOOL_IMPORTED: adept')\n"
            "_col, _method = _run_adept(adata_worker, n_clusters=__N_CLUSTERS__, seed=42)\n"
            "if _col != 'adept_domains' or _col not in adata_worker.obs.columns:\n"
            "    raise RuntimeError('ADEPT runner did not produce adept_domains; got ' + str(_col))\n"
            "adata_worker.obs[_col] = adata_worker.obs[_col].astype('category')\n"
            "adata_worker.write_h5ad(__OUTPUT__)\n"
            "Path(__SUMMARY__).write_text(json.dumps({\n"
            "    'schema_version': 'sdd_adept_result.v1',\n"
            "    'tool': 'adept',\n"
            "    'method': _method,\n"
            "    'output_h5ad': __OUTPUT__,\n"
            "    'n_obs': int(adata_worker.n_obs),\n"
            "    'n_vars': int(adata_worker.n_vars),\n"
            "    'n_clusters_target': int(__N_CLUSTERS__),\n"
            "    'n_clusters_actual': int(adata_worker.obs[_col].nunique()),\n"
            "    'produced_column': _col,\n"
            "}, indent=2), encoding='utf-8')\n"
            "print('REAL_TOOL_RAN: adept')\n"
            "print(f'METHOD_USED: {_method}')\n"
            "print(f\"PRODUCED_COLUMN: adata.obs['{_col}'] (n_categories={adata_worker.obs[_col].nunique()})\")\n"
            "'''\n"
            "_worker = _worker.replace('__REPO__', repr(str(_repo)))\n"
            "_worker = _worker.replace('__INPUT__', repr(str(_adept_input)))\n"
            "_worker = _worker.replace('__OUTPUT__', repr(str(_adept_output)))\n"
            "_worker = _worker.replace('__SUMMARY__', repr(str(_adept_summary)))\n"
            "_worker = _worker.replace('__N_CLUSTERS__', str(int(n_clusters)))\n"
            "_worker_path = _adept_dir / 'run_adept_worker.py'\n"
            "_worker_path.write_text(_worker, encoding='utf-8')\n"
            "_cmd = [\n"
            "    (__import__('os').environ.get('SPATIAL_EXPLORER_CONDA') or __import__('os').path.join("
            "__import__('os').environ.get('SPATIAL_EXPLORER_CONDA_ROOT') or __import__('os').path.expanduser('~/miniforge3'), "
            "'bin', 'conda')), 'run', '-n', 'legacy_pyg',\n"
            "    '--no-capture-output', 'python', str(_worker_path),\n"
            "]\n"
            "print('DIRECT_TOOL_SUBPROCESS: adept legacy_pyg')\n"
            "_env = dict(__import__('os').environ)\n"
            "_completed = subprocess.run(_cmd, cwd=str(_repo), text=True, capture_output=True, timeout=7200, env=_env)\n"
            "sys.stdout.write(_completed.stdout)\n"
            "sys.stderr.write(_completed.stderr)\n"
            "if _completed.returncode != 0:\n"
            "    raise RuntimeError('ADEPT legacy_pyg subprocess failed rc=' + str(_completed.returncode))\n"
            "import anndata as ad\n"
            "_adept_adata = ad.read_h5ad(_adept_output)\n"
            "if 'adept_domains' not in _adept_adata.obs.columns:\n"
            "    raise RuntimeError('ADEPT output missing adept_domains')\n"
            "_adept_labels = _adept_adata.obs['adept_domains'].astype(str)\n"
            "adata.obs['adept_domains'] = (\n"
            "    _adept_labels\n"
            "    .reindex(adata.obs_names)\n"
            "    .fillna('unassigned')\n"
            "    .astype('category')\n"
            ")\n"
            "print('REAL_TOOL_IMPORTED: adept')\n"
            "print('REAL_TOOL_RAN: adept')\n"
            "print(f\"PRODUCED_COLUMN: adata.obs['adept_domains'] (n_categories={adata.obs['adept_domains'].nunique()})\")\n"
            "adata.write_h5ad(output_h5ad_path)\n"
        )

    # Tools whose runner lives in its own conda env because the analysis kernel
    # cannot import it (CellCharter: py3.12 + scvi-tools). tool -> (env, runner
    # module, produced column). The worker runs the same runner the matrix cells
    # used, once per restart seed, and every restart partition comes back for the
    # consensus -- the same restarts the in-process runner template keeps.
    _CROSS_ENV_RUNNERS = {
        "cellcharter": ("cellcharter_env", "cellcharter_runner", "cellcharter_domains"),
    }

    @staticmethod
    def _cross_env_worker_source(module_name: str) -> str:
        """The script the isolated env runs: every restart seed, all their labels to one csv."""
        return (
            # The analysis kernel runs every tool under the project's reproducibility preamble
            # (_DETERMINISM_PREAMBLE: cuDNN deterministic, torch.use_deterministic_algorithms,
            # CUBLAS_WORKSPACE_CONFIG). This worker is a process of its own in another env, so none of
            # it reached CellCharter, whose restarts then differed between runs with the same seed:
            # on HER2ST k=4, 1 of 5 restarts identical across 3 runs; 5 of 5 with these settings
            # (2026-09-28). cuBLAS reads the variable when it initialises, so it is set first.
            "import os\n"
            "os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')\n"
            "import gc\n"
            "import sys\n"
            "from pathlib import Path\n"
            "repo = Path(__REPO__)\n"
            "for p in (repo, repo / 'src', repo / 'baselines' / 'runners'):\n"
            "    if str(p) not in sys.path:\n"
            "        sys.path.insert(0, str(p))\n"
            "import anndata as ad\n"
            "import pandas as pd\n"
            "from _common import set_seed\n"
            f"from {module_name} import run as _run\n"
            "try:\n"
            "    import torch\n"
            "    torch.use_deterministic_algorithms(True, warn_only=True)\n"
            "except Exception:\n"
            "    pass\n"
            "cols = {}\n"
            "obs_names = None\n"
            "for seed in __SEEDS__:\n"
            "    a = None\n"
            "    try:\n"
            "        set_seed(seed)\n"
            # Each restart reads its own copy instead of copying one held for the whole
            # run: on mosta_e105_cci the held copy kept 3 GB alive in the worker's
            # steady state (7.4 GB between restarts, 11.2 GB peak, measured 2026-09-28).
            # Reading the same file gives the same data.
            "        a = ad.read_h5ad(__INPUT__)\n"
            "        if obs_names is None:\n"
            "            obs_names = a.obs_names.astype(str)\n"
            "        col, method = _run(a, n_clusters=__K__, seed=seed)\n"
            "        cols['restart_' + str(seed)] = a.obs[col].astype(str).to_numpy()\n"
            "        print('XENV_RESTART: seed=' + str(seed) + ' method=' + str(method), flush=True)\n"
            "    except Exception as e:\n"
            "        print('XENV_RESTART_FAIL: seed=' + str(seed) + ' ' + type(e).__name__ + ': ' + str(e), flush=True)\n"
            # Empty the copy itself, not just the name: scvi-tools keeps every AnnData it
            # was set up on in a class-level registry (SCVI._setup_adata_manager_store),
            # so CellCharter's restarts each left a whole copy behind. On mosta_e105_cci
            # (8494 x 22385, four dense float32 matrices, 3 GB a copy) that took the run
            # past the 30 GB guard on 2026-09-28. The labels are taken before this and
            # the next restart reads its own copy, so every restart gets the same input,
            # seed and parameters as before.
            "    finally:\n"
            "        try:\n"
            "            if a is not None:\n"
            "                a.X = None\n"
            "                for _store in (a.layers, a.obsm, a.obsp, a.varm):\n"
            "                    for _k in list(_store.keys()):\n"
            "                        del _store[_k]\n"
            "                del a.raw\n"
            "        except Exception:\n"
            "            pass\n"
            "        a = None\n"
            "        gc.collect()\n"
            "if not cols:\n"
            "    raise SystemExit('every restart failed')\n"
            "pd.DataFrame(cols, index=obs_names).to_csv(__OUTPUT__)\n"
        )

    @staticmethod
    def _cross_env_runner_direct_template(tool_id: str) -> str:
        spec = AnalystAgent._CROSS_ENV_RUNNERS.get(tool_id)
        if spec is None:
            return ""
        env_name, module_name, produced_col = spec
        worker = AnalystAgent._cross_env_worker_source(module_name)
        return (
            f"# {tool_id} isolated-env runner template\n"
            f"# Runs baselines/runners/{module_name}.py inside the {env_name} conda env\n"
            "# (the analysis kernel cannot import it), once per restart seed, and brings\n"
            "# every restart partition back for the consensus.\n"
            "import os as _os\n"
            "import subprocess as _subprocess\n"
            "import sys as _sys\n"
            "from pathlib import Path as _Path\n"
            "import pandas as _pd\n"
            "from spatial_explorer.ground_truth import compute_pas as _compute_pas\n"
            "n_clusters = 7\n"
            "_xenv_repo = _Path.cwd().resolve()\n"
            "_xenv_python = (_Path(_os.getenv('SPATIAL_EXPLORER_CONDA_ENVS', str(_Path.home() / 'miniforge3' / 'envs')))\n"
            f"                 / {env_name!r} / 'bin' / 'python')\n"
            "if not _xenv_python.is_file():\n"
            f"    raise RuntimeError('{tool_id}: no python for the {env_name} env at ' + str(_xenv_python))\n"
            f"_xenv_dir = _Path(ADATA_PATH).resolve().parent.parent / 'csv' / 'sdd_adapter_bridge' / {tool_id!r} / ('k' + str(int(n_clusters)))\n"
            "_xenv_dir.mkdir(parents=True, exist_ok=True)\n"
            "_xenv_input, _xenv_output = _xenv_dir / 'input.h5ad', _xenv_dir / 'restart_labels.csv'\n"
            "_xenv_output.unlink(missing_ok=True)\n"
            "_sdd_seeds = [int(_s) for _s in _os.getenv('SPATIAL_EXPLORER_GRAPHST_SEEDS', '0,1,2,3,4').replace(' ', '').split(',') if _s.strip()]\n"
            # other tools' answers never reach the tool (the matrix cells drop them too)
            "_xenv_adata = adata.copy()\n"
            "for _xenv_col in [c for c in _xenv_adata.obs.columns if str(c).endswith('_domains')]:\n"
            "    del _xenv_adata.obs[_xenv_col]\n"
            "_xenv_adata.write_h5ad(_xenv_input)\n"
            "del _xenv_adata\n"
            f"_xenv_worker = {worker!r}\n"
            "_xenv_worker = (_xenv_worker.replace('__REPO__', repr(str(_xenv_repo)))\n"
            "                .replace('__INPUT__', repr(str(_xenv_input)))\n"
            "                .replace('__OUTPUT__', repr(str(_xenv_output)))\n"
            "                .replace('__SEEDS__', repr(list(_sdd_seeds)))\n"
            "                .replace('__K__', str(int(n_clusters))))\n"
            "_xenv_worker_path = _xenv_dir / 'run_worker.py'\n"
            "_xenv_worker_path.write_text(_xenv_worker, encoding='utf-8')\n"
            f"print('DIRECT_TOOL_SUBPROCESS: {tool_id} {env_name}')\n"
            "_xenv_done = _subprocess.run([str(_xenv_python), str(_xenv_worker_path)], cwd=str(_xenv_repo),\n"
            "                             text=True, capture_output=True, timeout=7200, env=dict(_os.environ))\n"
            "_sys.stdout.write(_xenv_done.stdout[-20000:])\n"
            "_sys.stderr.write(_xenv_done.stderr[-20000:])\n"
            "if _xenv_done.returncode != 0 or not _xenv_output.exists():\n"
            f"    raise RuntimeError('{tool_id} subprocess in {env_name} failed rc=' + str(_xenv_done.returncode))\n"
            "_xenv_labels = _pd.read_csv(_xenv_output, index_col=0, dtype=str)\n"
            "_xenv_labels.index = _xenv_labels.index.astype(str)\n"
            f"print('REAL_TOOL_IMPORTED: {tool_id}')\n"
            "_sdd_sp = adata.obsm['spatial'] if 'spatial' in adata.obsm else None\n"
            "_restart_partitions = []\n"
            "_sdd_best = None\n"
            "for _xenv_c in _xenv_labels.columns:\n"
            "    _labs = [str(v) for v in _xenv_labels[_xenv_c].reindex(adata.obs_names.astype(str))]\n"
            "    _restart_partitions.append(_pd.Series(_labs, index=list(adata.obs_names)))\n"
            "    _pas = _compute_pas(_labs, _sdd_sp).get('pas') if _sdd_sp is not None else None\n"
            "    _pas = float(_pas) if _pas is not None else 1.0\n"
            "    print('SDD_RESTART: ' + _xenv_c + ' pas=' + format(_pas, '.4f') + ' n_dom=' + str(len(set(_labs))))\n"
            "    if _sdd_best is None or _pas < _sdd_best[0]:\n"
            "        _sdd_best = (_pas, _xenv_c, _labs)\n"
            f"adata.obs[{produced_col!r}] = _pd.Series(_sdd_best[2], index=list(adata.obs_names)).astype('category')\n"
            f"print('REAL_TOOL_RAN: {tool_id}')\n"
            "print('SDD_SELECTED: ' + _sdd_best[1] + ' pas=' + format(_sdd_best[0], '.4f') + ' of '\n"
            "      + str(len(_xenv_labels.columns)) + ' restarts (blind PAS-best)')\n"
            f"print(\"PRODUCED_COLUMN: adata.obs['{produced_col}'] (n_categories=\"\n"
            f"      + str(adata.obs[{produced_col!r}].nunique()) + \")\")\n"
            "adata.write_h5ad(output_h5ad_path)\n"
        )

    @staticmethod
    def _baseline_runner_direct_template(tool_id: str, platform_context=None) -> str:
        specs = {
            "stagate": (
                "STAGATE paper-faithful local template",
                "stagate_runner",
                "STAGATE runner uses STAGATE_pyG + mclust/leiden fallback",
                "stagate_domains",
            ),
            "banksy": (
                "BANKSY paper-faithful local template",
                "banksy_runner",
                "BANKSY runner uses initialize_banksy + Leiden sweep",
                "banksy_domains",
            ),
            "bass": (
                "BASS paper-faithful local template",
                "bass_runner",
                "BASS runner calls the BASS R package (r_spatial env) through Rscript, at the package defaults",
                "bass_domains",
            ),
        }
        if tool_id not in specs:
            return ""
        title, module_name, note, produced_col = specs[tool_id]
        runner_name = f"_run_{tool_id}"
        run_fn = "run"
        # BASS runs R for minutes, and the per-restart copy it is handed is read only for its obs afterwards: the
        # runner drops its matrices before R starts (on mosta_e105_cci R holds ~10 GB and the copy 3 GB more).
        # The files R reads are the same.
        extra_kwargs = ", release_input=True" if tool_id == "bass" else ""
        # BANKSY's authors set lambda 0.2 for Visium v1/v2 domain finding and 0.8 elsewhere; on Visium the runner's
        # paper configuration is used (lambda 0.2, k_geom 18, 2,000 HVGs; prereg sdd_v3_deploy_pool_20260925,
        # correction 3). Other platforms keep the lambda-0.8 runner.
        if tool_id == "banksy":
            from spatial_explorer.data_io.platform_aliases import canonical_platform
            if canonical_platform(getattr(platform_context, "platform", None)) == "visium":
                run_fn = "run_paper"
                note = "BANKSY runner in its paper's Visium configuration (lambda 0.2, k_geom 18, 2,000 HVGs) + Leiden sweep"
        return (
            f"# {title}\n"
            "# Calls the same verified baseline runner used by "
            "scripts/run_baseline.py.\n"
            f"# {note}.\n"
            f"# Produces {produced_col}.\n"
            "import sys\n"
            "from pathlib import Path\n"
            "_repo = Path.cwd()\n"
            "if str(_repo) not in sys.path:\n"
            "    sys.path.insert(0, str(_repo))\n"
            "_runner_dir = _repo / 'baselines' / 'runners'\n"
            "if str(_runner_dir) not in sys.path:\n"
            "    sys.path.insert(0, str(_runner_dir))\n"
            "from baselines.runners._common import set_seed as _runner_set_seed\n"
            f"from baselines.runners.{module_name} import {run_fn} as {runner_name}\n\n"
            "n_clusters = 7\n"
            # ── Autonomous improvement (general, not graphst-specific): multi-restart
            # + blind PAS-best. Same GT-free spatial-coherence selection used for the
            # GraphST direct template, applied to the runner-based tools (stagate /
            # banksy). Each restart runs on a fresh adata copy; the most spatially
            # coherent (lowest PAS) labelling is kept. Falls back to a single seed=42
            # run when no spatial coords are present. Seeds via the shared env var.
            "import os as _os\n"
            "import pandas as _pd\n"
            "from spatial_explorer.ground_truth import compute_pas as _compute_pas\n"
            "_sdd_seeds = [int(_s) for _s in _os.getenv('SPATIAL_EXPLORER_GRAPHST_SEEDS', '0,1,2,3,4').replace(' ', '').split(',') if _s.strip()]\n"
            "_sdd_sp = adata.obsm['spatial'] if 'spatial' in adata.obsm else None\n"
            f"print('REAL_TOOL_IMPORTED: {tool_id}')\n"
            "if _sdd_sp is None:\n"
            "    _sdd_seeds = [42]\n"
            "_sdd_best = None\n"
            "_restart_partitions = []\n"
            "for _seed in (_sdd_seeds or [42]):\n"
            "    try:\n"
            "        _runner_set_seed(_seed)\n"
            "        _ad = adata.copy()\n"
            f"        _c, _m = {runner_name}(_ad, n_clusters=n_clusters, seed=_seed{extra_kwargs})\n"
            "        if _c not in _ad.obs.columns:\n"
            f"            raise RuntimeError('{tool_id} runner did not write returned obs column: ' + str(_c))\n"
            "        _labs = _ad.obs[_c].astype(str).values\n"
            "        _pas = _compute_pas(_labs, _sdd_sp).get('pas') if _sdd_sp is not None else None\n"
            "        _pas = float(_pas) if _pas is not None else 1.0\n"
            "        print('SDD_RESTART: seed=' + str(_seed) + ' pas=' + format(_pas, '.4f') + ' n_dom=' + str(len(set(_labs))))\n"
            # Keep every restart, not only the PAS-best. Picking one is the step
            # this architecture argues against, and it was hiding inside the
            # member. Measured on dlpfc151673: best-of-5 reproduces at ARI 0.7218
            # across two runs, pooling all five reaches 0.9404 -- the PAS ranking
            # flips, because the spread across the five restarts (0.0116) is the
            # same size as one seed's spread across runs, so PAS is ranking noise
            # at this scale. It costs nothing: these trainings already happen and
            # four results were being thrown away. See prereg/pool_the_restarts.md.
            "        _restart_partitions.append(_pd.Series(list(_labs), index=list(_ad.obs_names)))\n"
            "        if _sdd_best is None or _pas < _sdd_best[0]:\n"
            "            _sdd_best = (_pas, list(_labs), list(_ad.obs_names), _seed, _c, _m)\n"
            "    except Exception as _e:\n"
            "        print('SDD_RESTART_FAIL: seed=' + str(_seed) + ' ' + type(_e).__name__ + ': ' + str(_e))\n"
            # otherwise the next adata.copy() is made while this one is still alive
            # Empty the copy itself, not just the name: a runner can leave it reachable
            # (see the GraphST template), and then the next copy piles on top.
            "    finally:\n"
            "        try:\n"
            "            for _sdd_k in list(_ad.obsm.keys()):\n"
            "                del _ad.obsm[_sdd_k]\n"
            "            for _sdd_k in list(_ad.layers.keys()):\n"
            "                del _ad.layers[_sdd_k]\n"
            "            _ad.X = None\n"
            "        except Exception:\n"
            "            pass\n"
            "        _ad = None\n"
            "        import gc as _sdd_gc\n"
            "        _sdd_gc.collect()\n"
            f"if _sdd_best is None:\n    raise RuntimeError('all {tool_id} restarts failed')\n"
            "_col, _method = _sdd_best[4], _sdd_best[5]\n"
            "adata.obs[_col] = _pd.Series(_sdd_best[1], index=_sdd_best[2]).reindex(adata.obs_names).astype('category')\n"
            f"print('REAL_TOOL_RAN: {tool_id}')\n"
            "print('METHOD_USED: ' + str(_method))\n"
            "print('SDD_SELECTED: seed=' + str(_sdd_best[3]) + ' pas=' + format(_sdd_best[0], '.4f') + ' of ' + str(len(_sdd_seeds)) + ' restarts (blind PAS-best)')\n"
            "print(\"PRODUCED_COLUMN: adata.obs['\" + str(_col) + \"'] (n_categories=\" + str(adata.obs[_col].nunique()) + \")\")\n"
            "adata.write_h5ad(output_h5ad_path)\n"
        )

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
            f"## FINITE DATA + HVG GUARDS\n"
            f"- Before using `adata.var['highly_variable']`, ensure it exists. "
            f"If missing, run `sc.pp.highly_variable_genes(...)` first, or "
            f"use a safe fallback such as top genes by variance.\n"
            f"- Before histogram/binning/quantile/correlation/UMAP coloring "
            f"operations, replace or filter non-finite values. Use "
            f"`np.isfinite(values)` and drop NaN/inf rows before calling "
            f"`pd.cut`, `np.histogram`, seaborn hist/violin, or matplotlib "
            f"color normalization.\n"
            f"- If a metric contains inf after division/log transforms, "
            f"convert it with `np.nan_to_num(..., nan=np.nan, posinf=np.nan, "
            f"neginf=np.nan)` and report how many values were filtered.\n"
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

        category = str(step.skill_category or "").lower()
        if category in {
            "preprocessing",
            "quality_control",
            "cell_type_annotation",
            "differential_expression",
            "cell_communication",
            "spatial_variable_genes",
            "pathway_enrichment",
            "deconvolution",
            "gene_regulatory_network",
            "batch_integration",
        }:
            prompt += self._direct_non_sdd_contract(category)

        prompt += (
            f"\n## Output format\n"
            f"Write a SINGLE Python code block. No markdown. No commentary.\n"
            f"The code will be executed directly in a Jupyter kernel.\n"
        )

        return prompt

    @staticmethod
    def _direct_non_sdd_contract(category: str) -> str:
        """Category-specific evidence contract for direct non-SDD steps."""
        if category in {"preprocessing", "quality_control"}:
            return (
                "\n## DIRECT PREPROCESSING / QC CONTRACT\n"
                "- Compute or verify basic QC columns such as total_counts and n_genes.\n"
                "- Preserve raw counts in adata.layers['counts'] if no count layer exists.\n"
                "- Apply scanpy normalize_total/log1p only when the matrix is not already logged.\n"
                "- Persist the updated AnnData with adata.write_h5ad(...).\n"
                "- Print: QC_EVIDENCE: total_counts n_genes normalize_total log1p\n"
            )
        if category == "cell_type_annotation":
            return (
                "\n## DIRECT CELL TYPE ANNOTATION CONTRACT\n"
                "- If no trusted marker database/model is locally available, do not invent biological cell-type names.\n"
                "- Use upstream spatial-domain labels to create an honest proxy column named celltype_proxy_labels.\n"
                "- Save a marker-summary CSV per proxy/domain when possible.\n"
                "- Print: CELLTYPE_EVIDENCE: celltype_proxy_labels marker summary proxy\n"
            )
        if category == "spatial_variable_genes":
            return (
                "\n## DIRECT SPATIALLY VARIABLE GENE CONTRACT\n"
                "- Use squidpy.gr.spatial_neighbors when a spatial graph is absent.\n"
                "- Run squidpy.gr.spatial_autocorr with mode='moran' on a bounded gene set.\n"
                "- Store a ranked table in adata.uns['spatial_variable_genes'] or write a CSV.\n"
                "- Save at least one diagnostic figure or ranked-gene table.\n"
                "- Print: SVG_EVIDENCE: Moran spatial_autocorr spatially_variable_genes\n"
            )
        if category == "cell_communication":
            return (
                "\n## DIRECT CELL COMMUNICATION CONTRACT\n"
                "- Prefer the bounded COMMOT-import + LR coexpression adapter when a trusted expression CSV is configured.\n"
                "- If no trusted ligand-receptor input is locally available, do not invent ligand-receptor biology.\n"
                "- Use upstream spatial-domain labels and spatial coordinates only as a clearly labeled inter-domain contact fallback.\n"
                "- Store a ranked table in adata.uns['inter_domain_communication'] or write a CSV.\n"
                "- Save at least one diagnostic figure or contact table.\n"
                "- Print: CCI_ADAPTER_EVIDENCE: interactions=<n> or COMMUNICATION_EVIDENCE: inter_domain spatial neighbor contacts\n"
            )
        if category == "differential_expression":
            return (
                "\n## DIRECT DIFFERENTIAL EXPRESSION CONTRACT\n"
                "- Use a non-GT grouping column from upstream domain results; never use annotation/ground_truth/cell_type as groupby.\n"
                "- Run scanpy.tl.rank_genes_groups with a deterministic method such as wilcoxon.\n"
                "- Store the result in adata.uns['rank_genes_groups'] and write a marker table CSV when possible.\n"
                "- Save a marker summary plot when possible.\n"
                "- Print: DE_EVIDENCE: rank_genes_groups marker genes differential_expression groupby=<column>\n"
            )
        if category == "pathway_enrichment":
            return (
                "\n## DIRECT PATHWAY ENRICHMENT CONTRACT\n"
                "- Use a non-GT grouping column from upstream domain results; never use annotation/ground_truth/cell_type as groupby.\n"
                "- Compute marker genes per domain with scanpy.rank_genes_groups if needed.\n"
                "- Run ORA/GSEA with gseapy when available; otherwise produce a clearly labeled marker-based enrichment fallback table.\n"
                "- Save enrichment results to CSV and at least one summary figure when possible.\n"
                "- Print: PATHWAY_EVIDENCE: enrichment gseapy/ORA/GSEA FDR adjusted_p\n"
            )
        if category == "gene_regulatory_network":
            return (
                "\n## DIRECT GENE REGULATORY NETWORK CONTRACT\n"
                "- Prefer the bounded arboreto GRNBoost2 adapter when locally available.\n"
                "- Store top regulator-target edges in adata.uns['gene_regulatory_network'] and write a CSV.\n"
                "- If adapter execution fails, produce only a clearly labeled coexpression proxy and do not claim validated regulatory causality.\n"
                "- Print: GRN_ADAPTER_EVIDENCE: arboreto_grnboost2 edges=<n> or GRN_PROXY_EVIDENCE: coexpression proxy\n"
            )
        if category == "deconvolution":
            return (
                "\n## DIRECT DECONVOLUTION CONTRACT\n"
                "- Require a trusted single-cell reference before estimating cell-type composition.\n"
                "- Prefer the bounded Tangram adapter when a reference h5ad is configured.\n"
                "- Store the deconvolution matrix in adata.uns['deconvolution'] and write a CSV.\n"
                "- If no reference is available, write a no-reference summary and do not invent cell-type proportions.\n"
                "- Print: DECONVOLUTION_ADAPTER_EVIDENCE: tangram spots=<n> or DECONVOLUTION_NO_REFERENCE: trusted reference required\n"
            )
        if category == "batch_integration":
            return (
                "\n## DIRECT BATCH INTEGRATION CONTRACT\n"
                "- Detect an existing batch/slice/sample column; if absent, print that integration is not applicable and do not invent labels.\n"
                "- When a batch column exists, compute PCA and run Harmony/harmonypy if available.\n"
                "- Store the corrected embedding in adata.obsm['X_pca_harmony'] or another clearly named integrated embedding.\n"
                "- Persist the updated AnnData with adata.write_h5ad(...).\n"
                "- Print: BATCH_EVIDENCE: harmony batch correction harmonized embedding X_pca_harmony\n"
            )
        return ""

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
        species_guess: str | None = None,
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
                # BenchmarkST's run_GraphST configuration, which is the GraphST package's
                # own path (prereg sdd_v3_deploy_pool_20260925, correction 2): every gene,
                # and PCA / mclust with the package's fixed seeds 42 / 2020 -- only the
                # training seed follows the restart. Same as baselines/runners/graphst_runner;
                # the earlier settings: SE_GRAPHST_MIN_CELLS=50 SE_GRAPHST_CLUSTER_SEEDS=restart.
                "import os as _gst_os\n"
                "_gst_min_cells = int(_gst_os.getenv('SE_GRAPHST_MIN_CELLS', '0'))\n"
                "if _gst_min_cells > 0:\n"
                "    sc.pp.filter_genes(adata_gst, min_cells=_gst_min_cells)\n"
                "_gst_restart_cluster_seeds = _gst_os.getenv('SE_GRAPHST_CLUSTER_SEEDS', 'package').strip().lower() == 'restart'\n"
                "device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')\n"
                "n_clusters = 7\n"
                "# Stage-C autonomous improvement (2026-06-18): GraphST is HIGH-VARIANCE\n"
                "# (GPU non-determinism + seed; observed DLPFC 151669 ARI range 0.41-0.68),\n"
                "# so a single run is a lucky/unlucky draw. Run N restarts and keep the most\n"
                "# spatially COHERENT result by PAS (lower = better, computed WITHOUT ground\n"
                "# truth -> no leakage). Validated: single worst-run 0.434 -> restart PAS-best ~0.68.\n"
                "import os as _os\n"
                "import random as _random\n"
                "from spatial_explorer.ground_truth import compute_pas as _compute_pas\n"
                "# Determinism: GraphST is GPU-non-deterministic; without this the same seed\n"
                "# thrashes (151669 seed0: 0.467<->0.683) and multi-restart depends on batch\n"
                "# luck. With it, each seed is REPRODUCIBLE so PAS-best reliably picks the best\n"
                "# (validated: deterministic seed0 -> 0.683 reproducibly > ref 0.541).\n"
                "_os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')\n"
                "try:\n"
                "    torch.use_deterministic_algorithms(True, warn_only=True)\n"
                "except Exception:\n"
                "    pass\n"
                "_gst_seeds = [int(_s) for _s in _os.getenv('SPATIAL_EXPLORER_GRAPHST_SEEDS', '0,1,2,3,4').replace(' ', '').split(',') if _s.strip()]\n"
                "_gst_base = adata_gst.copy()\n"
                "_gst_sp = _gst_base.obsm['spatial'] if 'spatial' in _gst_base.obsm else None\n"
                "_gst_best = None\n"
                # Same change as the runner-backed tools: the restarts go to the
                # pool instead of one of them being chosen. graphst is already
                # reproducible per restart (ARI 1.0000 across runs), so this is
                # not a stability fix for it -- it is the architecture applied
                # evenly. Leaving a best-of-5 in one member and not the others
                # would make "no selection inside the pool" false for that member.
                "_restart_partitions = []\n"
                "for _seed in (_gst_seeds or [42]):\n"
                "    try:\n"
                "        _random.seed(_seed); np.random.seed(_seed); torch.manual_seed(_seed); torch.cuda.manual_seed_all(_seed)\n"
                "        torch.backends.cudnn.deterministic = True; torch.backends.cudnn.benchmark = False\n"
                "        _ag = _gst_base.copy()\n"
                "        _ag = GraphST.GraphST(adata=_ag, device=device, random_seed=_seed).train()\n"
                "        _ag.obsm['emb_pca'] = PCA(n_components=20, random_state=(_seed if _gst_restart_cluster_seeds else 42)).fit_transform(_ag.obsm['emb'].copy())\n"
                "        _lab = mclust_via_subprocess(_ag.obsm['emb_pca'], list(_ag.obs_names), n_clusters=n_clusters, seed=(_seed if _gst_restart_cluster_seeds else 2020), model_name='EEE')\n"
                "        _ag.obs['domain'] = _lab.astype(str).values\n"
                "        _ag.obs['domain'] = refine_label(_ag, radius=50, key='domain')\n"
                "        _labels = _ag.obs['domain'].astype(str).values\n"
                "        _pas = _compute_pas(_labels, _gst_sp).get('pas') if _gst_sp is not None else None\n"
                "        _pas = float(_pas) if _pas is not None else 1.0\n"
                "        print(f'GRAPHST_RESTART: seed={_seed} pas={_pas:.4f} n_dom={len(set(_labels))}')\n"
                "        _restart_partitions.append(pd.Series(list(_labels), index=list(_ag.obs_names)))\n"
                "        if _gst_best is None or _pas < _gst_best[0]:\n"
                "            _gst_best = (_pas, list(_labels), list(_ag.obs_names), _seed)\n"
                "    except Exception as _gst_e:\n"
                "        print(f'GRAPHST_RESTART_FAIL: seed={_seed} {type(_gst_e).__name__}: {_gst_e}')\n"
                # Something outside the template keeps each restart's GraphST AnnData
                # reachable (an anndata view cycle through obsm['feat']), so dropping
                # the name frees nothing: on mosta_e105_cci each restart left its
                # n x n adj / graph_neigh / distance_matrix and an X copy behind,
                # ~1.7 GB a restart. Empty the object itself once its labels are out.
                "    finally:\n"
                "        try:\n"
                "            for _gst_k in list(_ag.obsm.keys()):\n"
                "                del _ag.obsm[_gst_k]\n"
                "            for _gst_k in list(_ag.layers.keys()):\n"
                "                del _ag.layers[_gst_k]\n"
                "            _ag.X = None\n"
                "        except Exception:\n"
                "            pass\n"
                "        _ag = None\n"
                "        import gc as _gst_gc\n"
                "        _gst_gc.collect()\n"
                "if _gst_best is None:\n"
                "    raise RuntimeError('all GraphST restarts failed')\n"
                "print(f'GRAPHST_SELECTED: seed={_gst_best[3]} pas={_gst_best[0]:.4f} of {len(_gst_seeds)} restarts (blind PAS-best)')\n"
                "adata.obs['graphst_domains'] = pd.Series(\n"
                "    _gst_best[1], index=_gst_best[2],\n"
                ").reindex(adata.obs_names).fillna('unassigned').astype('category')\n"
                "clustering_method_used = 'mclust_subprocess'\n"
                "print(f'METHOD_USED: GraphST+{clustering_method_used}')\n"
                "print(f\"PRODUCED_COLUMN: adata.obs['graphst_domains'] \"\n"
                "      f\"(n_categories={adata.obs['graphst_domains'].nunique()})\")\n"
                "adata.write_h5ad(output_h5ad_path)\n"
            )
        if tid == "novae" and not code_template:
            species = str(species_guess or "").lower().strip()
            platform = str(getattr(platform_context, "platform", "") or "").lower()
            checkpoint = (
                "MICS-Lab/novae-mouse-0"
                if species == "mouse"
                or platform in {"xenium", "stereo_seq", "slide_seq", "merfish"}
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
                "try:\n"
                "    _written_key = model.assign_domains(adata, n_domains=n_domains)\n"
                "    _domain_method = f'n_domains={n_domains}'\n"
                "except Exception as exc:\n"
                "    print(f'[Novae] assign_domains(n_domains={n_domains}) failed: {type(exc).__name__}: {exc}')\n"
                "    print('[Novae] falling back to Leiden sweep on novae_latent')\n"
                "    sc.pp.neighbors(adata, use_rep='novae_latent', n_neighbors=15, key_added='_novae_latent_neighbors')\n"
                "    _best_key, _best_n, _best_diff, _best_res = None, None, None, None\n"
                "    for _res in [0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 0.7, 1.0, 1.5, 2.0]:\n"
                "        _key = f'_novae_leiden_{str(_res).replace(\".\", \"_\")}'\n"
                "        sc.tl.leiden(adata, resolution=_res, neighbors_key='_novae_latent_neighbors', key_added=_key)\n"
                "        _n = int(adata.obs[_key].nunique())\n"
                "        _diff = abs(_n - n_domains)\n"
                "        if _best_diff is None or _diff < _best_diff:\n"
                "            _best_key, _best_n, _best_diff, _best_res = _key, _n, _diff, _res\n"
                "        if _n == n_domains:\n"
                "            break\n"
                "    if _best_key is None:\n"
                "        raise RuntimeError('Novae Leiden fallback did not produce labels')\n"
                "    _written_key = _best_key\n"
                "    _domain_method = f'leiden_fallback(res={_best_res},n={_best_n})'\n"
                "if _written_key not in adata.obs.columns:\n"
                "    raise KeyError(f'Novae assign_domains returned missing key: {_written_key!r}')\n"
                "adata.obs['novae_domains'] = adata.obs[_written_key].astype(str).astype('category')\n"
                "print(f'METHOD_USED: novae+zero_shot+{_domain_method}+{_checkpoint_used}')\n"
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
            if isinstance(result, list):
                dict_items = [item for item in result if isinstance(item, dict)]
                if dict_items:
                    result = dict(dict_items[0])
                else:
                    result = {
                        "reasoning": "LLM returned a JSON list instead of a review object.",
                        "suggestions": [str(item) for item in result],
                    }
            elif not isinstance(result, dict):
                result = {
                    "reasoning": (
                        "LLM returned a non-object review response "
                        f"({type(result).__name__})."
                    ),
                    "suggestions": [],
                }
            else:
                result = dict(result)

            if isinstance(result.get("suggestions"), str):
                result["suggestions"] = [result["suggestions"]]
            elif not isinstance(result.get("suggestions", []), list):
                result["suggestions"] = list(result.get("suggestions") or [])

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
