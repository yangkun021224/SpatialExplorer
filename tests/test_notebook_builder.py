#!/usr/bin/env python3
"""Unit tests for NotebookBuilder — no LLM API required.

Run:
  PYTHONUTF8=1 PYTHONPATH="src;vendored" python tests/test_notebook_builder.py
"""
import json
import os
import sys
import tempfile

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for p in [os.path.join(PROJECT_ROOT, "src"), os.path.join(PROJECT_ROOT, "vendored")]:
    if p not in sys.path:
        sys.path.insert(0, p)

from spatial_explorer.agents.notebook_builder import NotebookBuilder


def _src(cell):
    """Get cell source as a single string (nbformat serializes as list of lines)."""
    s = cell["source"]
    return "".join(s) if isinstance(s, list) else s


def test_basic_creation():
    """Markdown + code cells with outputs produce valid nbformat v4."""
    nb = NotebookBuilder("Test Notebook")
    nb.add_markdown("# Hello World\n\nThis is a test notebook.")
    nb.add_code("import numpy as np\nprint(np.__version__)", outputs=["1.26.0\n"])
    nb.add_code("x = 2 + 2\nprint(x)", outputs=["4\n"])

    assert nb.cell_count == 3, f"Expected 3 cells, got {nb.cell_count}"

    with tempfile.TemporaryDirectory() as td:
        path = nb.save(os.path.join(td, "test.ipynb"))
        assert path and os.path.exists(path), "Notebook file not written"

        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        assert data["nbformat"] == 4
        assert len(data["cells"]) == 3

        # Cell 0: markdown
        assert data["cells"][0]["cell_type"] == "markdown"
        assert "Hello World" in _src(data["cells"][0])

        # Cell 1: code with output
        assert data["cells"][1]["cell_type"] == "code"
        assert len(data["cells"][1]["outputs"]) == 1

        # Cell 2: code with output
        assert data["cells"][2]["cell_type"] == "code"

    print("PASSED: test_basic_creation")


def test_setup_cell():
    """add_setup_cell() produces a code cell with standard imports + seeds."""
    nb = NotebookBuilder()
    nb.add_setup_cell()

    assert nb.cell_count == 1

    with tempfile.TemporaryDirectory() as td:
        path = nb.save(os.path.join(td, "setup.ipynb"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        src = _src(data["cells"][0])
        assert "import scanpy" in src
        assert "import squidpy" in src
        assert "import numpy" in src

        # Reproducibility: deterministic seeding must be present so that
        # strict replay reproduces stochastic results bit-exactly.
        assert "random.seed(42)" in src
        assert "np.random.seed(42)" in src
        assert "torch.manual_seed(42)" in src
        assert "PYTHONHASHSEED" in src
        assert "CUBLAS_WORKSPACE_CONFIG" in src
        assert "cudnn.deterministic" in src
        # Stronger torch determinism (catches STAGATE GAT non-determinism).
        # warn_only=True so a missing deterministic alt warns instead of crashing.
        assert "use_deterministic_algorithms(True, warn_only=True)" in src

    print("PASSED: test_setup_cell")


def test_setup_cell_custom_seed():
    """add_setup_cell(seed=7) threads the seed value into every seed call."""
    nb = NotebookBuilder()
    nb.add_setup_cell(seed=7)

    with tempfile.TemporaryDirectory() as td:
        path = nb.save(os.path.join(td, "seed7.ipynb"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        src = _src(data["cells"][0])
        assert "random.seed(7)" in src
        assert "np.random.seed(7)" in src
        assert "torch.manual_seed(7)" in src
        assert "PYTHONHASHSEED', '7'" in src

    print("PASSED: test_setup_cell_custom_seed")


def test_setup_cell_env_vars_before_torch():
    """CUBLAS_WORKSPACE_CONFIG / PYTHONHASHSEED must be set BEFORE torch loads.

    Otherwise CUDA grabs a non-deterministic workspace at import time and
    later torch.use_deterministic_algorithms calls fail with RuntimeError.
    """
    nb = NotebookBuilder()
    nb.add_setup_cell()
    with tempfile.TemporaryDirectory() as td:
        path = nb.save(os.path.join(td, "env_first.ipynb"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        src = _src(data["cells"][0])
    env_idx = src.find("CUBLAS_WORKSPACE_CONFIG")
    torch_idx = src.find("import torch")
    assert env_idx != -1 and torch_idx != -1, "expected both lines present"
    assert env_idx < torch_idx, (
        f"CUBLAS_WORKSPACE_CONFIG ({env_idx}) must appear before "
        f"`import torch` ({torch_idx}) for CUDA determinism"
    )
    print("PASSED: test_setup_cell_env_vars_before_torch")


def test_setup_cell_with_data():
    """add_setup_cell(data_path=...) includes adata loading."""
    nb = NotebookBuilder()
    nb.add_setup_cell(data_path="data/test.h5ad")

    with tempfile.TemporaryDirectory() as td:
        path = nb.save(os.path.join(td, "with_data.ipynb"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        src = _src(data["cells"][0])
        assert "sc.read" in src
        assert "data/test.h5ad" in src

    print("PASSED: test_setup_cell_with_data")


def test_empty_notebook():
    """An empty notebook saves without error."""
    nb = NotebookBuilder()
    assert nb.cell_count == 0

    with tempfile.TemporaryDirectory() as td:
        path = nb.save(os.path.join(td, "empty.ipynb"))
        assert path and os.path.exists(path)

        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        assert data["nbformat"] == 4
        assert len(data["cells"]) == 0

    print("PASSED: test_empty_notebook")


def test_save_failure_returns_empty():
    """Invalid path returns '' instead of raising."""
    nb = NotebookBuilder()
    nb.add_markdown("test")
    # Use a path that cannot be created on any OS (NUL device on Windows,
    # /dev/null on Unix — both are files, not directories)
    bad_path = os.path.join(os.devnull, "subdir", "test.ipynb")
    path = nb.save(bad_path)
    assert path == "", f"Expected '' on failure, got {path!r}"
    print("PASSED: test_save_failure_returns_empty")


def test_multiple_outputs():
    """A code cell can have multiple output streams."""
    nb = NotebookBuilder()
    nb.add_code("print('a')\nprint('b')", outputs=["a\n", "b\n"])

    with tempfile.TemporaryDirectory() as td:
        path = nb.save(os.path.join(td, "multi.ipynb"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        assert len(data["cells"][0]["outputs"]) == 2

    print("PASSED: test_multiple_outputs")


def test_code_without_outputs():
    """A code cell with no outputs has empty outputs list."""
    nb = NotebookBuilder()
    nb.add_code("x = 42")

    with tempfile.TemporaryDirectory() as td:
        path = nb.save(os.path.join(td, "no_out.ipynb"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        assert data["cells"][0]["outputs"] == []

    print("PASSED: test_code_without_outputs")


def test_image_cell():
    """add_image_cell() embeds base64 PNG in a markdown cell."""
    nb = NotebookBuilder()

    # Create a tiny 1x1 red PNG (smallest valid PNG)
    import base64, struct, zlib
    def _mini_png():
        sig = b"\x89PNG\r\n\x1a\n"
        ihdr_data = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
        ihdr_crc = struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF)
        ihdr = struct.pack(">I", 13) + b"IHDR" + ihdr_data + ihdr_crc
        raw = zlib.compress(b"\x00\xff\x00\x00")
        idat = struct.pack(">I", len(raw)) + b"IDAT" + raw
        idat += struct.pack(">I", zlib.crc32(b"IDAT" + raw) & 0xFFFFFFFF)
        iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
        return sig + ihdr + idat + iend

    with tempfile.TemporaryDirectory() as td:
        img_path = os.path.join(td, "test.png")
        with open(img_path, "wb") as f:
            f.write(_mini_png())

        nb.add_image_cell(img_path, "Test image caption")
        assert nb.cell_count == 1

        path = nb.save(os.path.join(td, "img.ipynb"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        src = _src(data["cells"][0])
        assert "data:image/png;base64," in src
        assert "Test image caption" in src

    print("PASSED: test_image_cell")


def test_image_cell_missing_file():
    """add_image_cell() silently skips if file does not exist."""
    nb = NotebookBuilder()
    nb.add_image_cell("/nonexistent/path/to/image.png", "Missing")
    assert nb.cell_count == 0
    print("PASSED: test_image_cell_missing_file")


def test_embed_images_from_notebook():
    """embed_images_from_notebook() extracts image/png outputs from a sub-notebook."""
    import base64

    with tempfile.TemporaryDirectory() as td:
        # Create a fake sub-notebook with 2 image outputs
        fake_b64 = base64.b64encode(b"fake_png_data").decode("utf-8")
        sub_nb = {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {},
            "cells": [
                {
                    "cell_type": "code",
                    "source": "plt.plot([1,2,3])",
                    "metadata": {},
                    "outputs": [
                        {
                            "output_type": "display_data",
                            "data": {"image/png": fake_b64, "text/plain": "<Figure>"},
                            "metadata": {},
                        }
                    ],
                },
                {
                    "cell_type": "code",
                    "source": "plt.scatter(x,y)",
                    "metadata": {},
                    "outputs": [
                        {"output_type": "stream", "name": "stdout", "text": "done\n"},
                        {
                            "output_type": "display_data",
                            "data": {"image/png": fake_b64},
                            "metadata": {},
                        },
                    ],
                },
                {
                    "cell_type": "code",
                    "source": "x = 1",
                    "metadata": {},
                    "outputs": [],
                },
            ],
        }
        sub_path = os.path.join(td, "sub.ipynb")
        with open(sub_path, "w", encoding="utf-8") as f:
            json.dump(sub_nb, f)

        nb = NotebookBuilder()
        count = nb.embed_images_from_notebook(sub_path, caption_prefix="Step 1")
        assert count == 2, f"Expected 2 images, got {count}"
        assert nb.cell_count == 2

        # Save and verify content
        path = nb.save(os.path.join(td, "main.ipynb"))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        src0 = "".join(data["cells"][0]["source"]) if isinstance(data["cells"][0]["source"], list) else data["cells"][0]["source"]
        assert "data:image/png;base64," in src0
        assert "Step 1" in src0

    print("PASSED: test_embed_images_from_notebook")


def test_embed_images_missing_notebook():
    """embed_images_from_notebook() returns 0 for missing file."""
    nb = NotebookBuilder()
    count = nb.embed_images_from_notebook("/nonexistent/notebook.ipynb")
    assert count == 0
    assert nb.cell_count == 0
    print("PASSED: test_embed_images_missing_notebook")


if __name__ == "__main__":
    test_basic_creation()
    test_setup_cell()
    test_setup_cell_custom_seed()
    test_setup_cell_env_vars_before_torch()
    test_setup_cell_with_data()
    test_empty_notebook()
    test_save_failure_returns_empty()
    test_multiple_outputs()
    test_code_without_outputs()
    test_image_cell()
    test_image_cell_missing_file()
    test_embed_images_from_notebook()
    test_embed_images_missing_notebook()
    print(f"\nAll {13} NotebookBuilder tests PASSED")
