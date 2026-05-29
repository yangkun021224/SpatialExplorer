"""
SpatialAnalysisAgent: CellVoyager 的空间转录组扩展。

继承 AnalysisAgentV2，覆盖：
1. prompt_dir → 指向 src/spatial_explorer/prompts/
2. AVAILABLE_PACKAGES → 追加 squidpy, spatial_explorer
3. coding_guidelines → 用扩展的包列表重新渲染
4. self.client → litellm-backed wrapper（解决 autodl.art proxy + json_object 问题）
"""
from __future__ import annotations

import os
import sys

# 确保 vendored CellVoyager 可 import
_project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_vendored_root = os.path.join(_project_root, "vendored")
if os.path.isdir(_vendored_root) and _vendored_root not in sys.path:
    sys.path.insert(0, _vendored_root)

from cellvoyager.agent import AnalysisAgentV2

SPATIAL_PACKAGES = (
    "scanpy, anndata, matplotlib, numpy, seaborn, pandas, scipy, "
    "squidpy, spatial_explorer"
)


# ---------------------------------------------------------------------------
# litellm-backed drop-in replacement for openai.OpenAI client
# ---------------------------------------------------------------------------
def _strip_code_fences(text: str) -> str:
    """Remove ```json / ``` markdown fences from LLM response.

    Claude often wraps JSON in ```json ... ``` even when told to output raw JSON.
    legacy.py:153 does json.loads(result) which needs raw JSON.
    """
    import re
    if text is None:
        return text
    stripped = re.sub(r"^```(?:json)?\s*\n?", "", text.strip())
    stripped = re.sub(r"\n?```\s*$", "", stripped)
    return stripped.strip()


def _extract_json_from_response(text: str) -> str:
    """Extract JSON object from LLM response text.

    When response_format is not enforced, Claude may wrap JSON in explanation text.
    This function finds and extracts the JSON object from the response.
    Strategies:
    1. If text starts with '{', it's already JSON
    2. Extract from ```json ... ``` code blocks
    3. Find the first '{' ... last '}' span
    """
    import re
    import json
    if text is None:
        return text
    text = text.strip()
    if not text:
        return text

    # Strategy 1: already raw JSON
    if text.startswith("{"):
        return text

    # Strategy 2: extract from code blocks
    m = re.search(r"```(?:json)?\s*\n(\{.*?\})\s*\n?```", text, re.DOTALL)
    if m:
        candidate = m.group(1).strip()
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            pass

    # Strategy 3: find outermost { ... }
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidate = text[first_brace:last_brace + 1]
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            pass

    # Fallback: return original text (will fail at json.loads but that's expected)
    return text


class _LiteLLMCompletions:
    """Mimics openai.OpenAI().chat.completions with litellm backend."""

    def create(self, **kwargs):
        import litellm
        litellm.drop_params = True

        # Intercept hardcoded model="gpt-4o" (legacy.py:350 VLM branch)
        # Replace with the configured Anthropic model
        model = kwargs.get("model", "")
        if model in ("gpt-4o", "gpt-4o-mini", "gpt-4"):
            kwargs["model"] = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

        # Track whether caller expected JSON output
        expects_json = "response_format" in kwargs
        # litellm.drop_params will strip response_format for Anthropic models

        # Route through the shared retry wrapper so VLM / legacy callers
        # absorb 5xx / connection errors instead of bubbling them up as
        # step failures (which would trigger fix-step substitution).
        from spatial_explorer.agents.llm_utils import _completion_with_retry
        resp = _completion_with_retry(**kwargs)

        # Post-process response content
        raw = resp.choices[0].message.content if resp.choices else None
        if raw is not None:
            if expects_json:
                # Caller expected JSON (response_format was set) — extract JSON
                # Claude without response_format enforcement wraps JSON in explanation
                cleaned = _extract_json_from_response(raw)
            else:
                # Regular text response — just strip code fences
                cleaned = _strip_code_fences(raw)
            resp.choices[0].message.content = cleaned

        return resp


class _LiteLLMChat:
    def __init__(self):
        self.completions = _LiteLLMCompletions()


class LiteLLMOpenAIClient:
    """Drop-in replacement for openai.OpenAI that routes through litellm.

    Usage:
        client = LiteLLMOpenAIClient()
        response = client.chat.completions.create(model=..., messages=...)
        text = response.choices[0].message.content
    """

    def __init__(self, **kwargs):
        # kwargs (api_key, base_url, etc.) are ignored — litellm reads env vars:
        # ANTHROPIC_API_KEY, ANTHROPIC_BASE_URL (already set by .env.local)
        self.chat = _LiteLLMChat()


# ---------------------------------------------------------------------------


class SpatialAnalysisAgent(AnalysisAgentV2):
    """假设驱动的空间转录组自主探索 Agent。

    与 AnalysisAgentV2 的区别：
    - 使用空间适配版 prompt 文件（含 SpatialToolkit 调用指南）
    - AVAILABLE_PACKAGES 包含 squidpy 和 spatial_explorer
    - setup cell 预导入 SpatialToolkit
    - self.client 使用 litellm 路由（解决 autodl.art proxy 和 json_object 兼容性问题）
    """

    def __init__(self, **kwargs):
        # 默认使用我们的空间适配 prompt 目录
        spatial_prompts = os.path.join(os.path.dirname(__file__), "prompts")
        kwargs.setdefault("prompt_dir", spatial_prompts)
        super().__init__(**kwargs)

        # super().__init__() 用原始 AVAILABLE_PACKAGES 渲染了 coding_guidelines，
        # 需要用扩展版重新渲染
        self._patch_available_packages()

        # 替换 OpenAI client 为 litellm-backed wrapper
        # 解决两个问题：
        # 1. openai.OpenAI(api_key=...) 没有 base_url，默认指向 api.openai.com
        # 2. response_format={"type":"json_object"} 在 Claude proxy 上返回 None
        self._patch_client()

        # Integrated agent system (Phase 11)
        self._init_integrated_agents()

    def _init_integrated_agents(self):
        """Initialize the integrated SkillManager + ToolSelector + multi-agent system."""
        try:
            from spatial_explorer.skills import SkillManager
            from spatial_explorer.tool_registry.tool_selector import ToolSelector
            from spatial_explorer.agents import (
                PlannerAgent, AnalystAgent, InterpreterAgent,
                KnowledgeValidator, Orchestrator,
            )

            self.skill_manager = SkillManager()
            self.tool_selector = ToolSelector()

            spatial_planner = getattr(self, "spatial_planner", None)
            self.planner_agent = PlannerAgent(
                self.skill_manager, self.tool_selector, spatial_planner
            )
            self.analyst_agent = AnalystAgent(
                self.hypothesis_generator, self.executor, self.tool_selector
            )
            self.interpreter_agent = InterpreterAgent()
            self.knowledge_validator = KnowledgeValidator()
            self.orchestrator = Orchestrator(
                planner=self.planner_agent,
                analyst=self.analyst_agent,
                interpreter=self.interpreter_agent,
                validator=self.knowledge_validator,
            )
        except Exception as e:
            # Non-fatal: agent works without integrated system
            print(f"Note: Integrated agent system not loaded: {e}")
            self.orchestrator = None

    def _patch_client(self):
        """Replace self.client and executor.client with litellm-backed wrapper."""
        litellm_client = LiteLLMOpenAIClient()
        self.client = litellm_client
        if hasattr(self, "executor"):
            self.executor.client = litellm_client

    def _patch_available_packages(self):
        """用扩展的包列表重新渲染 coding_guidelines 并同步到子模块。"""
        coding_guidelines_template = open(
            os.path.join(self.prompt_dir, "coding_guidelines.txt"),
            encoding="utf-8",
        ).read()

        self.coding_guidelines = coding_guidelines_template.format(
            name=self.analysis_name,
            adata_path=self.h5ad_path,
            available_packages=SPATIAL_PACKAGES,
            analyses_overview=self._analyses_overview,
        )

        # 同步到 hypothesis_generator
        if hasattr(self, "hypothesis_generator"):
            self.hypothesis_generator.coding_guidelines = self.coding_guidelines

        # 同步到 executor
        if hasattr(self, "executor"):
            self.executor.coding_guidelines = self.coding_guidelines
