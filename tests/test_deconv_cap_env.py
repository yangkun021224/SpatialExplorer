"""TDD — deconv config tuning: SpatialDWLS caps must honor the --benchmark env vars.

run4's deconv JSD (0.1476) lagged the paper SpatialDWLS (0.0637) because the adapter ignored the
SPATIAL_EXPLORER_DECONV_MAX_* env vars (set to 100k/5k by --benchmark via fidelity_resolver) and used
hardcoded 600-cell / 300-gene defaults -> bounded reference signature. _deconv_cap resolves them.
"""
from spatial_explorer.core5.deconvolution_adapters import _deconv_cap

VAR = "SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS"


def test_explicit_arg_wins(monkeypatch):
    monkeypatch.setenv(VAR, "100000")
    assert _deconv_cap(50, VAR, 600) == 50          # explicit overrides env


def test_reads_benchmark_env(monkeypatch):
    monkeypatch.setenv(VAR, "100000")
    assert _deconv_cap(None, VAR, 600) == 100000     # --benchmark lift now honored


def test_falls_back_to_default(monkeypatch):
    monkeypatch.delenv(VAR, raising=False)
    assert _deconv_cap(None, VAR, 600) == 600        # conservative default when unset
