"""Embedding the predicted panels twice leaves one copy: a second pass that retries failed panels replaces the
prediction cells instead of appending a second section, and the run's own cells are untouched (2026-09-29)."""
from __future__ import annotations

import json


def _notebook(tmp_path):
    cells = [{"cell_type": "markdown", "metadata": {}, "source": "# Run"},
             {"cell_type": "markdown", "metadata": {}, "source": "## Step 2: Spatial Domain Detection"},
             {"cell_type": "code", "metadata": {}, "source": "x = 1", "outputs": [], "execution_count": None},
             {"cell_type": "markdown", "metadata": {}, "source": "## Step 3: Spatially Variable Genes"}]
    (tmp_path / "main_notebook.ipynb").write_text(json.dumps({"cells": cells, "metadata": {}, "nbformat": 4,
                                                              "nbformat_minor": 5}))
    return cells


def _panels(tmp_path, keys):
    out = []
    for key, fn in keys:
        png = tmp_path / f"{key}.png"
        png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
        out.append({"status": "ok", "path": str(png), "title": key, "function": fn, "interpretation": f"about {key}"})
    return out


def test_a_second_embedding_replaces_the_first(tmp_path):
    from spatial_explorer.agent_runtime.core8_visualization import _embed_prediction_into_notebook

    original = _notebook(tmp_path)
    first = _panels(tmp_path, [("domains", "spatial_domain_detection"), ("overview", None)])
    assert _embed_prediction_into_notebook(tmp_path, first, {"n_domains": 7})
    once = json.loads((tmp_path / "main_notebook.ipynb").read_text())["cells"]
    # a later pass: the same panels plus one that failed the first time
    second = first + _panels(tmp_path, [("genes", "spatial_variable_genes")])
    assert _embed_prediction_into_notebook(tmp_path, second, {"n_domains": 7})
    twice = json.loads((tmp_path / "main_notebook.ipynb").read_text())["cells"]

    ours = lambda cells: [c for c in cells if not (c.get("metadata") or {}).get("cartographer")]
    tagged = lambda cells: [c["source"] for c in cells if (c.get("metadata") or {}).get("cartographer")]
    assert ours(once) == original and ours(twice) == original
    assert sum(s.startswith("### 🎨 Predicted visualization — spatial domain detection") for s in tagged(twice)) == 1
    assert sum(s.startswith("## Predicted spatial organization — summary") for s in tagged(twice)) == 1
    assert sum("#### genes" in s for s in tagged(twice)) == 1 and sum("#### genes" in s for s in tagged(once)) == 0
    # re-embedding the same set is a no-op on the notebook
    assert _embed_prediction_into_notebook(tmp_path, second, {"n_domains": 7})
    assert json.loads((tmp_path / "main_notebook.ipynb").read_text())["cells"] == twice


def test_a_panel_in_the_run_directory_is_linked_not_inlined(tmp_path):
    """Inlining each native 4K PNG as base64 made one notebook 80 MB (2026-09-29); a panel under the run directory is
    linked by its relative path, so the notebook shows the saved file unchanged."""
    from spatial_explorer.agent_runtime.core8_visualization import _embed_prediction_into_notebook

    _notebook(tmp_path)
    (tmp_path / "predicted_visualizations").mkdir()
    png = tmp_path / "predicted_visualizations" / "02_domains map.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 4096)
    outside = tmp_path.parent / f"{tmp_path.name}_elsewhere.png"
    outside.write_bytes(b"\x89PNG\r\n\x1a\n" + b"1" * 32)
    panels = [{"status": "ok", "path": str(png), "title": "domains", "function": "spatial_domain_detection"},
              {"status": "ok", "path": str(outside), "title": "overview", "function": None}]
    assert _embed_prediction_into_notebook(tmp_path, panels, {"n_domains": 7})
    text = (tmp_path / "main_notebook.ipynb").read_text()
    assert "![domains](predicted_visualizations/02_domains%20map.png)" in text
    assert text.count("data:image/png;base64,") == 1          # only the panel outside the run directory
