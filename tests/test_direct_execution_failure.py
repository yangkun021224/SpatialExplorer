"""Direct execution failure semantics."""
from __future__ import annotations

import nbformat as nbf
import pytest

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agents.planner_agent import AnalysisStep


class _HypGen:
    adata_summary = "synthetic test dataset"


class _FailingGeneratedCodeExecutor:
    output_dir = "/tmp/spatial-explorer-test"
    h5ad_path = "/tmp/spatial-explorer-test/data/adata_cache.h5ad"
    max_fix_attempts = 0

    def __init__(self):
        self.calls = 0
        self.stopped = False

    def start_persistent_kernel(self):
        return True

    def stop_persistent_kernel(self):
        self.stopped = True

    def create_initial_notebook(self, hypothesis):
        nb = nbf.v4.new_notebook()
        nb.cells.append(nbf.v4.new_code_cell("# setup"))
        return nb

    def run_last_cell(self, nb):
        self.calls += 1
        if self.calls in (1, 2):
            return True, None, nb
        if self.calls == 3:
            return False, "TimeoutError: generated cell timed out", nb
        raise AssertionError("execute_step_direct continued after failed main cell")

    def fix_code(self, code, error_msg):
        raise AssertionError("max_fix_attempts=0 should skip fix_code")

    def cleanup_notebook_outputs(self, nb):
        return nb


class _ShouldNotStartExecutor:
    output_dir = "/tmp/spatial-explorer-test"
    h5ad_path = "/tmp/spatial-explorer-test/data/adata_cache.h5ad"
    max_fix_attempts = 0

    def start_persistent_kernel(self):
        raise AssertionError("empty generated code must fail before kernel start")

    def stop_persistent_kernel(self):
        raise AssertionError("kernel was never started")


class _EmptySyntaxRepairExecutor(_ShouldNotStartExecutor):
    max_fix_attempts = 1

    def fix_code(self, code, error_msg):
        return "   \n"


class _RetryEmptySyntaxRepairExecutor:
    max_fix_attempts = 2

    def __init__(self):
        self.calls = 0

    def fix_code(self, code, error_msg):
        self.calls += 1
        if self.calls == 1:
            return "   \n"
        return "print('repaired')\n"


class _RuntimeFixRejectsNoopExecutor:
    output_dir = "/tmp/spatial-explorer-test"
    h5ad_path = "/tmp/spatial-explorer-test/data/adata_cache.h5ad"
    max_fix_attempts = 2

    def __init__(self):
        self.run_calls = 0
        self.fix_calls = 0
        self.stopped = False

    def start_persistent_kernel(self):
        return True

    def stop_persistent_kernel(self):
        self.stopped = True

    def create_initial_notebook(self, hypothesis):
        nb = nbf.v4.new_notebook()
        nb.cells.append(nbf.v4.new_code_cell("# setup"))
        return nb

    def run_last_cell(self, nb):
        self.run_calls += 1
        src = nb.cells[-1].source
        if self.run_calls in (1, 2):
            return True, None, nb
        if src.strip().startswith("# No code"):
            raise AssertionError("comment-only fix must not be executed")
        if "raise RuntimeError" in src:
            return False, "RuntimeError: boom", nb
        return True, None, nb

    def fix_code(self, code, error_msg):
        self.fix_calls += 1
        if self.fix_calls == 1:
            return "# No code to fix - please provide the actual Python code\n"
        return "print('fixed')\n"

    def cleanup_notebook_outputs(self, nb):
        return nb


class _CaptureNoStartExecutor(_ShouldNotStartExecutor):
    pass


def test_execute_step_direct_raises_and_skips_persist_after_main_cell_failure(
    monkeypatch,
):
    """A failed generated cell must stop the step before safeguard/persist."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call", lambda *a, **k: "print('running')")

    executor = _FailingGeneratedCodeExecutor()
    agent = AnalystAgent.__new__(AnalystAgent)
    agent.hypothesis_generator = _HypGen()
    agent.executor = executor
    agent.tool_selector = None
    agent._last_analysis = None

    step = AnalysisStep(
        scale_name="Spatial Domain Detection",
        scale_goal="Detect spatial domains.",
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy"],
    )

    with pytest.raises(RuntimeError, match="generated cell timed out"):
        agent.execute_step_direct(step, past_analyses="")

    assert executor.calls == 3
    assert executor.stopped is True


def test_execute_step_direct_rejects_empty_generated_code(monkeypatch):
    """Empty LLM output should not be treated as a successful no-op step."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call", lambda *a, **k: "   \n")

    agent = AnalystAgent.__new__(AnalystAgent)
    agent.hypothesis_generator = _HypGen()
    agent.executor = _ShouldNotStartExecutor()
    agent.tool_selector = None
    agent._last_analysis = None

    step = AnalysisStep(
        scale_name="Spatial Domain Detection",
        scale_goal="Detect spatial domains.",
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy"],
    )

    with pytest.raises(RuntimeError, match="empty code"):
        agent.execute_step_direct(step, past_analyses="")


def test_syntax_prefix_retries_empty_fix_output():
    """An empty syntax-fix response is not a successful Python repair."""
    agent = AnalystAgent.__new__(AnalystAgent)
    executor = _RetryEmptySyntaxRepairExecutor()

    repaired = agent._repair_syntax_before_kernel(executor, "for x in:\n")

    assert repaired == "print('repaired')"
    assert executor.calls == 2


def test_runtime_fix_loop_rejects_comment_only_fix(monkeypatch):
    """Kernel runtime fix loop must not execute comment-only no-op fixes."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(
        llm_utils, "llm_call", lambda *a, **k: "raise RuntimeError('boom')\n"
    )

    executor = _RuntimeFixRejectsNoopExecutor()
    agent = AnalystAgent.__new__(AnalystAgent)
    agent.hypothesis_generator = _HypGen()
    agent.executor = executor
    agent.tool_selector = None
    agent._last_analysis = None

    step = AnalysisStep(
        scale_name="Spatial Domain Detection",
        scale_goal="Detect spatial domains.",
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy"],
    )

    agent.execute_step_direct(step, past_analyses="")

    assert executor.fix_calls == 2
    assert executor.stopped is True


def test_execute_step_direct_uses_configurable_codegen_token_budget(
    monkeypatch,
):
    """Multi-tool SDD code exceeds 4k tokens; budget must be configurable."""
    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_llm(messages, max_tokens=4000, temperature=0):
        captured["max_tokens"] = max_tokens
        return "   \n"

    monkeypatch.setattr(llm_utils, "llm_call", fake_llm)
    monkeypatch.setenv("SE_DIRECT_CODE_MAX_TOKENS", "9000")

    agent = AnalystAgent.__new__(AnalystAgent)
    agent.hypothesis_generator = _HypGen()
    agent.executor = _CaptureNoStartExecutor()
    agent.tool_selector = None
    agent._last_analysis = None

    step = AnalysisStep(
        scale_name="Spatial Domain Detection",
        scale_goal="Detect spatial domains.",
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy"],
    )

    with pytest.raises(RuntimeError, match="empty code"):
        agent.execute_step_direct(step, past_analyses="")

    assert captured["max_tokens"] == 9000


def test_execute_step_direct_rejects_empty_code_after_syntax_repair(monkeypatch):
    """Syntax pre-fix must not turn invalid code into an empty fake success."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setattr(llm_utils, "llm_call", lambda *a, **k: "for x in:\n")

    agent = AnalystAgent.__new__(AnalystAgent)
    agent.hypothesis_generator = _HypGen()
    agent.executor = _EmptySyntaxRepairExecutor()
    agent.tool_selector = None
    agent._last_analysis = None

    step = AnalysisStep(
        scale_name="Spatial Domain Detection",
        scale_goal="Detect spatial domains.",
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy"],
    )

    with pytest.raises(RuntimeError, match="empty code"):
        agent.execute_step_direct(step, past_analyses="")
