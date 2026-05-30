"""Direct-mode generated-code syntax checks."""
from __future__ import annotations

from spatial_explorer.agents.analyst_agent import AnalystAgent


def test_validate_direct_code_syntax_accepts_valid_code():
    ok, message = AnalystAgent._validate_direct_code_syntax(
        "x = 1\nprint(x)\n"
    )

    assert ok is True
    assert message is None


def test_validate_direct_code_syntax_rejects_comment_only_code():
    ok, message = AnalystAgent._validate_direct_code_syntax(
        "# No code to fix - please provide the actual Python code\n"
    )

    assert ok is False
    assert "no executable code" in message


def test_validate_direct_code_syntax_reports_line_and_context():
    ok, message = AnalystAgent._validate_direct_code_syntax(
        "print('before')\n"
        "message = 'unterminated\n"
        "print('after')\n"
    )

    assert ok is False
    assert "SyntaxError" in message
    assert "line 2" in message
    assert "message = 'unterminated" in message
