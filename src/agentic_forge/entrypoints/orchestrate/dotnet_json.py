"""Reading a stream of JSON values the way orchestrate.cs does (`CommentsOf`, :393-410, and `Text`, :389-391):
`Utf8JsonReader` with `AllowMultipleValues`, one `JsonDocument.ParseValue` per value.

Probed against .NET 10: a duplicate property keeps the last value; a lone surrogate escape in a string is accepted
by the parser and fails only when that string is read (an InvalidOperationException, which `Run` does not catch);
nesting deeper than 64, `NaN`, `Infinity`, comments, trailing commas and a number that runs into the next token
(`01`, `1"a"`) are syntax errors, whose .NET type is `JsonReaderException`."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

from agentic_forge.entrypoints.orchestrate.dotnet_errors import InvalidOperationException, JsonReaderException

_JSON_WHITE = " \t\r\n"
_MAX_DEPTH = 64


class _Number:
    """A JSON number. Its value is never read, so it is not converted: Python's `int` refuses over 4300 digits."""


def _number(_text: str) -> _Number:
    return _Number()


def _constant(name: str) -> Any:
    raise JsonReaderException(f"'{name[0]}' is an invalid start of a value.")


_DECODER = json.JSONDecoder(parse_int=_number, parse_float=_number, parse_constant=_constant)


def _check_depth(value: Any, depth: int) -> None:
    """The reader's MaxDepth of 64: a 65th level of arrays or objects is refused wherever it is."""
    if isinstance(value, dict):
        children: Any = value.values()
    elif isinstance(value, list):
        children = value
    else:
        return
    if depth > _MAX_DEPTH:
        raise JsonReaderException(f"The maximum configured depth of {_MAX_DEPTH} has been exceeded.")
    for child in children:
        _check_depth(child, depth + 1)


def read_values(text: str) -> Iterator[Any]:
    """The JSON values of `text`, one after another, each parsed only when asked for (so an earlier value is handled
    before a later syntax error is found, as in the C# loop). Objects are dicts, arrays lists, strings str, numbers
    an opaque object, `true`/`false`/`null` bool/None. A syntax error raises JsonReaderException."""
    index = 0
    length = len(text)
    while True:
        while index < length and text[index] in _JSON_WHITE:
            index += 1
        if index >= length:
            return
        try:
            value, end = _DECODER.raw_decode(text, index)
        except json.JSONDecodeError as error:
            raise JsonReaderException(error.msg) from error
        except RecursionError as error:
            raise JsonReaderException("The maximum configured depth has been exceeded.") from error
        if isinstance(value, _Number) and end < length and text[end] not in _JSON_WHITE:
            raise JsonReaderException(f"'{text[end]}' is an invalid end of a number. Expected a delimiter.")
        _check_depth(value, 1)
        index = end
        yield value


def get_string(value: str) -> str:
    """`JsonElement.GetString()`: a string with an unpaired surrogate cannot be read as UTF-16 text."""
    if any(0xD800 <= ord(character) <= 0xDFFF for character in value):
        raise InvalidOperationException("Cannot read invalid UTF-16 JSON text as string.")
    return value
