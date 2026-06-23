"""TDD — systemic double-truncation root cause (OPT-8②/OPT-9/OPT-13 + cell_type).

Bug (Run-1 §★①): the orchestrator appended the result-file excerpt to
``findings[-2000:]`` and then ``interpret_results`` kept only ``[:2000]`` (head),
so whenever stdout already filled the 2000-char budget the appended result-file
contents were sliced off — the pathway/QC/deconv/cell_type interpreters never saw
the real numbers (e.g. the #1 ORA hit OXIDATIVE_PHOSPHORYLATION adjP=1.12e-18).

Fix: result-file artifacts are a SEPARATE, un-truncated prompt section, independent
of the stdout ``[:2000]`` budget.
"""
from spatial_explorer.agents.interpreter_agent import _build_interpretation_prompt


def test_result_artifacts_survive_when_stdout_fills_the_budget():
    # stdout tail alone exceeds the 2000-char stdout budget
    long_stdout = "STDOUT_PADDING " * 200  # ~2800 chars
    # the #1 pathway hit that the bug was dropping (real OPT-8② case)
    artifacts = "HALLMARK_OXIDATIVE_PHOSPHORYLATION\tAdjusted P-value\t1.12e-18"
    prompt = _build_interpretation_prompt(
        long_stdout, "pathway_enrichment", result_artifacts=artifacts
    )
    assert "OXIDATIVE_PHOSPHORYLATION" in prompt, "result-file artifact was truncated away (the bug)"
    assert "1.12e-18" in prompt


def test_stdout_is_still_included_and_capped():
    prompt = _build_interpretation_prompt("PRINTED_NUMBER=42 " + "z" * 5000, "qc")
    assert "PRINTED_NUMBER=42" in prompt  # head of stdout kept
    assert prompt.count("z") < 5000  # stdout still bounded, not dumped whole


def test_artifacts_surface_even_when_stdout_empty():
    # QC case: the JSON path / n_predicted_doublets lives in the result file, not stdout
    prompt = _build_interpretation_prompt(
        "", "quality_control", result_artifacts="n_predicted_doublets=24 max_doublet_score=0.835"
    )
    assert "n_predicted_doublets=24" in prompt
