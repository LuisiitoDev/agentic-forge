"""LABELS_JSON parsing tests for System.Text.Json-compatible intake JSON."""

import json

import pytest

from agentic_forge.infrastructure.intake.intake_json import read_labels


def test_labels_json_reader() -> None:
    assert read_labels("") == []
    assert read_labels("null") == []
    assert read_labels('["forge",null,"blocked"]') == ["forge", "", "blocked"]


@pytest.mark.parametrize(
    "raw",
    ["not json", " ", "[1]", "{}", '["a",]', '["\\ud800"]', "[NaN]", '{"a":1,"a":2}'],
)
def test_labels_json_rejects_invalid_system_text_json_values(raw: str) -> None:
    with pytest.raises((ValueError, json.JSONDecodeError)):
        read_labels(raw)
