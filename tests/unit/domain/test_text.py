"""Tests for .NET-compatible text behavior in the layered path rules."""

from agentic_forge.domain.text import (
    DOTNET_WHITESPACE,
    dotnet_trim,
    invariant_lower,
    remove_dotnet_whitespace,
)


def test_dotnet_whitespace_set_and_removal() -> None:
    assert "\x1c" not in DOTNET_WHITESPACE
    assert "\x1f" not in DOTNET_WHITESPACE
    assert dotnet_trim("\x1fsrc/a\x1f") == "\x1fsrc/a\x1f"
    assert remove_dotnet_whitespace("a\u00a0b\x1fc") == "ab\x1fc"
    assert invariant_lower("ΑΣ") == "ασ"
