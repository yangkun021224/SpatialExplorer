from __future__ import annotations

import os

from scripts import smoke_test_all_tools as smoke


def test_parse_args_exposes_no_geoblock_skip_flag():
    args = smoke.parse_args(["--no-geoblock-skip"])

    assert args.no_geoblock_skip is True


def test_no_geoblock_skip_flag_sets_existing_runtime_env(monkeypatch):
    monkeypatch.delenv("SMOKE_NO_GEOBLOCK_SKIP", raising=False)
    args = smoke.parse_args(["--no-geoblock-skip"])

    smoke.apply_runtime_flags(args)

    assert os.environ["SMOKE_NO_GEOBLOCK_SKIP"] == "1"


def test_extract_api_url_prefers_explicit_ping_url():
    tool = {
        "ping_url": "https://example.test/current/ping",
        "base_url": "https://example.test/current",
        "import_statement": "import requests  # GET https://example.test/old",
        "code_template": "requests.get('https://example.test/old/code')",
    }

    assert smoke._extract_api_url(tool) == "https://example.test/current/ping"
