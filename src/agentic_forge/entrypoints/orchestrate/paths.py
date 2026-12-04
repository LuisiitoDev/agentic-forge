"""Path rules: a line-for-line port of class Paths, orchestrate.cs:189-269."""

from __future__ import annotations

import re
from collections.abc import Sequence

from agentic_forge.domain.text import dotnet_trim, invariant_lower
from agentic_forge.entrypoints.orchestrate.results import S


def norm_path(path: str) -> str:
    """Lowercase, no leading ./ or /, no trailing /, orchestrate.cs:194-201."""
    path = invariant_lower(path)
    if path.startswith("./"):
        path = path[2:]
    if path.startswith("/"):
        path = path[1:]
    if path.endswith("/"):
        path = path[:-1]
    return path


def _climbs(normalized: str) -> bool:
    """orchestrate.cs:203."""
    return "/../" in f"/{normalized}/"


def _under(normalized: str, prefix: str) -> bool:
    """Whole path segments, orchestrate.cs:205."""
    return normalized == prefix or normalized.startswith(prefix + "/")


def sensitive_hits(paths: Sequence[str], sensitive: str) -> list[str]:
    """The paths under a sensitive prefix; a path with `..` is a hit, orchestrate.cs:209-222. `\\s+` removes every
    .NET whitespace character of a prefix, inner ones too."""
    prefixes = [norm_path(re.sub(S + "+", "", s)) for s in sensitive.replace(",", "\n").split("\n")]
    prefixes = [n for n in prefixes if n != ""]
    hits: list[str] = []
    for p in paths:
        if not p:
            continue
        n = norm_path(p)
        if _climbs(n) or any(_under(n, s) for s in prefixes):
            hits.append(p)
    return hits


def norm_scope(path: str) -> str:
    """Trim, no leading ./, no leading or trailing /, case kept, orchestrate.cs:224-230."""
    path = dotnet_trim(path)
    if path.startswith("./"):
        path = path[2:]
    return path.lstrip("/").rstrip("/")


def scope_violations(files: Sequence[str], issue: str, allowed: Sequence[str]) -> list[str]:
    """Files outside the plan directory and the declared paths (ADR-0030), orchestrate.cs:235-252."""
    prefixes = [norm_scope(a) for a in allowed if a]
    prefixes = [p for p in prefixes if p != ""]
    bad: list[str] = []
    for f in files:
        n = norm_scope(f)
        if _climbs(n):
            bad.append(f)
            continue
        if n.startswith(f".forge/requests/{issue}/"):
            continue
        if any(_under(n, p) for p in prefixes):
            continue
        bad.append(f)
    return bad


def unapproved_sensitive(changed: Sequence[str], declared: Sequence[str], sensitive: str) -> list[str]:
    """Changed sensitive files the approved plan did not declare, orchestrate.cs:257-268."""
    covered = [norm_path(c) for c in sensitive_hits(declared, sensitive)]
    output: list[str] = []
    for f in sensitive_hits(changed, sensitive):
        n = norm_path(f)
        if _climbs(n) or not any(_under(n, c) for c in covered):
            output.append(f)
    return output
