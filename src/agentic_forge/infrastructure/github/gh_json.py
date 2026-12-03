"""System.Text.Json-compatible parsing helpers, from GhJson.cs:11-51."""

import json
from typing import Any


class _Pairs(list[tuple[str, Any]]):
    pass


def _bad_constant(value: str) -> Any:
    raise ValueError(f"{value} is not JSON")


def _materialize(value: Any, depth: int = 1) -> Any:
    if isinstance(value, (_Pairs, list)) and depth > 64:
        raise ValueError("maximum JSON depth exceeded")
    if isinstance(value, _Pairs):
        result: dict[str, Any] = {}
        for key, child in value:
            if any(0xD800 <= ord(character) <= 0xDFFF for character in key):
                raise ValueError("lone surrogate")
            result[key] = _materialize(child, depth + 1)
        return result
    if isinstance(value, list):
        return [_materialize(child, depth + 1) for child in value]
    if isinstance(value, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise ValueError("lone surrogate")
    return value


def parse_values(output: str) -> list[Any] | None:
    """Parse adjacent top-level JSON values, from GhJson.cs:11-34."""
    output = output.encode("utf-8", errors="replace").decode("utf-8")
    decoder = json.JSONDecoder(object_pairs_hook=_Pairs, parse_constant=_bad_constant)
    values: list[Any] = []
    index = 0
    try:
        while index < len(output):
            while index < len(output) and output[index] in " \t\r\n":
                index += 1
            if index == len(output):
                break
            value, end = decoder.raw_decode(output, index)
            if end == index:
                return None
            values.append(_materialize(value))
            index = end
    except (ValueError, json.JSONDecodeError, RecursionError):
        return None
    return values


def parse_strings(output: str) -> list[str] | None:
    """Parse each value as a string, from GhJson.cs:37-50."""
    values = parse_values(output)
    if values is None or any(not isinstance(value, str) for value in values):
        return None
    return values


def text(element: Any, name: str) -> str | None:
    """Read a string property only, from GhJson.cs:53-56."""
    if isinstance(element, dict):
        value = element.get(name)
        return value if isinstance(value, str) else None
    return None
