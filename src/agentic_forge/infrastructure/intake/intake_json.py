"""Strict JSON parsing for System.Text.Json-compatible intake inputs, from intake.cs:151-156, 186-187."""

import json
from typing import Any


class _ObjectPairs(list[tuple[str, Any]]):
    """Preserve JSON object properties so duplicates can be rejected."""


def _constant(value: str) -> Any:
    raise ValueError(f"{value} is not valid JSON")


def parse(text: str) -> Any:
    """Parse strict JSON and reject lone surrogates/depths that System.Text.Json rejects."""

    def decode_pairs(item: Any) -> Any:
        if isinstance(item, _ObjectPairs):
            result: dict[str, Any] = {}
            for key, child in item:
                if key in result:
                    raise ValueError("duplicate property")
                result[key] = decode_pairs(child)
            return result
        if isinstance(item, list):
            return [decode_pairs(child) for child in item]
        return item

    value = decode_pairs(json.loads(text, object_pairs_hook=_ObjectPairs, parse_constant=_constant))

    def verify(item: Any, depth: int = 1) -> None:
        if isinstance(item, (dict, list)) and depth > 64:
            raise ValueError("maximum JSON depth exceeded")
        if isinstance(item, dict):
            for key, child in item.items():
                if _has_surrogate(key):
                    raise ValueError("lone surrogate")
                verify(child, depth + 1)
        elif isinstance(item, list):
            for child in item:
                verify(child, depth + 1)
        elif isinstance(item, str) and _has_surrogate(item):
            raise ValueError("lone surrogate")

    verify(value)
    return value


def _has_surrogate(value: str) -> bool:
    return any(0xD800 <= ord(character) <= 0xDFFF for character in value)


def read_labels(value: str) -> list[str]:
    """Read LABELS_JSON with JsonSerializer.Deserialize<string[]> semantics, from intake.cs:186-188."""
    if value == "":
        return []
    parsed = parse(value)
    if parsed is None:
        return []
    if not isinstance(parsed, list) or any(item is not None and not isinstance(item, str) for item in parsed):
        raise ValueError("LABELS_JSON must be a JSON string array")
    return ["" if item is None else item for item in parsed]
