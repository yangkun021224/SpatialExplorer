"""TDD — OPT-19 fix-blocker: the CCI derive/export caps must be lifted under benchmark.

force_full / --benchmark lifted the SpaCCI analysis cap (CCI_SPACCI_MAX_CELLS=10000) but
NOT the EXPORT caps (CCI_DERIVE_MAX_CELLS=500 / CCI_DERIVE_MAX_GENES=2000), so the CSV handed
to SpaCCI was still clamped to 500 cells x 2000 genes regardless. Register them in
_PAPER_CONFIG so the export uses full scale (paired with expression-based gene selection).
"""
from spatial_explorer.agent_runtime.fidelity_resolver import resolve_fidelity_env


def test_cci_derive_export_caps_are_lifted():
    env, _ = resolve_fidelity_env(n_spots=8494, n_genes=22000, force_full=False, current_env={})
    assert env["SPATIAL_EXPLORER_CCI_DERIVE_MAX_CELLS"] == "10000"
    assert env["SPATIAL_EXPLORER_CCI_DERIVE_MAX_GENES"] == "10000"


def test_cci_derive_caps_also_under_force_full():
    env, _ = resolve_fidelity_env(n_spots=8494, n_genes=22000, force_full=True, current_env={})
    assert env["SPATIAL_EXPLORER_CCI_DERIVE_MAX_CELLS"] == "10000"
    assert env["SPATIAL_EXPLORER_CCI_DERIVE_MAX_GENES"] == "10000"
