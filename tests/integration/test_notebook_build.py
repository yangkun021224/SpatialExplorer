"""Integration tests for NotebookBuilder — real nbformat produces valid .ipynb.

Phase 5.x P5X-4 (commit 4/4, part 1). Complements the unit-level
test_notebook_builder.py by asserting the produced file passes
``nbformat.validate`` and actually loads as JSON on disk.
"""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path


def _make_tiny_png() -> bytes:
    """1x1 red PNG — smallest possible valid image."""
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (1, 1), color=(255, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


def test_notebook_build_with_embedded_figures(tmp_output_dir):
    """Build a full notebook with markdown + code + embedded image, validate."""
    import nbformat

    from spatial_explorer.agents.notebook_builder import NotebookBuilder

    # Write two tiny PNGs into the figures dir
    figures = tmp_output_dir / "figures"
    img_path_1 = figures / "fig1.png"
    img_path_2 = figures / "fig2.png"
    img_path_1.write_bytes(_make_tiny_png())
    img_path_2.write_bytes(_make_tiny_png())

    nb = NotebookBuilder(title="Integration Test Notebook")
    nb.add_markdown("# Spatial Analysis\n\nEvidence chain.")
    nb.add_setup_cell()
    nb.add_code("print('step 1')", outputs=["step 1\n"])
    nb.add_markdown("## Findings")
    nb.add_image_cell(str(img_path_1), caption="Figure 1")
    nb.add_image_cell(str(img_path_2), caption="Figure 2")

    out_path = tmp_output_dir / "main_notebook.ipynb"
    saved = nb.save(str(out_path))

    assert saved != "" and Path(saved).exists()
    # Strongest contract: nbformat.validate must accept the file
    with open(saved, encoding="utf-8") as f:
        loaded = nbformat.read(f, as_version=4)
    nbformat.validate(loaded)

    cells = loaded["cells"]
    # 1 markdown + 1 code (setup) + 1 code (step 1) + 1 markdown (findings)
    # + 2 markdown (image cells as base64 markdown)
    assert len(cells) == 6
    # Base64 image should actually have decodable PNG bytes
    img_cells = [c for c in cells if c["cell_type"] == "markdown"
                 and "base64," in c["source"]]
    assert len(img_cells) == 2
    first_b64 = img_cells[0]["source"].split("base64,")[1].split(")")[0]
    decoded = base64.b64decode(first_b64)
    assert decoded.startswith(b"\x89PNG")


def test_notebook_build_empty_run_still_valid(tmp_output_dir):
    """Zero cells added → save still emits a valid (if empty) notebook."""
    import nbformat

    from spatial_explorer.agents.notebook_builder import NotebookBuilder

    nb = NotebookBuilder()
    out_path = tmp_output_dir / "empty.ipynb"
    saved = nb.save(str(out_path))

    assert saved != "" and Path(saved).exists()
    with open(saved, encoding="utf-8") as f:
        loaded = nbformat.read(f, as_version=4)
    nbformat.validate(loaded)
    assert loaded["cells"] == []
    # Kernel metadata survived
    assert loaded["metadata"]["kernelspec"]["name"] == "python3"


def test_notebook_save_overwrites_nonexistent_parent(tmp_path):
    """save() creates missing parent directories."""
    from spatial_explorer.agents.notebook_builder import NotebookBuilder

    nb = NotebookBuilder()
    nb.add_markdown("# test")

    target = tmp_path / "does" / "not" / "exist" / "out.ipynb"
    saved = nb.save(str(target))

    assert saved != "" and Path(saved).exists()
    with open(saved, encoding="utf-8") as f:
        data = json.load(f)
    assert data["nbformat"] == 4
