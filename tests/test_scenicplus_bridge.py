from __future__ import annotations

import pytest

from spatial_explorer.bridges import python_bridge
from spatial_explorer.bridges.python_tools import scenicplus_bridge


def test_scenicplus_bridge_registers_project_isolated_python():
    registered = python_bridge.ENV_REGISTRY[scenicplus_bridge.ENV_NAME]["python_path"]

    assert registered == scenicplus_bridge.SCENICPLUS_PYTHON.as_posix()
    assert registered.endswith(".venvs/scenicplus/bin/python")


def test_scenicplus_bridge_smoke_import_when_venv_exists():
    if not scenicplus_bridge.SCENICPLUS_PYTHON.exists():
        pytest.skip("SCENIC+ isolated venv is not present on this host")

    result = scenicplus_bridge.smoke_test()

    assert result["status"] == "ok"
    assert result["result"]["status"] == "ok"
    assert result["result"]["version"] == "1.0a2"
