"""3-mode tool selector for SpatialExplorer.

Adapted from SpatialAgent's ToolRegistry + EmbedToolRetriever + LLMToolSelector
pattern, simplified to work with our existing tools.json format.

Three selection modes:
  - "all": return all tools (for full context injection)
  - "rule": keyword/category matching against trigger_conditions + anti_conditions
  - "llm": use litellm to rank top-k tools given task description
"""
# ────────────────────────────────────────────────────────────────────────
# FUTURE SCHEMA: data_feature_match
#
# Planned extension to each tool card in tools.json. Will enable the upcoming
# DataScoutAgent (Phase 3) to perform deterministic data-feature → tool matching
# alongside the existing trigger_conditions/anti_conditions (which are LLM-consumed
# natural language). NOT YET POPULATED on any tool as of Phase 1 (2026-04-17).
#
# Proposed schema (to be added to each tool dict):
#   "data_feature_match": {
#     "tissue_topology": ["discrete_patches" | "continuous_gradient" | "layered" | "mixed"],
#     "min_spots": 500,
#     "max_spots": 100000,
#     "requires_HE_image": false,
#     "requires_reference_scrna": false,
#     "sparsity_tolerance": "low" | "medium" | "high",
#     "supports_species": ["human", "mouse", "any"],
#     "platform_compatibility": ["visium", "stereo_seq", "merfish", "slide_seq", "any"],
#     "gpu_recommended": false,
#     "ground_truth_benchmark": {
#       "DLPFC_ARI": 0.46,
#       "mouse_brain_ARI": null
#     }
#   }
#
# Rationale: trigger_conditions/anti_conditions are natural language (LLM-consumed).
# data_feature_match is structured (Python deterministic matching). Complementary,
# not redundant. Phase 2 will backfill this field starting with spatial_domain_detection
# category (16 tools).
# ────────────────────────────────────────────────────────────────────────
from __future__ import annotations

import json
import os
import re

from spatial_explorer.data_io.platform_aliases import canonical_platform

_TOOLS_JSON_PATH = os.path.join(os.path.dirname(__file__), "tools.json")

# Tools that are always available (core spatial analysis stack)
ALWAYS_LOADED_TOOLS = {"scanpy", "squidpy", "anndata", "matplotlib", "numpy", "pandas"}


class ToolSelector:
    """Select relevant tools from the registry for a given analysis task.

    Usage::

        ts = ToolSelector()
        tools = ts.select_tools("spatial domain detection with BayesSpace", mode="rule", top_k=10)
        always = ts.get_always_loaded_tools()
    """

    def __init__(self, tools_json_path: str | None = None):
        self._tools_path = tools_json_path or _TOOLS_JSON_PATH
        self._tools: list[dict] = []
        self._by_id: dict[str, dict] = {}
        self._by_category: dict[str, list[dict]] = {}
        self._load_tools()

    def _load_tools(self) -> None:
        """Load tools from tools.json."""
        if not os.path.exists(self._tools_path):
            return
        with open(self._tools_path, encoding="utf-8") as f:
            data = json.load(f)
        self._tools = data.get("tools", [])
        for tool in self._tools:
            tid = tool.get("id", "")
            self._by_id[tid] = tool
            cat = tool.get("category", "uncategorized")
            self._by_category.setdefault(cat, []).append(tool)

    # Hybrid mode: rule first, fallback to LLM if rule results are insufficient
    HYBRID_MIN_RULE_HITS = 4

    def select_tools(
        self,
        task: str,
        mode: str = "hybrid",
        top_k: int = 10,
        category_filter: str | None = None,
    ) -> list[dict]:
        """Select tools relevant to a task description.

        Args:
            task: Natural language task description.
            mode: Selection mode — "all", "rule", "llm", or "hybrid" (default).
            top_k: Maximum number of tools to return (for rule/llm/hybrid modes).
            category_filter: Optional category to restrict to.

        Returns:
            List of tool dicts from tools.json, sorted by relevance.
        """
        if mode == "all":
            tools = self._tools
            if category_filter:
                tools = [t for t in tools if t.get("category") == category_filter]
            return tools

        if mode == "rule":
            return self._rule_select(task, top_k, category_filter)

        if mode == "llm":
            return self._llm_select(task, top_k, category_filter)

        if mode == "hybrid":
            return self._hybrid_select(task, top_k, category_filter)

        raise ValueError(
            f"Unknown mode: {mode!r}. Use 'all', 'rule', 'llm', or 'hybrid'."
        )

    def _hybrid_select(
        self, task: str, top_k: int, category_filter: str | None
    ) -> list[dict]:
        """Hybrid selection: rule first, LLM fallback if rule hits are insufficient.

        Rule-based keyword matching is fast and deterministic. For complex semantic
        queries where keyword matching fails (< HYBRID_MIN_RULE_HITS results), we
        fall back to LLM-based selection. Results from the two modes are merged,
        deduplicated by tool ID, and trimmed to top_k.
        """
        rule_hits = self._rule_select(task, top_k, category_filter)

        # If rule mode gives enough results, return them directly (fast path)
        if len(rule_hits) >= self.HYBRID_MIN_RULE_HITS:
            return rule_hits

        # Otherwise, supplement with LLM-selected tools.
        # Print only the FIRST fallback per process so the logs are readable.
        # Subsequent calls bump a counter shown in the summary.
        if not getattr(ToolSelector, "_hybrid_fallback_announced", False):
            print(
                f"  [ToolSelector/hybrid] rule mode yielded {len(rule_hits)} hit(s) "
                f"(< {self.HYBRID_MIN_RULE_HITS}); falling back to LLM selection "
                f"(further fallbacks suppressed)"
            )
            ToolSelector._hybrid_fallback_announced = True
        ToolSelector._hybrid_fallback_count = (
            getattr(ToolSelector, "_hybrid_fallback_count", 0) + 1
        )
        llm_hits = self._llm_select(task, top_k, category_filter)

        # Merge, preserving rule mode priority (rule first, then new LLM picks)
        seen_ids = {t["id"] for t in rule_hits}
        merged = list(rule_hits)
        for t in llm_hits:
            if t["id"] not in seen_ids:
                merged.append(t)
                seen_ids.add(t["id"])
            if len(merged) >= top_k:
                break

        return merged[:top_k]

    def _rule_select(
        self, task: str, top_k: int, category_filter: str | None
    ) -> list[dict]:
        """Keyword-based tool selection using trigger_conditions and anti_conditions."""
        task_lower = task.lower()
        scored = []

        for tool in self._tools:
            if category_filter and tool.get("category") != category_filter:
                continue

            score = 0

            # Check anti_conditions (exclusion)
            anti = tool.get("anti_conditions", [])
            if any(ac.lower() in task_lower for ac in anti):
                continue

            # Check trigger_conditions (inclusion)
            triggers = tool.get("trigger_conditions", [])
            for trigger in triggers:
                if trigger.lower() in task_lower:
                    score += 2

            # Name match
            name = tool.get("name", "").lower()
            tid = tool.get("id", "").lower()
            if name in task_lower or tid in task_lower:
                score += 5

            # Category relevance
            cat = tool.get("category", "").lower().replace("_", " ")
            cat_words = set(cat.split())
            task_words = set(re.findall(r"\w+", task_lower))
            overlap = cat_words & task_words
            score += len(overlap) * 1

            # Priority boost (tools.json uses string values: high/medium/low)
            priority_map = {"high": 3, "medium": 2, "low": 1}
            priority_str = str(tool.get("priority", "medium")).lower()
            score += priority_map.get(priority_str, 1)

            if score > 0:
                scored.append((score, tool))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [t for _, t in scored[:top_k]]

    def _llm_select(
        self, task: str, top_k: int, category_filter: str | None
    ) -> list[dict]:
        """LLM-based tool selection (fallback for complex queries)."""
        try:
            import litellm
        except ImportError:
            return self._rule_select(task, top_k, category_filter)

        candidates = self._tools
        if category_filter:
            candidates = [t for t in candidates if t.get("category") == category_filter]

        # Build compact tool list for LLM
        tool_lines = []
        for t in candidates:
            tool_lines.append(
                f"- {t['id']}: {t['name']} ({t.get('category', '?')}) — "
                f"triggers: {', '.join(t.get('trigger_conditions', [])[:3])}"
            )

        prompt = (
            f"Given this spatial transcriptomics analysis task:\n"
            f"\"{task}\"\n\n"
            f"Select the {top_k} most relevant tools from this list:\n"
            + "\n".join(tool_lines) + "\n\n"
            f"Reply with ONLY the tool IDs, one per line (e.g., squidpy)."
        )

        try:
            from spatial_explorer.agents.llm_utils import _completion_with_retry
            model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
            resp = _completion_with_retry(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0,
            )
            text = resp.choices[0].message.content.strip()
            chosen_ids = [line.strip().lower() for line in text.split("\n") if line.strip()]

            result = []
            for cid in chosen_ids:
                # Fuzzy match against tool IDs
                for t in candidates:
                    if t["id"].lower() == cid or t["id"].lower() in cid:
                        if t not in result:
                            result.append(t)
                            break
            return result[:top_k]
        except Exception:
            return self._rule_select(task, top_k, category_filter)

    def get_always_loaded_tools(self) -> list[dict]:
        """Return tools that should always be available."""
        return [t for t in self._tools if t.get("id") in ALWAYS_LOADED_TOOLS]

    def get_tool_by_id(self, tool_id: str) -> dict | None:
        """Look up a specific tool by ID."""
        return self._by_id.get(tool_id)

    def get_tools_by_category(self, category: str) -> list[dict]:
        """Return all tools in a category."""
        return self._by_category.get(category, [])

    def get_code_template(self, tool_id: str) -> str:
        """Return the code template for a tool."""
        tool = self._by_id.get(tool_id, {})
        return tool.get("code_template", "")

    def list_categories(self) -> list[str]:
        """Return all available tool categories."""
        return sorted(self._by_category.keys())

    @property
    def total_tools(self) -> int:
        return len(self._tools)

    # ── Data-feature-driven matching (Task 3.3, Phase 3 DataScoutAgent core) ──

    TOPOLOGY_FIT_WEIGHT = 3.0
    SCALE_FIT_WEIGHT = 2.0
    SPARSITY_FIT_WEIGHT = 1.0
    PLATFORM_FIT_WEIGHT = 1.0

    # Pilot-derived priors are intentionally small and only used to break the
    # "global checkpoint" bias on large, platform-specific datasets. They are
    # not paper claims; they are a lightweight prior based on this repo's
    # representative SDMBench pilot outcomes and should be read as a ranking
    # hint, not a hard rule.
    _PILOT_PLATFORM_PRIOR = {
        "visium": {
            "stagate": 0.9,
            "banksy": 0.8,
            "sedr": 0.6,
            "const": 0.5,
            "ccst": 0.3,
            "novae": -0.2,
        },
        "stereo_seq": {
            "bass": 1.0,
            "stagate": 0.7,
            "deepst": 0.6,
            "spaceflow": 0.5,
            "sedr": 0.4,
            "graphst": 0.3,
            "novae": -0.5,
        },
        "slide_seq": {
            "bass": 1.0,
            "ccst": 0.7,
            "spaceflow": 0.6,
            "deepst": 0.5,
            "stagate": 0.4,
            "sedr": 0.3,
            "banksy": -0.4,
            "novae": -0.2,
        },
        "merfish": {
            "bass": 1.2,
            "spaceflow": 0.8,
            "deepst": 0.6,
            "ccst": 0.4,
            "sedr": 0.3,
            "banksy": -0.4,
            "novae": -0.3,
        },
        "starmap": {
            "banksy": 1.2,
            "graphst": 1.0,
            "stagate": 0.4,
            "ccst": 0.2,
            "bass": 0.1,
            "deepst": 0.1,
            "novae": -0.4,
        },
    }

    _FIT_SCORE_MAP = {
        "strong": 1.0,
        "moderate": 0.6,
        "weak": 0.2,
        "poor": 0.0,
    }

    _CONFIDENCE_PENALTY = {
        "verified": 0.0,
        "paper_only": -1.0,
        "estimated": -2.0,
    }

    def _passes_hard_requirements(
        self, tool: dict, profile_dict: dict
    ) -> tuple[bool, list[str]]:
        """Check if a tool's hard_requirements are satisfied by the data profile."""
        fm = tool.get("data_feature_match")
        if not fm:
            return True, [
                f"[{tool.get('id')}] no data_feature_match — included with neutral confidence"
            ]

        hard = fm.get("hard_requirements", {})
        reasons = []

        min_spots = hard.get("min_spots")
        if min_spots is not None and profile_dict["n_obs"] < min_spots:
            reasons.append(
                f"n_obs={profile_dict['n_obs']} < min_spots={min_spots}"
            )
        max_spots = hard.get("max_spots")
        if max_spots is not None and profile_dict["n_obs"] > max_spots:
            reasons.append(
                f"n_obs={profile_dict['n_obs']} > max_spots={max_spots}"
            )
        if hard.get("requires_he_image") and not profile_dict.get("has_he_image"):
            reasons.append("requires H&E image (not available)")
        if hard.get("requires_reference_scrna") and not profile_dict.get("has_reference_scrna"):
            reasons.append("requires scRNA reference (not available)")

        return (len(reasons) == 0), reasons

    def _score_tool(
        self,
        tool: dict,
        profile_dict: dict,
        topology: str,
    ) -> tuple[float, list[str], list[str]]:
        """Compute soft score for a tool that passed hard requirements."""
        fm = tool.get("data_feature_match", {})
        rationale: list[str] = []
        warnings: list[str] = []
        score = 0.0

        topology_fit = fm.get("topology_fit", {})
        topo_level = topology_fit.get(topology, "moderate")
        topo_score = self._FIT_SCORE_MAP.get(topo_level, 0.5)
        contribution = topo_score * self.TOPOLOGY_FIT_WEIGHT
        score += contribution
        rationale.append(
            f"topology={topology} fit={topo_level} -> +{contribution:.2f}"
        )

        scale_fit = fm.get("scale_fit", {})
        scale_bin = profile_dict.get("scale_bin", "medium")
        scale_level = scale_fit.get(scale_bin, "moderate")
        scale_score = self._FIT_SCORE_MAP.get(scale_level, 0.5)
        contribution = scale_score * self.SCALE_FIT_WEIGHT
        score += contribution
        rationale.append(
            f"scale={scale_bin} fit={scale_level} -> +{contribution:.2f}"
        )

        tool_tolerance = fm.get("sparsity_tolerance", "medium")
        profile_sparsity = profile_dict.get("sparsity_bin", "medium")
        ord_map = {"low": 0, "medium": 1, "high": 2}
        profile_level = ord_map.get(profile_sparsity, 1)
        tool_level = ord_map.get(tool_tolerance, 1)
        if tool_level >= profile_level:
            sparsity_score = 1.0
            note = "OK"
        elif tool_level == profile_level - 1:
            sparsity_score = 0.5
            note = "partial (tool tolerance one level below data)"
            warnings.append(
                f"sparsity: tool tolerates={tool_tolerance} but data is {profile_sparsity}"
            )
        else:
            sparsity_score = 0.0
            note = "mismatch"
            warnings.append(
                f"sparsity: tool tolerates={tool_tolerance} vs data {profile_sparsity}"
            )
        contribution = sparsity_score * self.SPARSITY_FIT_WEIGHT
        score += contribution
        rationale.append(
            f"sparsity data={profile_sparsity} tool={tool_tolerance} ({note}) -> +{contribution:.2f}"
        )

        platforms = fm.get("platform_compatibility", [])
        profile_platform = canonical_platform(profile_dict.get("platform_guess", "unknown"))
        if profile_platform == "unknown":
            platform_score = 0.5
            note = "unknown platform, neutral"
        elif profile_platform in platforms:
            platform_score = 1.0
            note = f"{profile_platform} in supported list"
        else:
            # Platform compatibility is advisory, not a hard gate.
            # Cross-platform tools can still be strong on a new platform,
            # so we apply a soft penalty instead of suppressing them.
            platform_score = 0.6 if platforms else 0.5
            note = f"{profile_platform} NOT in {platforms} (soft match)"
            warnings.append(
                f"platform: data is {profile_platform}, tool supports {platforms}"
            )
        contribution = platform_score * self.PLATFORM_FIT_WEIGHT
        score += contribution
        rationale.append(
            f"platform data={profile_platform} ({note}) -> +{contribution:.2f}"
        )

        confidence = fm.get("metadata_confidence", "estimated")
        penalty = self._CONFIDENCE_PENALTY.get(confidence, -2.0)
        if penalty != 0:
            rationale.append(
                f"metadata_confidence={confidence} -> {penalty:+.2f}"
            )
        score += penalty

        pilot_prior = self._PILOT_PLATFORM_PRIOR.get(profile_platform, {}).get(
            str(tool.get("id", "")).lower(),
            0.0,
        )
        if pilot_prior:
            score += pilot_prior
            rationale.append(
                f"pilot_prior[{profile_platform}]={pilot_prior:+.2f}"
            )

        if fm.get("hard_requirements", {}).get("requires_gpu"):
            warnings.append("requires GPU (runtime not checked by matcher)")

        return score, rationale, warnings

    def match_by_data_features(
        self,
        profile,
        topology: str,
        category: str,
        top_k: int = 3,
    ) -> list:
        """Data-feature-driven tool matching for DataScoutAgent (Task 3.3 core).

        Pipeline:
        1. Filter tools by category
        2. Apply hard requirements (n_obs range, HE/scRNA/etc.)
        3. Score survivors by topology_fit + scale_fit + sparsity + platform
        4. Apply metadata_confidence penalty
        5. Return top-k ToolMatch objects sorted by score descending
        """
        from spatial_explorer.tool_registry.tool_match import ToolMatch

        if hasattr(profile, "to_dict"):
            profile_dict = profile.to_dict()
        elif isinstance(profile, dict):
            profile_dict = profile
        else:
            raise TypeError(
                f"profile must be DataProfile or dict, got {type(profile).__name__}"
            )

        candidates = [t for t in self._tools if t.get("category") == category]
        if not candidates:
            return []

        matches: list[ToolMatch] = []
        for tool in candidates:
            passes, disqualify_reasons = self._passes_hard_requirements(tool, profile_dict)
            if not passes:
                continue

            score, rationale, warnings = self._score_tool(tool, profile_dict, topology)

            for msg in disqualify_reasons:
                if "no data_feature_match" in msg:
                    warnings.append(msg)

            matches.append(ToolMatch(
                tool_id=tool.get("id", "?"),
                tool_name=tool.get("name", tool.get("id", "?")),
                category=category,
                score=score,
                rationale=rationale,
                warnings=warnings,
                tool=tool,
            ))

        # Apply tie-breaker (D13 resolution): when scores are equal, prefer
        # tools with (1) higher published DLPFC_ARI benchmark, then
        # (2) higher metadata_confidence, then (3) alphabetical tool_id.
        # This produces stable ranking across runs and matches published
        # benchmarks when available.
        matches.sort(key=lambda m: (
            -m.score,                                                      # primary: high score first
            -self._tie_breaker_benchmark(m.tool, topology=topology),       # secondary: topology-matched benchmark
            self._tie_breaker_confidence_order(m.tool),                    # tertiary: verified=0 first
            m.tool_id,                                                     # quaternary: alphabetical
        ))
        return matches[:top_k]

    # Tie-breaker helpers (D13 resolution, added in Task 3.4-a)

    # Ordering for metadata_confidence: lower = preferred (sorts first ascending)
    _CONFIDENCE_SORT_ORDER = {
        "verified": 0,
        "paper_only": 1,
        "estimated": 2,
    }

    # Topology → ordered list of benchmark keys to consult. First match wins.
    # '_observed' keys are checked before 'published' for within-project
    # ground truth preference.
    _TOPOLOGY_TO_BENCHMARK_KEYS = {
        "discrete_patches": [
            "mouse_brain_ARI_observed",
            "mouse_brain_ARI",
        ],
        "layered": [
            "DLPFC_ARI_observed",
            "DLPFC_151673_ARI",
            "DLPFC_ARI",
        ],
        "continuous_gradient": [
            "DLPFC_ARI_observed",
            "DLPFC_151673_ARI",
            "DLPFC_ARI",
        ],
        "mixed": [
            # mixed has no dedicated benchmark — fall through to max(all)
        ],
    }

    def _tie_breaker_benchmark(
        self, tool: dict, topology: str | None = None
    ) -> float:
        """Extract a topology-matched benchmark value for tie-breaking.

        If topology matches a specific benchmark key (e.g., layered -> DLPFC_ARI),
        returns that benchmark's value. If no match or no topology provided,
        falls back to max of ALL benchmark values (legacy behavior).

        Args:
            tool: Tool dict from tools.json.
            topology: Current topology label (from TopologyClassifier). If
                provided, filters benchmarks to relevant keys.

        Returns:
            Benchmark value (0.0 if missing).
        """
        if not tool:
            return 0.0
        fm = tool.get("data_feature_match", {})
        gtb = fm.get("ground_truth_benchmark", {})
        if not gtb:
            return 0.0

        # If topology provided and has specific benchmark keys, use them in order
        if topology and topology in self._TOPOLOGY_TO_BENCHMARK_KEYS:
            preferred_keys = self._TOPOLOGY_TO_BENCHMARK_KEYS[topology]
            if preferred_keys:
                for key in preferred_keys:
                    val = gtb.get(key)
                    if isinstance(val, (int, float)):
                        return float(val)
                # Topology has specific keys but none present → return 0
                # (fallback would pick an unrelated benchmark, which is wrong)
                return 0.0
            # Empty preferred_keys (e.g., mixed) → fall through to max-of-all below

        # Fallback: no topology or topology has no specific keys (e.g., mixed)
        # → take max of all available numeric benchmarks
        values = [v for v in gtb.values() if isinstance(v, (int, float))]
        return max(values) if values else 0.0

    def _tie_breaker_confidence_order(self, tool: dict) -> int:
        """Return sort key for confidence. Lower = preferred.

        Used as tertiary sort key in match_by_data_features.
        """
        if not tool:
            return 99
        fm = tool.get("data_feature_match", {})
        confidence = fm.get("metadata_confidence", "estimated")
        return self._CONFIDENCE_SORT_ORDER.get(confidence, 99)
