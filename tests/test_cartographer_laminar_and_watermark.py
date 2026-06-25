"""User-approved fix (analysis of the gpt-image-2 panels):
 1. the invented domain layout must respect tissue ARCHITECTURE — laminar tissues (cortex/DLPFC/
    retina) should be drawn as parallel curved LAYER BANDS, not arbitrary blobs;
 2. every conceptual panel must carry a DETERMINISTIC 'conceptual, not measured data' watermark
    (stamped with PIL post-generation, not left to the image model) so it cannot be mistaken for a
    real data plot. The real matplotlib figures remain the scientific evidence.
"""
from PIL import Image

from spatial_explorer.agent_runtime.core8_visualization import (
    _tissue_clause, _stamp_conceptual_watermark,
)


# ── laminar geometry hint ───────────────────────────────────────────────────
def test_tissue_clause_adds_laminar_geometry_for_cortex():
    clause = _tissue_clause("human dorsolateral prefrontal cortex (DLPFC), Visium").lower()
    assert "layer" in clause or "laminar" in clause
    assert "band" in clause                      # parallel layer bands, not blobs
    assert "blob" in clause                      # explicitly forbids the blob/jigsaw failure mode
    assert "domain id only" in clause            # label D1-D7, not specific layer numbers
    assert "not assign" in clause                # no unvalidated domain->named-layer mapping


def test_tissue_clause_laminar_for_retina():
    assert "layer" in _tissue_clause("mouse retina section").lower()


def test_tissue_clause_no_laminar_for_nonlayered():
    clause = _tissue_clause("mouse embryo (MOSTA) whole-section").lower()
    # a non-laminar tissue must NOT be forced into cortical layer-bands
    assert "laminar" not in clause and "layer band" not in clause


def test_tissue_clause_empty_when_unknown():
    assert _tissue_clause("") == ""
    assert _tissue_clause("unknown") == ""


# ── deterministic conceptual watermark ──────────────────────────────────────
def test_stamp_watermark_preserves_dims_and_marks_pixels(tmp_path):
    p = tmp_path / "panel.png"
    Image.new("RGB", (1600, 900), (240, 240, 240)).save(p)
    before = p.read_bytes()
    ok = _stamp_conceptual_watermark(p)
    assert ok is True
    after_img = Image.open(p)
    assert after_img.size == (1600, 900)         # dimensions unchanged
    assert p.read_bytes() != before              # pixels actually modified (banner drawn)


def test_stamp_watermark_never_raises_on_bad_path(tmp_path):
    # contract: best-effort, must never raise / sink a panel
    assert _stamp_conceptual_watermark(tmp_path / "does_not_exist.png") is False
