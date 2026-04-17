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

        # Otherwise, supplement with LLM-selected tools
        print(
            f"  [ToolSelector/hybrid] rule mode yielded {len(rule_hits)} hit(s), "
            f"< {self.HYBRID_MIN_RULE_HITS}; falling back to LLM selection"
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
                max_tokens=200,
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
