"""Phase 5: predictive-visualization prompt builder (deterministic)."""
from __future__ import annotations

from spatial_explorer.agent_runtime.core8_visualization import build_visualization_prompt


def test_prompt_grounded_and_has_disclaimer_caption():
    report = {
        "dataset_name": "zf10_embryo", "platform_guess": "stereo_seq",
        "functions": [
            {"function": "spatial_domain_detection", "tool_used": "graphst", "confidence": "high"},
            {"function": "cell_type_annotation", "tool_used": "stamapper", "confidence": "high"},
            {"function": "quality_control", "tool_used": "scrublet", "confidence": "high"},
        ],
    }
    p = build_visualization_prompt(report)
    assert "zf10_embryo" in p and "stereo_seq" in p
    assert "PHOTOREALISTIC" in p                    # photorealistic micrograph style (Phase 10)
    assert "spatial domains" in p                   # grounded in the actual domain finding
    assert "cell type" in p.lower()                 # grounded in the cell-type finding
    assert "not raw microscopy" in p               # honesty caption
    assert "quality_control" not in p              # QC not drawn


def test_prompt_handles_empty_functions():
    p = build_visualization_prompt({"dataset_name": "x", "platform_guess": "y", "functions": []})
    assert "overall spatial tissue organization" in p


def test_views_adapt_to_executed_functions():
    """The predicted-panel set is data-driven: only views whose function ran appear."""
    from spatial_explorer.agent_runtime.core8_visualization import (
        Cartographer, _select_views, _gather_findings)
    report = {"dataset_name": "d", "platform_guess": "p", "functions": [
        {"function": "spatial_domain_detection", "tool_used": "graphst"}]}
    findings = _gather_findings(report, None)
    sel = [v.key for v in _select_views(Cartographer().views, report, findings, 8)]
    assert "overview" in sel and "domains" in sel        # SDD ran -> domain views
    assert "genes" not in sel and "pathway" not in sel    # those functions did not run


def test_register_view_extends_without_code_edits():
    """A NEW analysis function is supported by registering a ViewSpec (no control-flow edits)."""
    from spatial_explorer.agent_runtime.core8_visualization import (
        Cartographer, ViewSpec, _select_views, _gather_findings, build_focused_prompt)
    report = {"dataset_name": "d", "platform_guess": "p", "functions": [
        {"function": "trajectory_inference", "tool_used": "palantir"}]}
    findings = _gather_findings(report, None)
    cart = Cartographer()
    assert "trajectory" not in [v.key for v in _select_views(cart.views, report, findings, 8)]
    cart.register_view(ViewSpec(
        key="trajectory", title="Predicted trajectory", function="trajectory_inference",
        focus=lambda f, nd: "FOCUS OF THIS PANEL: show the inferred trajectory as arrows."))
    sel = _select_views(cart.views, report, findings, 8)
    assert "trajectory" in [v.key for v in sel]
    tv = next(v for v in cart.views if v.key == "trajectory")
    assert "inferred trajectory" in build_focused_prompt(report, findings, tv, "brain")


def test_predicted_panels_placed_per_step(tmp_path):
    """Place: a focused panel lands after ITS step; the overview goes to the end summary."""
    import json
    from spatial_explorer.agent_runtime.core8_visualization import _embed_prediction_into_notebook
    nb = {"cells": [
        {"cell_type": "markdown", "metadata": {}, "source": "## Step 2: Spatial Domain Detection"},
        {"cell_type": "code", "metadata": {}, "source": "x = 1"},
        {"cell_type": "markdown", "metadata": {}, "source": "## Step 3: Spatially Variable Genes"},
        {"cell_type": "code", "metadata": {}, "source": "y = 2"},
    ], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
    (tmp_path / "main_notebook.ipynb").write_text(json.dumps(nb))
    png = tmp_path / "a.png"
    png.write_bytes(b"\x89PNG\r\n_dummy_")
    panels = [
        {"key": "domains", "title": "Domains", "function": "spatial_domain_detection",
         "tone": "confident", "status": "ok", "path": str(png), "interpretation": "i"},
        {"key": "overview", "title": "Overview", "function": None,
         "tone": "confident", "status": "ok", "path": str(png), "interpretation": "o"},
    ]
    assert _embed_prediction_into_notebook(tmp_path, panels, {"n_domains": 7})
    cells = json.loads((tmp_path / "main_notebook.ipynb").read_text())["cells"]
    srcs = ["".join(c["source"]) if isinstance(c["source"], list) else c["source"] for c in cells]
    sdd = next(i for i, s in enumerate(srcs) if s.startswith("## Step 2"))
    svg = next(i for i, s in enumerate(srcs) if s.startswith("## Step 3"))
    pred = next(i for i, s in enumerate(srcs) if "Predicted visualization — spatial domain" in s)
    assert sdd < pred < svg                                  # domain panel placed inside the SDD step
    assert any("Predicted spatial organization — summary" in s for s in srcs)  # overview -> summary
