"""TDD — OPT-6: VLM panels must not claim per-domain markers / per-domain (region-specific)
pathway activity, because neither is computed (markers are GLOBAL top-SVGs; pathway is a
single GLOBAL ORA/prerank, never per-domain). Reword to global/collective framing.
"""
from spatial_explorer.agent_runtime.core8_visualization import DEFAULT_VIEWS

_BY_KEY = {v.key: v for v in DEFAULT_VIEWS}
_F = {"genes": list("ABCDEFG"), "pathways": ["HALLMARK_X", "HALLMARK_Y", "HALLMARK_Z"], "n_domains": 5}


def test_domain_identity_does_not_claim_per_domain_markers():
    focus = _BY_KEY["domain_identity"].focus(_F, 5).lower()
    assert "label each of the" not in focus
    assert "per-domain marker" not in focus
    # frames collectively instead
    assert ("collective" in focus) or ("not assigned per-domain" in focus) or ("not per-domain" in focus)


def test_pathway_panel_does_not_claim_per_domain_activity():
    focus = _BY_KEY["pathway"].focus(_F, 5).lower()
    over = _BY_KEY["pathway"].overview_element(_F).lower()
    for text in (focus, over):
        assert "per domain" not in text
        assert "per-domain" not in text
        assert "which domains" not in text
        assert "region-specific" not in text
    # frames as global/whole-tissue
    assert ("global" in focus) or ("whole-tissue" in focus) or ("whole tissue" in focus)
