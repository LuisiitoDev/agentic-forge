"""The .NET number and time parsing orchestrate.cs relies on: `Count` (:302-303), `IntEnv` (:305),
`double.Parse` (:960), `TryTime` and the time format (:275, 930-932, 944, 460), `string.Split(null)` (:977)."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from agentic_forge.domain.text import DOTNET_WHITESPACE, dotnet_trim
from agentic_forge.entrypoints.orchestrate.dotnet_errors import (
    ArgumentOutOfRangeException,
    FormatException,
    OverflowException,
)
from agentic_forge.entrypoints.orchestrate.results import decimal

INT32_MIN = -2_147_483_648
INT32_MAX = 2_147_483_647
LONG_MIN = -9_223_372_036_854_775_808
LONG_MAX = 9_223_372_036_854_775_807

# White space that the number parser skips around a value: U+0009..U+000D and U+0020 only (not U+0085, not U+00A0).
_NUMBER_WHITE = r"[\t-\r ]"
# `double.Parse(s, InvariantCulture)` is NumberStyles.Float | AllowThousands: white, a sign, digits with `,` group
# separators before the decimal point, a decimal point, an exponent, white; or `Infinity` / `NaN` in any case. A
# trailing NUL is ignored. Probed on .NET 10.
_DOUBLE = re.compile(
    _NUMBER_WHITE + r"*(?P<sign>[+-]?)"
    r"(?:(?P<inf>infinity)|(?P<nan>nan)|(?P<num>(?:[0-9][0-9,]*(?:\.[0-9]*)?|\.[0-9]+)(?:e[+-]?[0-9]+)?))"
    + _NUMBER_WHITE
    + r"*\0*",
    re.ASCII | re.IGNORECASE,
)
_TIME = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})Z", re.ASCII)


def count(raw: str) -> int:
    """`Orchestrator.Count`, orchestrate.cs:302-303: ASCII digits (or nothing) read as a long; more than a long
    holds saturates to `long.MaxValue`; anything else is 0. `\\z` is the true end of the text."""
    if re.fullmatch(r"[0-9]*", raw) is None:
        return 0
    if raw == "":
        return 0
    value = decimal(raw)
    return value if value <= LONG_MAX else LONG_MAX


def int_env(raw: str) -> int:
    """`Orchestrator.IntEnv`, orchestrate.cs:305: `int.Parse(raw.Trim(), InvariantCulture)`. A sign and white space
    around the digits are fine; an exponent, `_`, a decimal point or non-ASCII digits are a FormatException; outside
    Int32 is an OverflowException."""
    text = dotnet_trim(raw)
    match = re.fullmatch(r"([+-]?)([0-9]+)\0*", text)
    if match is None:
        raise FormatException(f"The input string '{text}' was not in a correct format.")
    value = decimal(match.group(2))
    if match.group(1) == "-":
        value = -value
    if value < INT32_MIN or value > INT32_MAX:
        raise OverflowException("Value was either too large or too small for an Int32.")
    return value


def parse_double(raw: str) -> float:
    """`double.Parse(raw, InvariantCulture)`, orchestrate.cs:960. Not trimmed first: the parser itself skips the
    white space it allows. `NaN`, `Infinity` and their signed forms are read in any case; a value beyond the double
    range is an infinity, not an error."""
    match = _DOUBLE.fullmatch(raw)
    if match is None:
        raise FormatException(f"The input string '{raw}' was not in a correct format.")
    sign = -1.0 if match.group("sign") == "-" else 1.0
    if match.group("inf") is not None:
        return sign * float("inf")
    if match.group("nan") is not None:
        return float("nan")
    return sign * float(match.group("num").replace(",", ""))


def try_time(text: str) -> datetime | None:
    """`Orchestrator.TryTime`, orchestrate.cs:930-932: `DateTime.TryParseExact(s, "yyyy'-'MM'-'dd'T'HH':'mm':'ss'Z'",
    InvariantCulture, AssumeUniversal | AdjustToUniversal)`. Every field has exactly its digits (ASCII), nothing
    else around it, and the date must exist. The result is UTC; None when `TryParseExact` returns false."""
    match = _TIME.fullmatch(text)
    if match is None:
        return None
    year, month, day, hour, minute, second = (int(group) for group in match.groups())
    try:
        return datetime(year, month, day, hour, minute, second, tzinfo=UTC)
    except ValueError:
        return None


def format_time(moment: datetime) -> str:
    """`ToString(TimeFormat, InvariantCulture)`, orchestrate.cs:275, 460, 944: whole seconds, `Z` suffix."""
    return (
        f"{moment.year:04d}-{moment.month:02d}-{moment.day:02d}"
        f"T{moment.hour:02d}:{moment.minute:02d}:{moment.second:02d}Z"
    )


def add_seconds(moment: datetime, seconds: float) -> datetime:
    """`DateTime.AddSeconds`, orchestrate.cs:944: an ArgumentOutOfRangeException when the result is before year 1."""
    try:
        return moment + timedelta(seconds=seconds)
    except OverflowError as error:
        raise ArgumentOutOfRangeException(
            "The added or subtracted value results in an un-representable DateTime."
        ) from error


def total_seconds(later: datetime, earlier: datetime) -> int:
    """`(long)(later - earlier).TotalSeconds`, orchestrate.cs:981, 983, 1045, 1081: the cast truncates toward zero."""
    return int((later - earlier).total_seconds())


def wrap_long(value: int) -> int:
    """C# `long` arithmetic is unchecked: a sum or an increment past the range wraps around."""
    return (value - LONG_MIN) % (1 << 64) + LONG_MIN


def split_whitespace(text: str) -> list[str]:
    """`text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries)`, orchestrate.cs:977: the separators are
    `char.IsWhiteSpace` characters."""
    parts: list[str] = []
    start: int | None = None
    for index, character in enumerate(text):
        if character in DOTNET_WHITESPACE:
            if start is not None:
                parts.append(text[start:index])
                start = None
        elif start is None:
            start = index
    if start is not None:
        parts.append(text[start:])
    return parts
