from __future__ import annotations

from pathlib import Path


DIRECT_TEMPLATE_RUNNERS = [
    Path("scripts/run_agent_function_cci_contract.py"),
    Path("scripts/run_agent_function_cell_type_contract.py"),
    Path("scripts/run_agent_function_deconvolution_contract.py"),
    Path("scripts/run_agent_function_grn_contract.py"),
    Path("scripts/run_agent_function_pathway_contract.py"),
    Path("scripts/run_agent_function_qc_contract.py"),
    Path("scripts/run_agent_function_svg_contract.py"),
]


def test_direct_template_runners_record_executed_code_for_audit():
    for path in DIRECT_TEMPLATE_RUNNERS:
        source = path.read_text(encoding="utf-8")
        assert "from spatial_explorer.agent_runtime.runner_audit import record_executed_code" in source, path
        assert "record_executed_code(" in source, path
        assert "**code_audit" in source, path
