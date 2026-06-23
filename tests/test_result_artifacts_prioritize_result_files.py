"""TDD — R2-A: the interpreter's result-file excerpt must prioritise RESULT files.

Run-2 bug (code-verified across dlpfc/ipmn/seqfish/mosta/hypo CCI): the CCI engine produced
real interactions (cci_result.v1.json with 50 LR pairs), but the interpreter prose said
"insufficient output — result files not included". Root cause: orchestrator._result_artifacts_excerpt
reads only the first max_files=3 csv/json paths mentioned in the step findings, and the CCI step
names its input/intermediate files (derived expression CSV, coords, proportions) BEFORE the
result JSON, so cci_result.v1.json gets crowded out of the 3 slots. Fix: order the discovered
paths so RESULT files (name contains 'result') are read first, then fill remaining slots.
"""
from pathlib import Path

from spatial_explorer.agents.orchestrator import _result_artifacts_excerpt


def test_result_file_survives_cut_when_mentioned_after_inputs(tmp_path: Path):
    for name in ("derived_expression.csv", "spacci_coords.csv", "spacci_proportions.csv"):
        (tmp_path / name).write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    result = tmp_path / "cci_result.v1.json"
    result.write_text(
        '{"tool":"spacci_global_pvalue","n_candidate_interactions":50,'
        '"top_interactions":[{"ligand":"TGFB1","receptor":"TGFBR1"}]}',
        encoding="utf-8",
    )
    # findings mention the 3 inputs FIRST, the result file LAST (the real CCI ordering)
    findings = (
        f"derived {tmp_path/'derived_expression.csv'} ; coords {tmp_path/'spacci_coords.csv'} ; "
        f"props {tmp_path/'spacci_proportions.csv'} ; result {result}"
    )
    excerpt = _result_artifacts_excerpt(findings, max_files=3)
    # the RESULT file must be present despite being mentioned 4th (result files prioritised)
    assert "cci_result.v1.json" in excerpt
    assert "n_candidate_interactions" in excerpt


def test_backward_compatible_when_no_result_files(tmp_path: Path):
    a = tmp_path / "spatial_variable_genes.csv"
    a.write_text("gene,score\nGENE1,9\nGENE2,8\n", encoding="utf-8")
    excerpt = _result_artifacts_excerpt(f"svg {a}", max_files=3)
    assert "spatial_variable_genes.csv" in excerpt and "GENE1" in excerpt
