"""Reading the agents' result comments: a line-for-line port of class Results, orchestrate.cs:66-187."""

from __future__ import annotations

import re
from collections.abc import Sequence

from agentic_forge.domain.text import dotnet_trim, ordinal_key
from agentic_forge.entrypoints.orchestrate.comment import Comment

# .NET's regex `\s`: \f \n \r \t \v, U+0085 and the Unicode separators (Zs, Zl, Zp). Python's own `\s` also matches
# U+001C..U+001F, which .NET's does not.
S = r"[\f\n\r\t\v\x85\x20\xa0  -     　]"


def _starts(line: str, pattern: str) -> bool:
    """`Regex.IsMatch(line, @"\\A(?:" + pattern + ")")`, orchestrate.cs:69."""
    return re.match(r"(?:" + pattern + r")", line) is not None


def _uncomment(value: str) -> str:
    """`Regex.Replace(v, @"\\s+#.*$", "")`, orchestrate.cs:71."""
    return re.sub(S + r"+#.*$", "", value)


def yaml_block(body: str) -> list[str]:
    """The lines of the first ```yaml fence of a comment body, orchestrate.cs:74-93. A second ```yaml line inside the
    fence does not end it: the C# checks for ```yaml before it checks for the closing ```."""
    output: list[str] = []
    inside = False
    for line in body.split("\n"):
        if line.startswith("```yaml"):
            inside = True
            continue
        if line.startswith("```"):
            if inside:
                break
            continue
        if inside:
            output.append(line)
    return output


def yaml_field(lines: Sequence[str], key: str) -> str:
    """Flat `key: value  # comment` scalar, empty if absent, orchestrate.cs:96-106."""
    for line in lines:
        if not line.startswith(key + ":"):
            continue
        value = re.sub(r"\A" + re.escape(key) + ":" + S + "*", "", line, count=1)
        value = _uncomment(value)
        return re.sub(r'^"|"$', "", value)
    return ""


def yaml_nested(lines: Sequence[str], parent: str, key: str) -> str:
    """`parent:` then an indented `key: value` scalar, orchestrate.cs:109-128. Leaving the parent does not end the
    search: a later `parent:` line enters it again."""
    in_parent = False
    for line in lines:
        if _starts(line, re.escape(parent) + ":" + S + "*$"):
            in_parent = True
            continue
        if in_parent and _starts(line, r"[^" + S[1:-1] + r"]"):
            in_parent = False
        if in_parent and _starts(line, S + "+" + re.escape(key) + ":"):
            value = re.sub(r"\A" + S + "+" + re.escape(key) + ":" + S + "*", "", line, count=1)
            return _uncomment(value)
    return ""


def _scalar(value: str) -> str:
    """orchestrate.cs:130-136."""
    value = dotnet_trim(_uncomment(value))
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return value


def yaml_list(lines: Sequence[str], key: str) -> list[str] | None:
    """`key:` then a block list (`  - a`, or `- a` at column 0) or a flow list (`key: [a, b]`), orchestrate.cs:141-176.
    Empty when the key is absent; None when the key is there but its value is neither."""
    output: list[str] = []
    inside = False
    for line in lines:
        match = re.match(r"\A" + re.escape(key) + ":(.*)$", line)
        if match is not None and not inside:
            rest = dotnet_trim(_uncomment(match.group(1)))
            if rest == "":
                inside = True
                continue
            if rest.startswith("[") and rest.endswith("]"):
                body = dotnet_trim(rest[1:-1])
                return [] if body == "" else [_scalar(item) for item in body.split(",")]
            return None
        if inside and _starts(line, S + "*-" + S):
            output.append(_scalar(re.sub(r"\A" + S + "*-" + S + "*", "", line, count=1)))
            continue
        if inside and _starts(line, S + "*$"):
            continue
        if inside and _starts(line, r"[^" + S[1:-1] + r"]"):
            break
        if inside:
            return None
    return output


def status(result: Comment) -> str:
    """orchestrate.cs:178."""
    return yaml_field(yaml_block(result.body), "status")


def tasks(result: Comment, key: str) -> str:
    """orchestrate.cs:180."""
    return yaml_nested(yaml_block(result.body), "tasks", key)


def decimal(digits: str) -> int:
    """The exact value of ASCII decimal digits of any length, as `BigInteger.Parse` gives it. Python's `int()` refuses
    strings over 4300 digits, so the digits are read in chunks."""
    value = 0
    for start in range(0, len(digits), 1000):
        chunk = digits[start : start + 1000]
        value = value * 10 ** len(chunk) + int(chunk)
    return value


def as_count(value: str | None) -> int:
    """`BigInteger` of an ASCII decimal, else 0, orchestrate.cs:182-183. `\\z` is the true end: no trailing `\\n`."""
    text = value or ""
    return decimal(text) if re.fullmatch(r"[0-9]+", text) else 0


def fresh(created_at: str, run_started_at: str) -> bool:
    """`string.CompareOrdinal(createdAt, runStartedAt) >= 0`, orchestrate.cs:186."""
    return ordinal_key(created_at) >= ordinal_key(run_started_at)
