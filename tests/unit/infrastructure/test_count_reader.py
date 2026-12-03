"""Checklist tests for CountReader, following layered C# Infrastructure."""

import pytest

from agentic_forge.infrastructure.agent_results import COUNT_NOT_INTEGER, read_count


@pytest.mark.parametrize(
    ("row", "raw", "digits", "refused"),
    [
        pytest.param("G1", None, None, True, id="G1"),
        pytest.param("G2", "", None, True, id="G2"),
        pytest.param("G3", "0", "0", False, id="G3"),
        pytest.param("G4", "3", "3", False, id="G4"),
        pytest.param("G5", "00003", "00003", False, id="G5"),
        pytest.param("G6", "12", "12", False, id="G6"),
        pytest.param("G7", "3 ", None, True, id="G7"),
        pytest.param("G8", " 3", None, True, id="G8"),
        pytest.param("G9", '"3"', None, True, id="G9"),
        pytest.param("G10", "-1", None, True, id="G10"),
        pytest.param("G11", "x1", None, True, id="G11"),
        pytest.param("G12", "3.0", None, True, id="G12"),
        pytest.param("G13", "1e3", None, True, id="G13"),
        pytest.param("G14", "+3", None, True, id="G14"),
        pytest.param("G15", "3\n", None, True, id="G15"),
        pytest.param("G16", "٣", None, True, id="G16"),
        pytest.param("G17", "３", None, True, id="G17"),
        pytest.param("G18", "   ", None, True, id="G18"),
        pytest.param("G19", "-0", None, True, id="G19"),
        pytest.param("G20", "9223372036854775808", "9223372036854775808", False, id="G20"),
        pytest.param("G21", "1" * 5000, "1" * 5000, False, id="G21"),
        pytest.param("G22", "x", None, True, id="G22"),
        pytest.param("G23", "x", None, True, id="G23"),
    ],
)
def test_count_reader_checklist(row: str, raw: str | None, digits: str | None, refused: bool) -> None:
    reading = read_count(raw)
    assert reading.digits == digits
    assert reading.is_refused is refused
    if refused:
        assert reading.refusal_code == COUNT_NOT_INTEGER
    else:
        assert reading.refusal_code is None
    if raw == "x":
        assert reading.digits is None
    if raw is None:
        assert reading.refusal_code == "count-not-integer"
    if raw == "x" and row == "G23":
        assert COUNT_NOT_INTEGER == "count-not-integer"
