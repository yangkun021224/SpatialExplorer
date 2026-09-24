"""Regression tests for vendored Jupyter cell execution."""
from __future__ import annotations

import queue

import nbformat as nbf

from cellvoyager.execution.legacy import IdeaExecutor


class _TimeoutOnlyKernelClient:
    def execute(self, code):
        return "msg-1"

    def get_iopub_msg(self, timeout=300):
        raise queue.Empty()


def test_run_last_cell_reports_timeout_as_failure(monkeypatch):
    """No IOPub message before the cell completes must not mean success.

    Large spatial tools can run for minutes without printing. The old
    executor broke out of the IOPub loop on timeout and returned success
    when no error output was present, causing downstream safety-net cells
    to persist an unchanged AnnData cache.
    """
    monkeypatch.setenv("SE_KERNEL_CELL_TIMEOUT_SEC", "1")
    monkeypatch.setenv("SE_KERNEL_IOPUB_TIMEOUT_SEC", "0")

    executor = IdeaExecutor.__new__(IdeaExecutor)
    executor.kernel_client = _TimeoutOnlyKernelClient()

    nb = nbf.v4.new_notebook()
    nb.cells.append(nbf.v4.new_code_cell("while True:\n    pass"))

    success, error_msg, out_nb = executor.run_last_cell(nb)

    assert success is False
    assert "timed out" in error_msg.lower()
    assert out_nb.cells[0].outputs
    assert out_nb.cells[0].outputs[0].output_type == "error"


def test_setup_cell_defines_adata_path_aliases(tmp_path):
    """Direct generated code and safety-net persistence rely on path aliases."""
    p = tmp_path / "adata_cache.h5ad"
    executor = IdeaExecutor.__new__(IdeaExecutor)
    executor.output_dir = str(tmp_path)
    executor.h5ad_path = str(p)
    executor.prompt_dir = str(tmp_path)
    nb = executor.create_initial_notebook("test")
    setup = "".join(nb.cells[1].source)

    assert "ADATA_PATH" in setup
    assert "output_h5ad_path" in setup


class _DeadKernelManager:
    def is_alive(self):
        return False


def test_run_last_cell_stops_waiting_when_the_kernel_died(monkeypatch):
    """A kernel killed mid-cell (memory guard or OOM) never reports idle; the executor must not
    wait out the whole cell timeout (default 2 h) for it."""
    monkeypatch.setenv("SE_KERNEL_CELL_TIMEOUT_SEC", "3600")
    monkeypatch.setenv("SE_KERNEL_IOPUB_TIMEOUT_SEC", "0")

    executor = IdeaExecutor.__new__(IdeaExecutor)
    executor.kernel_client = _TimeoutOnlyKernelClient()
    executor.kernel_manager = _DeadKernelManager()

    nb = nbf.v4.new_notebook()
    nb.cells.append(nbf.v4.new_code_cell("x = 1"))

    success, error_msg, _ = executor.run_last_cell(nb)

    assert success is False
    assert error_msg.startswith("KernelDied")
