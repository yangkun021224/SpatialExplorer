"""Phase-24 P2: central tool-fidelity resolver.

The deployment path historically ran reference-based tools at bounded-smoke config
(deconv DSTG/SD2 epochs=2, CCI CellNEST/CellPhoneDB tiny perms, pathway perms=20),
and `--benchmark` only lifted subsample CAPS, never training epochs. This resolver
computes the paper-faithful env vars to `setdefault`, size-gated:

- Tier-1 (cheap / tractable): applied on the deployment path when data is small
  enough (or always, for trivially-cheap knobs like pathway permutations).
- Tier-2 (GPU-heavy, e.g. CellNEST 60000 epochs): applied only under force_full
  (the `--benchmark` reproducibility path), never silently on deployment.
- SDD is intentionally EXCLUDED — graphst/stagate/banksy already run paper config.
- User-set env is always respected (never overridden).

This module is a PURE function: it returns the env dict + a decision log and does
NOT mutate os.environ (the caller applies via setdefault).
"""
from __future__ import annotations

from spatial_explorer.agent_runtime.fidelity_resolver import resolve_fidelity_env


def test_small_data_applies_tier1_paper_config_not_tier2():
    env, _ = resolve_fidelity_env(
        n_spots=5000, n_genes=2000, force_full=False, current_env={},
    )
    # Tier-1 axis-2 (training) knobs become paper-faithful on small data
    assert env["SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS"] == "200"
    assert env["SPATIAL_EXPLORER_DECONV_SD2_EPOCHS"] == "100"
    assert env["SPATIAL_EXPLORER_DECONV_TANGRAM_EPOCHS"] == "1000"
    assert env["SPATIAL_EXPLORER_CCI_CELLPHONEDB_ITERATIONS"] == "1000"
    assert env["SPATIAL_EXPLORER_CCI_COMMOT_NITERMAX"] == "10000"
    assert env["SPATIAL_EXPLORER_STAMAPPER_EPOCHS"] == "60"  # proven 0.8843 config
    # Tier-2 GPU-heavy knobs MUST NOT appear on the deployment path
    assert "SPATIAL_EXPLORER_CCI_CELLNEST_NUM_EPOCH" not in env
    assert "SPATIAL_EXPLORER_DECONV_CELL2LOCATION_EPOCHS" not in env
    assert "SPATIAL_EXPLORER_DECONV_STEREOSCOPE_SC_EPOCHS" not in env


def test_qc_subsample_caps_lifted_size_gated():
    # QC bounded-smoke subsamples to 2500x4000 on deploy; lift it (size-gated) so
    # doublet/ambient calls run on the full small sample.
    small, _ = resolve_fidelity_env(n_spots=5000, n_genes=2000, force_full=False, current_env={})
    assert small["SPATIAL_EXPLORER_QC_MAX_CELLS"] == "100000"
    assert small["SPATIAL_EXPLORER_QC_MAX_GENES"] == "5000"
    big, _ = resolve_fidelity_env(n_spots=500000, n_genes=30000, force_full=False, current_env={})
    assert "SPATIAL_EXPLORER_QC_MAX_CELLS" not in big  # deferred on huge data


def test_always_cheap_knobs_apply_regardless_of_size():
    # pathway permutations / SVG gene scope are trivially cheap -> always paper config
    env, _ = resolve_fidelity_env(n_spots=500000, n_genes=30000, force_full=False, current_env={})
    assert env["SPATIAL_EXPLORER_PATHWAY_PERMUTATIONS"] == "1000"
    assert env["SPATIAL_EXPLORER_SVG_MAX_GENES"] == "2000"
    assert env["SPATIAL_EXPLORER_QC_SCRUBLET_MIN_GENE_VARIABILITY_PCTL"] == "85"


def test_large_data_defers_size_gated_training_knobs():
    env, decisions = resolve_fidelity_env(
        n_spots=500000, n_genes=30000, force_full=False, current_env={},
    )
    # size-gated training knobs are deferred on very large data (would be too slow)
    assert "SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS" not in env
    assert "SPATIAL_EXPLORER_STAMAPPER_EPOCHS" not in env
    # and the deferral is explicitly logged
    deferred = [d for d in decisions if not d["applied"] and "SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS" == d["key"]]
    assert deferred and "defer" in deferred[0]["reason"].lower()


def test_force_full_applies_everything_regardless_of_size():
    env, _ = resolve_fidelity_env(
        n_spots=500000, n_genes=30000, force_full=True, current_env={},
    )
    # Tier-2 + size-gated Tier-1 all forced (the --benchmark reproducibility path)
    assert env["SPATIAL_EXPLORER_CCI_CELLNEST_NUM_EPOCH"] == "60000"
    assert env["SPATIAL_EXPLORER_DECONV_CELL2LOCATION_EPOCHS"] == "30000"
    assert env["SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS"] == "200"


def test_user_override_is_respected_never_clobbered():
    env, decisions = resolve_fidelity_env(
        n_spots=5000, n_genes=2000, force_full=False,
        current_env={"SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS": "5"},
    )
    # the resolver must not return a value for a key the user already set
    assert "SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS" not in env
    overridden = [d for d in decisions if d["key"] == "SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS"]
    assert overridden and overridden[0]["applied"] is False
    assert "override" in overridden[0]["reason"].lower()


def test_sdd_is_never_touched():
    env, _ = resolve_fidelity_env(n_spots=5000, n_genes=2000, force_full=True, current_env={})
    for k in env:
        assert "GRAPHST" not in k
        assert "STAGATE" not in k
        assert "BANKSY" not in k
        assert "SDD" not in k


def test_decisions_are_logged_with_required_fields():
    env, decisions = resolve_fidelity_env(n_spots=5000, n_genes=2000, force_full=False, current_env={})
    assert decisions, "expected a non-empty decision log"
    for d in decisions:
        assert {"key", "value", "tier", "applied", "reason"} <= set(d.keys())
    applied = [d for d in decisions if d["applied"]]
    assert len(applied) == len(env)  # every applied decision corresponds to a returned env var


def test_never_raises_on_degenerate_input():
    for n in (0, -1, None):
        env, decisions = resolve_fidelity_env(n_spots=n, n_genes=0, force_full=False, current_env={})
        assert isinstance(env, dict)
        assert isinstance(decisions, list)


def test_apply_fidelity_env_setdefaults_without_clobbering(monkeypatch):
    from spatial_explorer.agent_runtime.fidelity_resolver import apply_fidelity_env
    # a pre-existing user value must survive; a fresh key must be set
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS", "7")
    monkeypatch.delenv("SPATIAL_EXPLORER_PATHWAY_PERMUTATIONS", raising=False)
    import os
    decisions = apply_fidelity_env(n_spots=5000, n_genes=2000, force_full=False)
    assert os.environ["SPATIAL_EXPLORER_DECONV_DSTG_EPOCHS"] == "7"      # user value preserved
    assert os.environ["SPATIAL_EXPLORER_PATHWAY_PERMUTATIONS"] == "1000"  # resolver value applied
    assert isinstance(decisions, list) and decisions
