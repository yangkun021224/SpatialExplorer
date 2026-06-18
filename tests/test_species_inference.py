"""C9: DataScout species inference must not misread Ensembl IDs.

Ensembl gene IDs are all-uppercase regardless of species, so the casing
heuristic called ENSMUSG (mouse) data 'human' — which then broke pathway GMT
matching on iSTBench MERFISH. Detect the Ensembl prefix first.
"""

from spatial_explorer.data_scout.data_profiler import _guess_species


def test_ensmusg_is_mouse():
    assert _guess_species([f"ENSMUSG{i:011d}" for i in range(60)]) == ("mouse", "high")


def test_ensg_is_human():
    assert _guess_species([f"ENSG{i:011d}" for i in range(60)]) == ("human", "high")


def test_mouse_symbols_still_mouse():
    assert _guess_species(["Xkr4", "Gapdh", "mt-Nd1", "Sox2", "Pax6"] * 12)[0] == "mouse"


def test_human_symbols_still_human():
    assert _guess_species(["XKR4", "GAPDH", "MT-ND1", "SOX2", "PAX6"] * 12)[0] == "human"


def test_few_ensembl_ids_do_not_early_return():
    # <20 ENSMUSG ids mixed with human symbols -> should not flip to mouse-high.
    names = [f"ENSMUSG{i:011d}" for i in range(5)] + ["XKR4", "GAPDH"] * 30
    sp, conf = _guess_species(names)
    assert sp == "human"
