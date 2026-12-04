"""JSON writer compatibility tests for System.Text.Json output."""

import pytest

from agentic_forge.infrastructure.json.dotnet_json_writer import dumps


def test_writer_dotnet_escaping_golden() -> None:
    value = "a\"b\\c/d&e'f+g<h>i`j\x01k\b\t\n\f\r\x7fé\u2028😀~"
    assert dumps({"x": value, "n": 7}) == (
        '{"x":"a\\u0022b\\\\c/d\\u0026e\\u0027f\\u002Bg\\u003Ch\\u003Ei\\u0060j'
        '\\u0001k\\b\\t\\n\\f\\r\\u007F\\u00E9\\u2028\\uD83D\\uDE00~","n":7}'
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param('"', r"\u0022", id="quote"),
        pytest.param("&", r"\u0026", id="ampersand"),
        pytest.param("'", r"\u0027", id="apostrophe"),
        pytest.param("+", r"\u002B", id="plus"),
        pytest.param("<", r"\u003C", id="less-than"),
        pytest.param(">", r"\u003E", id="greater-than"),
        pytest.param("`", r"\u0060", id="backtick"),
        pytest.param("/", "/", id="slash"),
        pytest.param("é", r"\u00E9", id="non-ascii"),
        pytest.param("\x7f", r"\u007F", id="del"),
        pytest.param(r"\u00e9", r"\\u00e9", id="literal-unicode-escape"),
        pytest.param("\b", r"\b", id="backspace"),
        pytest.param("\t", r"\t", id="tab"),
        pytest.param("\n", r"\n", id="newline"),
        pytest.param("\f", r"\f", id="form-feed"),
        pytest.param("\r", r"\r", id="carriage-return"),
    ],
)
def test_writer_escape(value: str, expected: str) -> None:
    assert expected in dumps({"x": value})


def test_writer_keeps_a_trailing_backslash_valid() -> None:
    # A value ending in a backslash must not turn its closing quote into ".
    assert dumps({"a\\": "x\\"}) == '{"a\\\\":"x\\\\"}'


def test_writer_values_and_order() -> None:
    assert dumps({"b": None, "a": [True, False, 9223372036854775807], "c": {}}) == (
        '{"b":null,"a":[true,false,9223372036854775807],"c":{}}'
    )


def test_writer_refuses_a_float() -> None:
    with pytest.raises(TypeError):
        dumps({"x": 1.5})
