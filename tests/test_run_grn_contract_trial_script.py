from scripts.run_grn_contract_trial import _normalize_tool_name, _tool_choices


def test_run_grn_contract_trial_normalizes_celloracle_aliases():
    assert _normalize_tool_name("CellOracle") == "celloracle"
    assert _normalize_tool_name("cell-oracle") == "celloracle"


def test_run_grn_contract_trial_exposes_celloracle_route():
    choices = _tool_choices()

    assert "arboreto_grnboost2" in choices
    assert "genie3" in choices
    assert "pyscenic_grnboost2" in choices
    assert "celloracle" in choices
