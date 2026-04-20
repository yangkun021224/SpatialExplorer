"""Shared fixtures for Phase 5.x integration tests.

All tests under ``tests/integration/`` are marked with ``@pytest.mark.integration``
(auto-applied by this conftest). Run with::

    pytest tests/integration/ -m integration

or exclude from fast runs::

    pytest tests/ -m "not integration"

The fixtures here provide:
  - ``real_tools_json_path``: the real registry path (tests may load it)
  - ``synthetic_adata_small``: minimal Visium-shaped AnnData (100 x 50)
  - ``tmp_output_dir``: scratch output dir
  - ``mock_llm_sequence``: deterministic mock LLM that yields pre-crafted
    dict responses in order

Integration tests never hit real LLM APIs, but DO exercise real parsers,
real tools.json, and real Jupyter/nbformat where relevant.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pytest


_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def pytest_collection_modifyitems(config, items):
    """Auto-tag every test in this directory with the 'integration' marker."""
    for item in items:
        if "tests/integration/" in item.nodeid.replace("\\", "/"):
            item.add_marker(pytest.mark.integration)


@pytest.fixture(scope="session")
def real_tools_json_path() -> str:
    """Absolute path to the production tools.json (read-only in tests)."""
    path = _PROJECT_ROOT / "src" / "spatial_explorer" / "tool_registry" / "tools.json"
    assert path.exists(), f"tools.json not found at {path}"
    return str(path)


@pytest.fixture(scope="session")
def _synthetic_adata_base():
    """Session-scoped base synthetic adata. Tests MUST not mutate."""
    return _build_synthetic_adata()


@pytest.fixture
def synthetic_adata_small(_synthetic_adata_base):
    """Function-scoped copy of the session-cached synthetic adata.

    Sized at 1500 spots x 150 genes — clears min_spots=1000 thresholds on
    most spatial_domain_detection tools while keeping Moran's I / HVG
    selection under ~4s per call.

    Schema mirrors squidpy Visium output:
      - ``obsm["spatial"]`` : (n_obs, 2) float pixel coordinates
      - ``uns["spatial"][lib_id]["images"]["hires"]`` : 32x32x3 float RGB
      - ``uns["spatial"][lib_id]["scalefactors"]`` : standard keys
    """
    return _synthetic_adata_base.copy()


def _build_synthetic_adata():
    import anndata as ad
    import pandas as pd

    rng = np.random.default_rng(42)
    n_obs, n_vars = 1500, 150
    X = rng.poisson(3.0, size=(n_obs, n_vars)).astype(np.float32)

    obs = pd.DataFrame(
        {"in_tissue": np.ones(n_obs, dtype=int)},
        index=[f"spot_{i:04d}" for i in range(n_obs)],
    )
    var = pd.DataFrame(index=[f"gene_{i:03d}" for i in range(n_vars)])

    adata = ad.AnnData(X=X, obs=obs, var=var)
    adata.obsm["spatial"] = rng.uniform(0, 1000, size=(n_obs, 2)).astype(np.float32)

    hires = rng.random((32, 32, 3)).astype(np.float64)
    adata.uns["spatial"] = {
        "LIB": {
            "images": {"hires": hires},
            "scalefactors": {
                "spot_diameter_fullres": 50.0,
                "tissue_hires_scalef": 0.1,
                "tissue_lowres_scalef": 0.05,
            },
        }
    }
    return adata


@pytest.fixture
def tmp_output_dir(tmp_path) -> Path:
    """Standard output directory structure under pytest's tmp_path."""
    out = tmp_path / "outputs" / "integration_run"
    (out / "data").mkdir(parents=True)
    (out / "figures").mkdir()
    (out / "csv").mkdir()
    (out / "sub_notebooks").mkdir()
    return out


class _MockLLMSequence:
    """Callable that returns pre-crafted dict responses in order.

    Matches the (messages, max_tokens=…, temperature=…) signature used across
    the agents package. Exhausting the sequence raises RuntimeError so test
    setup bugs surface loudly rather than silently returning None.
    """

    def __init__(self, responses: Iterable[dict]):
        self._responses = list(responses)
        self._idx = 0
        self.calls: list[dict] = []  # messages per call, for assertions

    def __call__(self, messages, max_tokens=500, temperature=0.0, **_kw):
        self.calls.append({"messages": messages, "max_tokens": max_tokens,
                           "temperature": temperature})
        if self._idx >= len(self._responses):
            raise RuntimeError(
                f"_MockLLMSequence exhausted after {self._idx} calls; "
                f"test asked for one more — add another response or "
                f"assert fewer calls."
            )
        resp = self._responses[self._idx]
        self._idx += 1
        return resp

    @property
    def call_count(self) -> int:
        return self._idx


@pytest.fixture
def mock_llm_sequence():
    """Factory: ``mock_llm_sequence([resp1, resp2, ...])`` → _MockLLMSequence."""

    def _factory(responses: Iterable[dict]) -> _MockLLMSequence:
        return _MockLLMSequence(responses)

    return _factory
