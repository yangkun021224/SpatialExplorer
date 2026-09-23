"""Central tool-fidelity resolver (Phase-24 P2).

Problem
-------
The deployment path (unknown new data, no flags) historically ran reference-based
tools at *bounded-smoke* config — deconv DSTG/SD2 ``epochs=2``, CCI CellNEST
``num_epoch=1`` / CellPhoneDB ``iterations=50``, pathway GSEA ``permutations=20`` —
which the product's own ``--benchmark`` help admits "silently produce fake-low
metrics". And ``--benchmark`` only lifted subsample CAPS (max_cells/genes/spots),
never the training iterations (axis-2). See ``docs/tier2/phase24_p1_fidelity_audit.md``.

What this does
--------------
``resolve_fidelity_env`` returns the set of ``SPATIAL_EXPLORER_*`` env vars that
should be ``setdefault``-ed to run each tool at its *paper* configuration, plus a
decision log. It is a PURE function — it never reads or mutates ``os.environ``
(the caller passes ``current_env`` and applies the result). ``apply_fidelity_env``
is the thin wrapper that ``setdefault``s onto ``os.environ`` and returns the log.

Policy
------
* **Tier-1, always-cheap** (``feasibility_max_spots=None``): trivially cheap knobs
  (pathway permutations, SVG gene scope, scrublet filter, CCI permutation counts /
  COMMOT OT iterations) — always set to paper config.
* **Tier-1, size-gated** (``feasibility_max_spots=50_000``): tractable training
  knobs (deconv DSTG/SD2/Tangram epochs, RCTD/CARD QC cutoffs, STAMapper proven
  config, caps) — set to paper config only when the dataset is small enough.
* **Tier-2** (``tier=2``): GPU-heavy training (CellNEST 60000, cell2location 30000,
  stereoscope 20000, DestVI/CondSCVI, scVI/scANVI) — applied ONLY under
  ``force_full`` (the ``--benchmark`` reproducibility path), never silently on
  deployment.
* **SDD is intentionally EXCLUDED** — graphst/stagate/banksy already run paper
  config (and exceed it via 5-seed multi-restart). Do not touch them here.
* **User-set env always wins** — a key already present in ``current_env`` is never
  returned (logged as ``user override kept``).

Contract: never raises.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Mapping

_PFX = "SPATIAL_EXPLORER_"

# Below this many spots, size-gated Tier-1 paper config is considered tractable on
# the deployment path. Matches the Phase-24 plan rule "n_spots < 50k -> full config".
_DEFAULT_FEASIBILITY_MAX_SPOTS = 50_000


@dataclass(frozen=True)
class _Entry:
    """One paper-config knob. ``key`` is stored WITHOUT the SPATIAL_EXPLORER_ prefix."""
    key: str
    value: Any
    tier: int = 1
    feasibility_max_spots: int | None = _DEFAULT_FEASIBILITY_MAX_SPOTS  # None => always cheap
    note: str = ""


# ---------------------------------------------------------------------------
# Paper-config table — sourced from docs/tier2/phase24_p1_fidelity_audit.md
# (every value cross-checked against vendor/core5_tools/ paper source).
# ---------------------------------------------------------------------------
_PAPER_CONFIG: tuple[_Entry, ...] = (
    # ---- Tier-1, ALWAYS-CHEAP (input is tiny / cost is trivial) --------------
    _Entry("PATHWAY_PERMUTATIONS", 1000, 1, None, "GSEA perms 20->1000; FDR meaningful"),
    _Entry("SVG_MAX_GENES", 2000, 1, None, "SVG genes 500->2000 (fixes Spanve truncation)"),
    _Entry("SVG_INPUT_MAX_GENES", 0, 1, None, "unbounded SVG input screen"),
    _Entry("QC_SCRUBLET_MIN_COUNTS", 3, 1, None, "scrublet paper filter"),
    _Entry("QC_SCRUBLET_MIN_CELLS", 3, 1, None, "scrublet paper filter"),
    _Entry("QC_SCRUBLET_MIN_GENE_VARIABILITY_PCTL", 85, 1, None, "scrublet paper filter"),
    _Entry("CCI_CELLPHONEDB_ITERATIONS", 1000, 1, None, "CellPhoneDB perms 50->1000"),
    _Entry("CCI_SPATIALDM_N_PERM", 1000, 1, None, "SpatialDM perms 20->1000"),
    _Entry("CCI_COMMOT_NITERMAX", 10000, 1, None, "COMMOT OT iters 50->10000"),

    # ---- Tier-1, SIZE-GATED (tractable training when data is small) ----------
    # deconv graph/NN model epochs
    _Entry("DECONV_DSTG_EPOCHS", 200, 1, 50_000, "DSTG epochs 2->200"),
    _Entry("DECONV_SD2_EPOCHS", 100, 1, 50_000, "SD2 epochs 2->100"),
    _Entry("DECONV_TANGRAM_EPOCHS", 1000, 1, 50_000, "deconv Tangram epochs 20->1000"),
    _Entry("TANGRAM_EPOCHS", 1000, 1, 50_000, "cell_type Tangram epochs 100->1000"),
    # deconv caps (parallels --benchmark, but size-gated on deployment)
    _Entry("DECONV_MAX_REFERENCE_CELLS", 100_000, 1, 50_000, "lift reference cap"),
    _Entry("DECONV_MAX_GENES", 5000, 1, 50_000, "lift gene cap"),
    _Entry("DECONV_MAX_SPOTS", 100_000, 1, 50_000, "lift spot cap"),
    # deconv RCTD paper QC cutoffs (deploy zeroes them)
    _Entry("DECONV_RCTD_GENE_CUTOFF", 0.000125, 1, 50_000, "RCTD gene_cutoff paper"),
    _Entry("DECONV_RCTD_FC_CUTOFF", 0.5, 1, 50_000, "RCTD fc_cutoff paper"),
    _Entry("DECONV_RCTD_GENE_CUTOFF_REG", 0.0002, 1, 50_000, "RCTD gene_cutoff_reg paper"),
    _Entry("DECONV_RCTD_FC_CUTOFF_REG", 0.75, 1, 50_000, "RCTD fc_cutoff_reg paper"),
    _Entry("DECONV_RCTD_CELL_MIN_INSTANCE", 25, 1, 50_000, "RCTD CELL_MIN_INSTANCE paper"),
    # deconv CARD paper QC cutoffs
    _Entry("DECONV_CARD_MIN_COUNT_GENE", 100, 1, 50_000, "CARD minCountGene paper"),
    _Entry("DECONV_CARD_MIN_COUNT_SPOT", 5, 1, 50_000, "CARD minCountSpot paper"),
    # STdeconvolve vignette: fitLDA(Ks = seq(2, 9)), getBetaTheta(perc.filt = 0.05)
    _Entry("DECONV_STDECONVOLVE_MAX_K", 9, 1, 50_000, "STdeconvolve Ks 2:4 -> 2:9 (vignette)"),
    _Entry("DECONV_STDECONVOLVE_PERC_FILT", 0.05, 1, 50_000, "STdeconvolve perc.filt 0 -> 0.05 (vignette)"),
    # cell_type STAMapper — the proven 0.8843 config (--benchmark values, size-gated default)
    _Entry("STAMAPPER_EPOCHS", 60, 1, 50_000, "STAMapper epochs 20->60 (proven)"),
    _Entry("STAMAPPER_N_PASS", 8, 1, 50_000, "STAMapper n_pass 5->8"),
    _Entry("STAMAPPER_MAX_REFERENCE_CELLS", 100_000, 1, 50_000, "full reference (fixes minority collapse)"),
    _Entry("STAMAPPER_MAX_GENES", 2000, 1, 50_000, "STAMapper genes 500->2000"),
    _Entry("STAMAPPER_MAX_SPATIAL_CELLS", 100_000, 1, 50_000, "predict full query"),
    # cell_type RCTD paper QC cutoffs (different env prefix than deconv RCTD)
    _Entry("RCTD_GENE_CUTOFF", 0.000125, 1, 50_000, "cell_type RCTD gene_cutoff paper"),
    _Entry("RCTD_FC_CUTOFF", 0.5, 1, 50_000, "cell_type RCTD fc_cutoff paper"),
    _Entry("RCTD_GENE_CUTOFF_REG", 0.0002, 1, 50_000, "cell_type RCTD gene_cutoff_reg paper"),
    _Entry("RCTD_FC_CUTOFF_REG", 0.75, 1, 50_000, "cell_type RCTD fc_cutoff_reg paper"),
    _Entry("RCTD_CELL_MIN_INSTANCE", 25, 1, 50_000, "cell_type RCTD CELL_MIN_INSTANCE paper"),
    # cell_type caps the --benchmark path missed (found by the 2026-09-23 simple flow test,
    # docs/tier2/prereg/simple_flow_test_20260923.md): with the paper CELL_MIN_INSTANCE=25 a
    # 5000-cell reference subsample leaves minority types (e.g. hypothalamic Ependymal 69 cells
    # in the full reference -> ~11) below 25 and RCTD aborts; the 500-cell query cap scored
    # 500 of a 64,373-cell query. Same principle as the STAMapper entries above.
    _Entry("CELLTYPE_MAX_REFERENCE_CELLS", 100_000, 1, 50_000, "cell_type reference cap 5000->full (RCTD needs >=25/type)"),
    _Entry("RCTD_MAX_SPATIAL_CELLS", 100_000, 1, 50_000, "cell_type RCTD query cap 500->full"),
    # CCI caps (lift per-tool caps so SpaCCI recovers its auto nboot, COMMOT sees full graph)
    _Entry("CCI_MAX_CELLS", 10_000, 1, 50_000, "lift CCI cell cap"),
    _Entry("CCI_SPACCI_MAX_CELLS", 10_000, 1, 50_000, "SpaCCI cap (recovers nboot)"),
    _Entry("CCI_NATIVE_MAX_CELLS", 10_000, 1, 50_000, "COMMOT-native cap"),
    # SpaCCI keeps only the top-N interactions when N > 0; the paper scores every significant
    # interaction. 0 = no truncation (found by the 2026-09-23 simple flow test).
    _Entry("CCI_SPACCI_MAX_INTERACTIONS", 0, 1, 50_000, "SpaCCI interactions top-50 -> all significant"),
    _Entry("CCI_MAX_LR_PAIRS", 0, 1, 50_000, "full ligand-receptor DB"),
    # OPT-19 fix-blocker: lift the CCI EXPORT (derive) caps too — the lifted SpaCCI cap above
    # was moot because the CSV handed to SpaCCI was still clamped here to 500 cells / 2000 genes.
    _Entry("CCI_DERIVE_MAX_CELLS", 10_000, 1, 50_000, "lift CCI export cell cap (was 500 positional)"),
    _Entry("CCI_DERIVE_MAX_GENES", 10_000, 1, 50_000, "lift CCI export gene cap (was 2000; paired with expression selection)"),
    # QC caps (no leaderboard): lift the 2500x4000 bounded-smoke subsample so
    # doublet/ambient calls run on the full small sample (scrublet filter handled above).
    _Entry("QC_MAX_CELLS", 100_000, 1, 50_000, "QC cell cap 2500->full"),
    _Entry("QC_MAX_GENES", 5000, 1, 50_000, "QC gene cap 4000->full"),
    # GRN cheap per-estimator bumps (no leaderboard; pipeline truncation deferred to P3+)
    _Entry("GENIE3_N_TREES", 1000, 1, 50_000, "GENIE3 nTrees 100->1000"),
    _Entry("CELLORACLE_BAGGING", 20, 1, 50_000, "CellOracle bagging 5->20"),

    # ---- Tier-2, GPU-HEAVY (force_full / --benchmark only) -------------------
    _Entry("CCI_CELLNEST_NUM_EPOCH", 60000, 2, None, "CellNEST num_epoch 1->60000 (GPU, hours)"),
    _Entry("DECONV_CELL2LOCATION_EPOCHS", 30000, 2, None, "cell2location spatial epochs (GPU)"),
    _Entry("DECONV_CELL2LOCATION_REGRESSION_EPOCHS", 250, 2, None, "cell2location reference epochs (GPU)"),
    _Entry("DECONV_STEREOSCOPE_SC_EPOCHS", 20000, 2, None, "stereoscope sc epochs (GPU)"),
    _Entry("DECONV_STEREOSCOPE_ST_EPOCHS", 20000, 2, None, "stereoscope st epochs (GPU)"),
    _Entry("DECONV_DESTVI_EPOCHS", 2000, 2, None, "DestVI spatial epochs (GPU)"),
    _Entry("DECONV_CONDSCVI_EPOCHS", 300, 2, None, "DestVI reference epochs (GPU)"),
    # std-poisson src/main.cpp defaults (--types 20, --iter 2000): hours of Gibbs sampling
    _Entry("DECONV_BERGLUND_ITERATIONS", 2000, 2, None, "Berglund std-poisson iterations 10->2000 (source default)"),
    _Entry("DECONV_BERGLUND_FACTORS", 20, 2, None, "Berglund std-poisson types 3->20 (source default)"),
    # STRIDE Deconvolution.py: no --ntopics -> n_celltypes..3*n_celltypes, best one kept (2n+1 LDA fits)
    _Entry("DECONV_STRIDE_NTOPICS", "default", 2, None, "STRIDE ntopics [n] -> source default range n..3n"),
    _Entry("SCVI_EPOCHS", 400, 2, None, "scVI epochs (GPU)"),
    _Entry("SCANVI_EPOCHS", 400, 2, None, "scANVI epochs (GPU)"),
)


def _valid_n(n: Any) -> int | None:
    try:
        n = int(n)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def resolve_fidelity_env(
    *,
    n_spots: Any,
    n_genes: Any = None,
    force_full: bool = False,
    current_env: Mapping[str, str] | None = None,
    tissue: str | None = None,
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Compute paper-config env vars to setdefault. Pure; never raises.

    Args:
        n_spots: dataset spot/cell count (drives size-gating). Invalid/unknown
            (None / <=0) => size-gated Tier-1 knobs are deferred (conservative).
        n_genes: dataset gene count (currently informational).
        force_full: True for the --benchmark reproducibility path — apply every
            knob (Tier-1 + Tier-2) regardless of size.
        current_env: the environment to respect (user overrides). Defaults to {}.
        tissue: optional tissue hint (reserved for tissue-aware gene-set libraries).

    Returns:
        ``(env_to_set, decisions)`` where ``env_to_set`` is ``{KEY: str(value)}``
        for keys NOT already set by the user, and ``decisions`` is a per-knob log
        ``[{key, value, tier, applied, reason}]`` (the calibration trail).
    """
    env: dict[str, str] = {}
    decisions: list[dict[str, Any]] = []
    cur = dict(current_env or {})
    n = _valid_n(n_spots)

    for e in _PAPER_CONFIG:
        full_key = _PFX + e.key
        val_s = str(e.value)

        def _log(applied: bool, reason: str) -> None:
            decisions.append({
                "key": full_key, "value": val_s, "tier": e.tier,
                "applied": applied, "reason": reason,
            })

        if full_key in cur:
            _log(False, f"user override kept (={cur[full_key]})")
            continue

        if e.tier >= 2:
            if force_full:
                env[full_key] = val_s
                _log(True, "paper config (forced via --benchmark; Tier-2 GPU)")
            else:
                _log(False, "deferred: Tier-2 GPU (set --benchmark or the env var to enable)")
            continue

        # Tier-1
        if force_full or e.feasibility_max_spots is None:
            env[full_key] = val_s
            _log(True, e.note or "paper config (always-cheap)")
        elif n is not None and n <= e.feasibility_max_spots:
            env[full_key] = val_s
            _log(True, f"paper config (n_spots={n} <= {e.feasibility_max_spots})")
        elif n is None:
            _log(False, "deferred: unknown data size (size-gated Tier-1)")
        else:
            _log(False, f"deferred: n_spots={n} > feasibility {e.feasibility_max_spots}")

    return env, decisions


def apply_fidelity_env(
    *,
    n_spots: Any,
    n_genes: Any = None,
    force_full: bool = False,
    tissue: str | None = None,
) -> list[dict[str, Any]]:
    """Resolve paper-config env and ``setdefault`` onto ``os.environ``.

    ``setdefault`` => any value the user already exported wins. Returns the
    decision log (suitable for printing / persisting as the calibration trail).
    Never raises.
    """
    try:
        env, decisions = resolve_fidelity_env(
            n_spots=n_spots, n_genes=n_genes, force_full=force_full,
            current_env=os.environ, tissue=tissue,
        )
        for k, v in env.items():
            os.environ.setdefault(k, v)
        return decisions
    except Exception:
        return []
