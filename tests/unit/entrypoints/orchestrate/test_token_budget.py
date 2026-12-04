"""FORGE_TOKEN_BUDGET, orchestrate.cs:1031-1038."""

from __future__ import annotations

import pytest

from agentic_forge.entrypoints.orchestrate.token_budget import token_budget


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param("", 3300, id="empty"),
        pytest.param(None, 3300, id="none"),
        pytest.param("x", 3300, id="text"),
        pytest.param("30", 30, id="small"),
        pytest.param(" 60 ", 60, id="trimmed"),
        pytest.param("30\n", 30, id="newline-trimmed"),
        pytest.param("30\r", 30, id="cr-trimmed"),
        pytest.param("\u00a030\u00a0", 30, id="nbsp-trimmed"),
        pytest.param("\x1c30", 3300, id="u001c-not-trimmed"),
        pytest.param("3\n0", 3300, id="inner-newline"),
        pytest.param("0", 0, id="zero"),
        pytest.param("3300", 3300, id="at-the-cap"),
        pytest.param("3301", 3300, id="over-the-cap"),
        pytest.param("99999", 3300, id="far-over"),
        pytest.param("-5", 3300, id="minus"),
        pytest.param("+5", 3300, id="plus"),
        pytest.param("5.0", 3300, id="decimal"),
        pytest.param("\u0663\u0660", 3300, id="arabic-indic-digits"),
        pytest.param("\uff13\uff10", 3300, id="fullwidth-digits"),
        pytest.param("9223372036854775807", 3300, id="int64-max"),
        pytest.param("9" * 20, 3300, id="beyond-int64"),
        pytest.param("0" * 23 + "30", 30, id="leading-zeros-over-19-digits"),
        pytest.param("0" * 5000 + "30", 30, id="leading-zeros-over-4300-digits"),
        pytest.param("9" * 5000, 3300, id="over-4300-digits"),
    ],
)
def test_token_budget(raw: str | None, expected: int) -> None:
    assert token_budget(raw) == expected
