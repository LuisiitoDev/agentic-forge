"""FORGE_TOKEN_BUDGET: `Orchestrator.TokenBudget`, orchestrate.cs:1031-1038."""

import re

from agentic_forge.domain.text import dotnet_trim
from agentic_forge.entrypoints.orchestrate.results import decimal

_DEFAULT = 3300
_LONG_MAX = 9_223_372_036_854_775_807


def token_budget(raw: str | None) -> int:
    """Seconds; empty or malformed is 3300, and it is never above 3300."""
    raw = dotnet_trim(raw or "")
    if re.fullmatch(r"[0-9]+", raw) is None:
        return _DEFAULT
    n = decimal(raw)
    return min(n, _DEFAULT) if n <= _LONG_MAX else _DEFAULT
