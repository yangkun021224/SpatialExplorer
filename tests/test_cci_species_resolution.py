"""TDD — OPT-14: CCI must use a mouse-capable LR database for mouse data.

Bug (Run-1 MOSTA, code-verified): SpaCCI defaulted species='Human'+database='CellPhoneDB'
even when scout's species_guess was 'mouse'; SpaCCI's database.R HARD-STOPS on
Mouse+CellPhoneDB ('CellPhoneDB only has database for Human') -> 0 LR pairs -> F1=0. The
red-team's GRN-mirror idea (switch species alone) would CRASH. Fix: COUPLE species+database —
CellChat supports both human + mouse (verified database.R), so mouse -> (Mouse, CellChat);
human -> keep (Human, CellPhoneDB); an already-mouse-capable requested DB is preserved.
"""
from spatial_explorer.core5.cci_adapters import resolve_cci_species_db


def test_mouse_switches_to_mouse_capable_db():
    # CellPhoneDB default would crash on mouse -> must switch to CellChat (mouse-capable)
    assert resolve_cci_species_db("mouse") == ("Mouse", "CellChat")
    assert resolve_cci_species_db("Mus musculus") == ("Mouse", "CellChat")


def test_human_keeps_cellphonedb_default():
    assert resolve_cci_species_db("human") == ("Human", "CellPhoneDB")


def test_mouse_preserves_an_already_mouse_capable_db():
    assert resolve_cci_species_db("mouse", requested_database="Cellinker") == ("Mouse", "Cellinker")


def test_unknown_species_no_change():
    assert resolve_cci_species_db(None) == ("Human", "CellPhoneDB")
    assert resolve_cci_species_db("") == ("Human", "CellPhoneDB")


# --- wiring: the generated SpaCCI template must thread species_guess through the helper ---
from spatial_explorer.agents.analyst_agent import AnalystAgent


def _build_cci_template(species_guess):
    return AnalystAgent._direct_cell_communication_template(
        "cell_type", ["spacci"], species_guess=species_guess
    )


def test_template_compiles_and_no_hardcoded_human_species():
    code = _build_cci_template("mouse")
    compile(code, "<cci_template>", "exec")  # syntactically valid generated code
    # the old crash-causing hardcoded default must be gone from the SpaCCI call
    assert "SPATIAL_EXPLORER_CCI_SPACCI_SPECIES', 'Human'" not in code
    assert "resolve_cci_species_db" in code
    assert "species=_spacci_sp" in code and "database=_spacci_db" in code


def test_template_interpolates_species_guess_literal():
    assert "'mouse'" in _build_cci_template("mouse")
    # None -> empty literal so env-or-fallback path is taken, no None leaking into code
    none_code = _build_cci_template(None)
    assert "or ''" in none_code and "None" not in none_code.split("_spacci_eff_sp")[1].split("\\n")[0]
