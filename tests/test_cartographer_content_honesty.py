"""F2 content hardening: predicted-figure PROMPTS must not invite the image model
to fabricate biology that the pipeline did not compute (cell-type identities,
ligand-receptor pairs, directional signalling, pathway activity)."""

from spatial_explorer.agent_runtime.core8_visualization import (
    DEFAULT_VIEWS,
    build_overview_prompt,
    build_focused_prompt,
    _NO_FABRICATION_CLAUSE,
)

_VIEWS = {v.key: v for v in DEFAULT_VIEWS}
_FINDINGS = {"n_domains": 7, "genes": [f"GENE{i}" for i in range(12)],
             "comm": ["D1-D2", "D2-D3"], "pathways": ["HALLMARK_X"]}
_REPORT = {"dataset_name": "demo", "platform_guess": "visium",
           "functions": [{"function": "spatial_domain_detection"},
                         {"function": "spatial_variable_genes"}]}


def test_domain_identity_uses_markers_not_celltypes():
    focus = _VIEWS["domain_identity"].focus(_FINDINGS, 7)
    assert "GENE0" in focus  # labelled by measured marker genes
    assert "do NOT assign cell-type" in focus
    # the old fabrication wording is gone
    assert "most likely represents" not in focus


def test_communication_forbids_invented_lr():
    focus = _VIEWS["communication"].focus(_FINDINGS, 7)
    assert "do NOT invent ligand-receptor" in focus


def test_focused_prompt_has_no_fabrication_clause():
    p = build_focused_prompt(_REPORT, _FINDINGS, _VIEWS["domain_identity"])
    assert _NO_FABRICATION_CLAUSE.strip() in p


def test_overview_prompt_has_no_fabrication_clause():
    p = build_overview_prompt(_REPORT, _FINDINGS)
    assert _NO_FABRICATION_CLAUSE.strip() in p
    assert "Do NOT invent" in p
