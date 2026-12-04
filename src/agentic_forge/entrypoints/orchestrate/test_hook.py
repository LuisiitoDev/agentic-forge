"""The FORGE_TEST hook of orchestrate.cs:1123-1157: one JSON request per stdin line, one `@@<json>` answer per line, so
the engine tests can call the pure functions directly."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any, TextIO

from agentic_forge.entrypoints.orchestrate import paths, results
from agentic_forge.entrypoints.orchestrate.comment import Comment
from agentic_forge.entrypoints.orchestrate.token_budget import token_budget
from agentic_forge.infrastructure.intake.intake_json import parse
from agentic_forge.infrastructure.json.dotnet_json_writer import dumps

_LONG_MAX = 9_223_372_036_854_775_807


def _as_long(value: int) -> int:
    """The `(long)` cast of a BigInteger, orchestrate.cs:1146: OverflowException above Int64 (uncaught, as in C#)."""
    if value > _LONG_MAX:
        raise OverflowError("Value was either too large or too small for an Int64.")
    return value


def _answer(fn: str, args: list[Any]) -> object:
    def s(i: int) -> str:
        value = args[i]
        if not isinstance(value, str):
            raise TypeError(f"argument {i} is not a string")
        return value

    def lst(i: int) -> list[str]:
        value = args[i]
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise TypeError(f"argument {i} is not a list of strings")
        return value

    def res(i: int) -> Comment:
        return Comment(s(i), "", "")

    table: dict[str, Callable[[], object]] = {
        "paths_of": lambda: results.yaml_list(results.yaml_block(s(0)), "paths"),
        "result_status": lambda: results.status(res(0)),
        "result_tasks": lambda: results.tasks(res(0), s(1)),
        "fresh": lambda: results.fresh(s(0), s(1)),
        "as_count": lambda: _as_long(results.as_count(s(0))),
        "sensitive_hits": lambda: paths.sensitive_hits(lst(0), s(1)),
        "scope_violations_of": lambda: paths.scope_violations(lst(0), s(1), lst(2)),
        "unapproved_sensitive": lambda: paths.unapproved_sensitive(lst(0), lst(1), s(2)),
        "token_budget": lambda: token_budget(s(0)),
    }
    if fn not in table:
        raise ValueError(f"unknown fn {fn}")
    return table[fn]()


def serve(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    """Serve requests until stdin ends; any malformed request ends the process, as in the C#."""
    source = sys.stdin if stdin is None else stdin
    output = sys.stdout if stdout is None else stdout
    for line in source:
        request = parse(line)
        if not isinstance(request, dict) or not isinstance(request.get("args"), list):
            raise TypeError("a request is an object with an args array")
        fn = request["fn"]
        if not isinstance(fn, str):
            raise TypeError("fn is not a string")
        output.write("@@" + dumps(_answer(fn, request["args"])) + "\n")
        output.flush()
    return 0
