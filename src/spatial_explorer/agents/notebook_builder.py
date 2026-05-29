"""NotebookBuilder: programmatic Jupyter notebook construction.

Wraps nbformat v4 to build an .ipynb cell-by-cell.  Used by the
Orchestrator to record the full evidence chain of an analysis run.
"""
from __future__ import annotations

import os
import textwrap


def _nb():
    """Lazy import nbformat (transitive dep via jupyter_client)."""
    import nbformat
    return nbformat


class NotebookBuilder:
    """Builds a Jupyter notebook cell-by-cell.

    Usage::

        nb = NotebookBuilder("My Analysis")
        nb.add_markdown("# Title")
        nb.add_code("print('hello')", outputs=["hello"])
        nb.add_setup_cell()
        path = nb.save("output/analysis.ipynb")
    """

    def __init__(self, title: str = "SpatialExplorer Analysis"):
        nbformat = _nb()
        self._nb = nbformat.v4.new_notebook()
        self._nb.metadata.update({
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.12",
            },
        })
        self._title = title

    # ── Cell builders ───────────────────────────────────────────

    def add_markdown(self, text: str) -> None:
        """Append a markdown cell."""
        nbformat = _nb()
        cell = nbformat.v4.new_markdown_cell(source=text)
        self._nb.cells.append(cell)

    def add_code(
        self,
        source: str,
        outputs: list[str] | None = None,
    ) -> None:
        """Append a code cell with optional pre-attached stdout outputs."""
        nbformat = _nb()
        cell = nbformat.v4.new_code_cell(source=source)
        if outputs:
            for text in outputs:
                cell.outputs.append(
                    nbformat.v4.new_output(
                        output_type="stream",
                        name="stdout",
                        text=text,
                    )
                )
        self._nb.cells.append(cell)

    def add_setup_cell(self, data_path: str = "", seed: int = 42) -> None:
        """Add a standard setup cell with common imports + deterministic seeding.

        If *data_path* is provided, adds ``adata = sc.read(data_path)``.

        Global seeding (``random``, ``numpy``, optionally ``torch`` /
        ``tensorflow``) and ``PYTHONHASHSEED`` / ``CUBLAS_WORKSPACE_CONFIG``
        are written BEFORE any heavy import so strict-replay reruns of
        stochastic algorithms (GraphST, STAGATE, BANKSY, …) reproduce
        bit-exactly. ``CUBLAS_WORKSPACE_CONFIG`` must be set before
        torch loads CUDA — that is why env vars come first.
        """
        lines = [
            "import os",
            f"os.environ.setdefault('PYTHONHASHSEED', '{seed}')",
            "os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')",
            "",
            "import warnings",
            "warnings.filterwarnings('ignore')",
            "",
            "import random",
            f"random.seed({seed})",
            "import numpy as np",
            f"np.random.seed({seed})",
            "try:",
            "    import torch",
            f"    torch.manual_seed({seed})",
            "    if torch.cuda.is_available():",
            f"        torch.cuda.manual_seed_all({seed})",
            "    torch.backends.cudnn.deterministic = True",
            "    torch.backends.cudnn.benchmark = False",
            "    try:",
            "        torch.use_deterministic_algorithms(True, warn_only=True)",
            "    except (AttributeError, RuntimeError):",
            "        pass",
            "except ImportError:",
            "    pass",
            "try:",
            "    import tensorflow as tf",
            f"    tf.random.set_seed({seed})",
            "except ImportError:",
            "    pass",
            "",
            "import pandas as pd",
            "import scanpy as sc",
            "import squidpy as sq",
            "import matplotlib",
            "matplotlib.use('Agg')",
            "import matplotlib.pyplot as plt",
        ]
        if data_path:
            # Embed an explicit h5ad load so the notebook is self-contained on
            # replay. The agent run keeps adata in persistent kernel state, but
            # a fresh kernel needs an explicit read.
            lines += [
                "",
                f"adata = sc.read_h5ad(r'{data_path}')",
                "print(f'Loaded: {adata.n_obs} spots x {adata.n_vars} genes')",
            ]
        self.add_code("\n".join(lines))

    def embed_images_from_notebook(self, nb_path: str, caption_prefix: str = "") -> int:
        """Extract image/png outputs from a sub-notebook and embed as cells.

        Reads the notebook at *nb_path*, finds all cells with ``image/png``
        display outputs, and appends each as a base64 markdown cell.

        Returns the number of images embedded.  Never raises.
        """
        try:
            if not os.path.exists(nb_path):
                return 0
            import json
            with open(nb_path, encoding="utf-8") as f:
                data = json.load(f)

            count = 0
            for cell in data.get("cells", []):
                for out in cell.get("outputs", []):
                    img_data = out.get("data", {}).get("image/png")
                    if not img_data:
                        continue
                    # img_data is a base64 string (possibly with newlines)
                    b64 = img_data.replace("\n", "") if isinstance(img_data, str) else ""
                    if not b64:
                        continue
                    count += 1
                    label = f"{caption_prefix} — Figure {count}" if caption_prefix else f"Figure {count}"
                    md = f"![{label}](data:image/png;base64,{b64})\n\n*{label}*"
                    self.add_markdown(md)
            return count
        except Exception:
            return 0

    def add_image_cell(self, image_path: str, caption: str = "") -> None:
        """Embed an image as a base64 markdown cell for offline viewing.

        Silently skips if the file does not exist or exceeds 5 MB.
        """
        try:
            if not os.path.exists(image_path):
                return
            if os.path.getsize(image_path) > 5 * 1024 * 1024:
                return

            import base64
            with open(image_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode("utf-8")

            ext = os.path.splitext(image_path)[1].lower().lstrip(".")
            media_type = {"png": "image/png", "jpg": "image/jpeg",
                          "jpeg": "image/jpeg", "svg": "image/svg+xml"
                          }.get(ext, "image/png")

            alt = caption or os.path.basename(image_path)
            md = f"![{alt}](data:{media_type};base64,{img_b64})"
            if caption:
                md += f"\n\n*{caption}*"
            self.add_markdown(md)
        except Exception:
            pass  # never crash the caller

    # ── Persistence ─────────────────────────────────────────────

    def save(self, path: str) -> str:
        """Validate and write the notebook to *path*.

        Returns the absolute path on success, or ``""`` on failure.
        Never raises — caller can safely ignore errors.
        """
        try:
            nbformat = _nb()
            nbformat.validate(self._nb)
            abs_path = os.path.abspath(path)
            os.makedirs(os.path.dirname(abs_path), exist_ok=True)
            with open(abs_path, "w", encoding="utf-8") as f:
                nbformat.write(self._nb, f)
            return abs_path
        except Exception:
            return ""

    # ── Introspection ───────────────────────────────────────────

    @property
    def cell_count(self) -> int:
        return len(self._nb.cells)
