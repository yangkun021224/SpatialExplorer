"""Smoke test: verify claude execution mode is available.

Tests:
1. claude_agent_sdk importable
2. ANTHROPIC_API_KEY available
3. CellVoyager ClaudeJupyterExecutor importable (from vendored/)
4. ANTHROPIC_BASE_URL set
"""
import os
import sys
import pytest
from pathlib import Path
from dotenv import load_dotenv

_root = Path(__file__).resolve().parent.parent
load_dotenv(_root / ".env.local", override=True)

# AUTH_TOKEN -> API_KEY mapping
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]

# Ensure vendored/ is on path
_vendored = _root / "vendored"
if _vendored.is_dir() and str(_vendored) not in sys.path:
    sys.path.insert(0, str(_vendored))


def test_claude_agent_sdk_importable():
    """Verify claude_agent_sdk is importable."""
    import claude_agent_sdk
    assert hasattr(claude_agent_sdk, "__version__")
    print(f"claude_agent_sdk {claude_agent_sdk.__version__} OK")


def test_anthropic_api_key_available():
    """Verify ANTHROPIC_API_KEY is set."""
    key = os.getenv("ANTHROPIC_API_KEY")
    assert key is not None, "ANTHROPIC_API_KEY not set (check .env.local)"
    assert len(key) > 10, f"ANTHROPIC_API_KEY too short: {len(key)} chars"
    print(f"ANTHROPIC_API_KEY: {key[:8]}...")


def test_claude_executor_importable():
    """Verify CellVoyager ClaudeJupyterExecutor is importable from vendored/."""
    from cellvoyager.execution.claude import ClaudeJupyterExecutor
    assert ClaudeJupyterExecutor is not None
    print("ClaudeJupyterExecutor import OK")


def test_anthropic_base_url_set():
    """Verify ANTHROPIC_BASE_URL is set."""
    url = os.getenv("ANTHROPIC_BASE_URL")
    assert url is not None, "ANTHROPIC_BASE_URL not set"
    assert "anthropic" in url or "autodl" in url, f"Unexpected base URL: {url}"
    print(f"ANTHROPIC_BASE_URL: {url}")
