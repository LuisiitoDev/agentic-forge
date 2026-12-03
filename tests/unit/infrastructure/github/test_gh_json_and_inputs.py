"""Shared parsing and validation checklist probes."""

import pytest

from agentic_forge.infrastructure.github.gh_inputs import is_label, is_login, is_repository, is_sha
from agentic_forge.infrastructure.github.gh_json import parse_strings, parse_values, text


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("octocat", True),
        ("a-b_c", True),
        ("forge-app[bot]", True),
        ("a[bot]b", True),
        ("", False),
        ("-x", False),
        ("_x", False),
        ("[bot]", False),
        ("a/b", False),
        ("a b", False),
        ("a?b", False),
        ("a..b", False),
        ("x" * 101, False),
    ],
)
def test_login_rules(raw: str, expected: bool) -> None:
    assert is_login(raw) is expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("octo/target", True),
        ("./x", True),
        ("x/.", True),
        ("-/x", True),
        ("octo/../x", False),
        ("octo/target/extra", False),
        ("x" * 201, False),
    ],
)
def test_repository_rules(raw: str, expected: bool) -> None:
    assert is_repository(raw) is expected


@pytest.mark.parametrize(
    "raw,expected",
    [("a" * 40, True), ("a" * 64, True), ("A" * 40, False), ("a" * 39, False), ("a" * 65, False), (None, False)],
)
def test_sha_rules(raw: str | None, expected: bool) -> None:
    assert is_sha(raw) is expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("forge", True),
        ("state: x; $(rm -rf /)", True),
        ("a/b c?d", True),
        ('needs: "x" --help', True),
        ("", False),
        ("   ", False),
        (".", False),
        ("..", False),
        ("a\nb", False),
        ("a\x00b", False),
        ("x" * 101, False),
    ],
)
def test_label_rules(raw: str, expected: bool) -> None:
    assert is_label(raw) is expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("", []),
        ("  \n", []),
        ('"a"\n{"x":2}', ["a", {"x": 2}]),
        ('"a"\n{', None),
        ("not json", None),
        ('"a" junk', None),
        ('{"x":1,"x":2}', [{"x": 2}]),
        ('"\\ud800"', None),
        ("{" + '"x":' + "[" * 65 + "0" + "]" * 65 + "}", None),
    ],
)
def test_multiple_json_values_and_strictness(raw: str, expected: object) -> None:
    assert parse_values(raw) == expected


def test_parse_strings_and_text_wrong_types() -> None:
    assert parse_strings('"x"\n"y"') == ["x", "y"]
    assert parse_strings('"x"\n1') is None
    assert text({"name": None}, "name") is None
    assert text({"name": 1}, "name") is None
    assert text({"name": "x"}, "name") == "x"
