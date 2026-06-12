from scripts.run_qc_contract_trial import _normalize_tool_name, _tool_choices


def test_run_qc_contract_trial_normalizes_qc_tool_aliases():
    assert _normalize_tool_name("Scrublet") == "scrublet"
    assert _normalize_tool_name("SoupX") == "soupx"
    assert _normalize_tool_name("soup-x") == "soupx"
    assert _normalize_tool_name("CellBender") == "cellbender"
    assert _normalize_tool_name("cell-bender") == "cellbender"
    assert _normalize_tool_name("DropletUtils") == "dropletutils"
    assert _normalize_tool_name("scDblFinder") == "scdblfinder"
    assert _normalize_tool_name("sc-dbl-finder") == "scdblfinder"
    assert _normalize_tool_name("singleCellTK") == "singlecelltk"


def test_run_qc_contract_trial_exposes_soupx_route():
    choices = _tool_choices()

    assert "scrublet" in choices
    assert "soupx" in choices
    assert "cellbender" in choices
    assert "dropletutils" in choices
    assert "scdblfinder" in choices
    assert "singlecelltk" in choices
