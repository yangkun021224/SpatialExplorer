"""TDD — paper honesty: SpaCCI's aggregated global p underflows to literal 0.0 for the strongest
interactions (run4 dlpfc/ipmn/mosta: all 50/50 rows p=0.0/adjp=0.0). An exact p of 0 is impossible
to state; floor exact zeros to a documented resolution so we report 'p <= floor' (still significant),
never a fabricated 0.0. Legitimate small p-values are preserved; significance unaffected.
"""
import pandas as pd
import pytest

from spatial_explorer.core5.cci_adapters import _spacci_result_rows


def _raw():
    return pd.DataFrame({
        "ligand": ["TGFB1", "PTN"], "receptor": ["TGFBR1", "NCL"],
        "Cell_type_Ligand": ["A", "A"], "Cell_type_Receptor": ["B", "B"],
        "interaction_name": ["TGFB1_TGFBR1", "PTN_NCL"],
        "pathway_name": ["TGFb", "PTN"], "strength": [0.5, 0.4],
        "PValue": [0.0, 0.02], "adjusted.PValue": [0.0, 0.03],
    })


def test_exact_zero_pvalues_are_floored_legit_preserved():
    out = _spacci_result_rows(_raw(), max_interactions=10, pvalue_threshold=0.05)
    assert (out["spacci_pvalue"] > 0).all()                 # no literal 0.0 remains
    assert (out["spacci_adjusted_pvalue"] > 0).all()
    z = out[out["ligand"] == "TGFB1"].iloc[0]
    assert z["spacci_pvalue"] == pytest.approx(1e-4)        # exact-0 -> floor
    assert z["spacci_adjusted_pvalue"] == pytest.approx(1e-4)
    assert bool(z["significant"])                           # floored p still significant
    keep = out[out["ligand"] == "PTN"].iloc[0]
    assert keep["spacci_pvalue"] == pytest.approx(0.02)     # legit value preserved


def test_floor_is_env_overridable(monkeypatch):
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_PVALUE_FLOOR", "1e-3")
    out = _spacci_result_rows(_raw(), max_interactions=10, pvalue_threshold=0.05)
    assert out["spacci_pvalue"].min() == pytest.approx(1e-3)


def test_significance_is_called_on_the_adjusted_pvalue():
    """Benchmarking-CCI's SpaCCI tutorial thresholds adjusted.PValue, not the raw p-value."""
    raw = _raw()
    raw["PValue"] = [0.01, 0.01]
    raw["adjusted.PValue"] = [0.2, 0.04]
    out = _spacci_result_rows(raw, max_interactions=10, pvalue_threshold=0.05)
    called = dict(zip(out["ligand"], out["significant"]))
    assert called == {"TGFB1": False, "PTN": True}
