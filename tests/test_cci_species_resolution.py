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


def test_human_defaults_to_spaccis_native_cellchat_db():
    # Benchmarking-CCI scored SpaCCI under its native DB: CellChat (Methods; official tutorial
    # LR_database("Human", "CellChat", ...)). See docs/tier2/prereg/cci_spacci_native_config_20260923.md.
    assert resolve_cci_species_db("human") == ("Human", "CellChat")
    assert resolve_cci_species_db("human", requested_database="CellPhoneDB") == ("Human", "CellPhoneDB")


def test_mouse_preserves_an_already_mouse_capable_db():
    assert resolve_cci_species_db("mouse", requested_database="Cellinker") == ("Mouse", "Cellinker")


def test_unknown_species_no_change():
    assert resolve_cci_species_db(None) == ("Human", "CellChat")
    assert resolve_cci_species_db("") == ("Human", "CellChat")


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
    assert "_cci_species_default = 'mouse'" in _build_cci_template("mouse")
    # None -> empty literal so the env-or-gene-name fallback runs; no None leaks into code
    none_code = _build_cci_template(None)
    assert "_cci_species_default = ''" in none_code
    assert "None" not in none_code.split("_cci_species_default = ")[1].split("\n")[0]


def _run_spacci_template(monkeypatch, tmp_path, genes, species_guess):
    import json

    import anndata as ad
    import numpy as np
    import pandas as pd

    import spatial_explorer.core5.cci_adapters as cci_adapters

    n = 6
    adata = ad.AnnData(
        X=np.ones((n, len(genes))),
        obs=pd.DataFrame({"cell_type": ["a", "a", "b", "b", "c", "c"]}, index=[f"s{i}" for i in range(n)]),
        var=pd.DataFrame(index=genes),
        obsm={"spatial": np.column_stack([np.arange(n), np.arange(n)])},
    )
    h5ad_path = tmp_path / "in.h5ad"
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,cell_type," + ",".join(genes[:2]) + "\n0,0,c1,a,1,2\n1,0,c2,b,3,4\n", encoding="utf-8")
    captured = {}

    def fake_run_spacci_cci_adapter(**kwargs):
        captured["species"], captured["database"] = kwargs["species"], kwargs["database"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "spacci_global_result.v1.csv"
        pd.DataFrame({"ligand": [genes[0]], "receptor": [genes[1]], "score": [1.0]}).to_csv(csv_path, index=False)
        result_path = out_dir / "cci_result.v1.json"
        result_path.write_text(json.dumps({"schema_version": "cell_communication_result.v1", "tool": "spacci",
                                           "output_csv": str(csv_path), "warnings": []}), encoding="utf-8")
        return result_path

    monkeypatch.setattr(cci_adapters, "run_spacci_cci_adapter", fake_run_spacci_cci_adapter)
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", str(expr_csv))
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_TOOL", "spacci")
    monkeypatch.delenv("SPATIAL_EXPLORER_CCI_SPACCI_SPECIES", raising=False)
    code = _build_cci_template(species_guess)
    exec(compile(code, "<cci_spacci_species>", "exec"), {"adata": adata, "ADATA_PATH": str(h5ad_path)})
    return captured


_MOUSE_GENES = ["Tgfb1", "Tgfbr1", "Cd34", "Kit", "Flt3", "Cebpa", "Runx1", "Tal1", "Klf1", "Epor",
                "Hbb", "Pf4", "Lyz2", "Csf1r", "Irf8", "Cd19", "Pax5", "Cd3e", "Gzmb", "Nkg7", "Ms4a1"]


def test_no_scout_guess_reads_mouse_off_the_gene_names(monkeypatch, tmp_path):
    # MOSTA reached the template with no guess and ran the human CellPhoneDB: 0 interactions.
    assert _run_spacci_template(monkeypatch, tmp_path, _MOUSE_GENES, None) == {
        "species": "Mouse", "database": "CellChat"}


def test_scout_guess_still_wins_over_the_gene_names(monkeypatch, tmp_path):
    assert _run_spacci_template(monkeypatch, tmp_path, _MOUSE_GENES, "human") == {
        "species": "Human", "database": "CellChat"}
