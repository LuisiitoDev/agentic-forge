"""Compact JSON writing equal to System.Text.Json's `JsonNode.ToJsonString()` with default options (intake.cs:91).

The escape set was checked against .NET 10 (InvariantGlobalization=true): the default `JavaScriptEncoder` escapes every
non-ASCII UTF-16 code unit and DEL as `\\uXXXX` with upper-case hex, the HTML-sensitive `" & ' + < >` and the backtick
as `\\uXXXX`, and keeps the short forms `\\\\ \\b \\t \\n \\f \\r`. `/` is not escaped.
"""

from typing import Any

_SHORT = {"\\": "\\\\", "\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}
_HTML = frozenset("\"&'+<>`")


def _code_unit(unit: int) -> str:
    return f"\\u{unit:04X}"


def _string(value: str) -> str:
    out = ['"']
    for character in value:
        short = _SHORT.get(character)
        if short is not None:
            out.append(short)
            continue
        point = ord(character)
        if point < 0x20 or point >= 0x7F or character in _HTML:
            data = character.encode("utf-16-be", "surrogatepass")
            out.extend(_code_unit(int.from_bytes(data[i : i + 2], "big")) for i in range(0, len(data), 2))
        else:
            out.append(character)
    out.append('"')
    return "".join(out)


def dumps(value: Any) -> str:
    """Write `value` (dict with str keys, list, str, int, bool or None) compactly, keys in insertion order."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return _string(value)
    if isinstance(value, dict):
        return "{" + ",".join(_string(key) + ":" + dumps(child) for key, child in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(dumps(child) for child in value) + "]"
    raise TypeError(f"cannot write {type(value).__name__} as JSON")
