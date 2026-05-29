"""Platform gating audit — ensure new Xenium/MOSTA-xlarge datasets
get sensible tool picks and that GraphST/STAGATE/SpaGCN don't sneak
past their hard requirements on out-of-spec platforms.

Specifically blocks the original ARI-regression bug: on a 167K-cell
Xenium dataset, GraphST (max_spots=25K, platforms exclude xenium) and
STAGATE/SpaGCN (max_spots=20K) must NOT be selected — the LLM falling
back to leiden when an unsupported tool is chosen is the regression
path we're trying to close.

These tests use the registry directly (no LLM, no data load), so they
run in well under a second.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO / "src"))

from spatial_explorer.tool_registry.tool_selector import ToolSelector


def _profile(n_obs: int, platform: str, scale_bin: str, sparsity_bin: str = "medium") -> dict:
    return {
        "n_obs": n_obs,
        "n_vars": 313 if platform == "xenium" else 20000,
        "platform_guess": platform,
        "platform_confidence": "definitive",
        "scale_bin": scale_bin,
        "sparsity_bin": sparsity_bin,
        "has_he_image": platform in ("visium", "xenium"),
        "has_reference_scrna": False,
    }


@pytest.fixture(scope="module")
def selector():
    return ToolSelector()


@pytest.mark.parametrize("n_obs", [118752, 167780])
def test_xenium_xlarge_excludes_graphst_stagate(selector, n_obs):
    """GraphST/STAGATE/SpaGCN must be hard-filtered out for ≥100K Xenium."""
    p = _profile(n_obs, "xenium", "xlarge", "high")
    matches = selector.match_by_data_features(
        p, topology="discrete_patches",
        category="spatial_domain_detection", top_k=20,
    )
    ids = {m.tool_id for m in matches}
    for forbidden in ("graphst", "stagate", "spagcn"):
        assert forbidden not in ids, (
            f"{forbidden} should be hard-excluded on Xenium n_obs={n_obs} "
            f"(got top picks: {[(m.tool_id, m.score) for m in matches[:5]]})"
        )


@pytest.mark.parametrize("n_obs", [118752, 167780])
def test_xenium_xlarge_includes_novae_and_banksy(selector, n_obs):
    """Novae + BANKSY must survive on Xenium xlarge — they're the only options."""
    p = _profile(n_obs, "xenium", "xlarge", "high")
    matches = selector.match_by_data_features(
        p, topology="discrete_patches",
        category="spatial_domain_detection", top_k=20,
    )
    ids = {m.tool_id for m in matches}
    assert "novae" in ids, f"Novae missing from Xenium n_obs={n_obs} matches"
    assert "banksy" in ids, (
        f"BANKSY missing from Xenium n_obs={n_obs} matches — platform_compatibility "
        f"may be missing 'xenium'"
    )


@pytest.mark.parametrize("n_obs", [102519, 121767])
def test_mosta_xlarge_includes_novae_and_banksy(selector, n_obs):
    """MOSTA E14.5/E16.5 (xlarge stereo_seq) must pick Novae + BANKSY."""
    p = _profile(n_obs, "stereo_seq", "xlarge", "high")
    matches = selector.match_by_data_features(
        p, topology="discrete_patches",
        category="spatial_domain_detection", top_k=20,
    )
    ids = {m.tool_id for m in matches}
    assert "novae" in ids
    assert "banksy" in ids
    # GraphST/STAGATE should be hard-filtered (max_spots 25K/20K vs 100K+ bins)
    assert "graphst" not in ids
    assert "stagate" not in ids


def test_dlpfc_layered_includes_graphst_stagate(selector):
    """DLPFC (3.6K spots, layered) must keep GraphST/STAGATE — that's the canonical benchmark."""
    p = _profile(3639, "visium", "medium", "medium")
    matches = selector.match_by_data_features(
        p, topology="layered",
        category="spatial_domain_detection", top_k=20,
    )
    ids = {m.tool_id for m in matches}
    for required in ("graphst", "stagate", "novae", "banksy", "spagcn"):
        assert required in ids, f"{required} missing from DLPFC matches"


def test_visium_paired_4992_passes_graphst(selector):
    """Visium paired (4992 spots) is small enough for GraphST."""
    p = _profile(4992, "visium", "medium", "medium")
    matches = selector.match_by_data_features(
        p, topology="discrete_patches",
        category="spatial_domain_detection", top_k=20,
    )
    ids = {m.tool_id for m in matches}
    assert "graphst" in ids
    assert "novae" in ids


def test_xenium_xlarge_top_pick_is_novae_or_banksy(selector):
    """The #1 ranked tool for Xenium xlarge should be Novae or BANKSY (no GraphST sneak)."""
    p = _profile(167780, "xenium", "xlarge", "high")
    matches = selector.match_by_data_features(
        p, topology="discrete_patches",
        category="spatial_domain_detection", top_k=3,
    )
    assert matches, "No matches at all for Xenium xlarge — gating broken"
    assert matches[0].tool_id in ("novae", "banksy"), (
        f"Top pick should be novae or banksy, got {matches[0].tool_id} "
        f"(score={matches[0].score})"
    )
