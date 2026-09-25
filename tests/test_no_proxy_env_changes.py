"""The code never removes or overrides a proxy environment variable.

The machine's network egress (proxy chain) is configured by the user and must be inherited as is. A helper in
llm_utils once dropped a socks ALL_PROXY from the process when socksio was missing; it was removed on 2026-09-25.
"""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
PATTERN = re.compile(
    r"(environ\.pop\(|environ\.setdefault\(|environ\[[^\]]*\]\s*=|del\s+os\.environ\[|putenv\(|unsetenv\()"
    r"[^\n]*(proxy|PROXY)")


def test_no_source_file_touches_proxy_variables():
    hits = []
    for f in SRC.rglob("*.py"):
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if PATTERN.search(line):
                hits.append(f"{f.relative_to(SRC)}:{n}: {line.strip()}")
    assert not hits, "proxy variables must be inherited unchanged:\n" + "\n".join(hits)


def test_the_llm_path_no_longer_calls_a_proxy_helper():
    text = (SRC / "spatial_explorer/agents/llm_utils.py").read_text(encoding="utf-8")
    assert "_disable_unavailable_socks_proxy" not in text
