"""Failed write exception, from GhFailedException.cs:7-30."""

import re

from agentic_forge.domain.text import dotnet_trim
from agentic_forge.infrastructure.github.gh_result import GhResult


class GhFailedError(Exception):
    """A nonzero write with bounded stderr and its exit code."""

    def __init__(self, operation: str, result: GhResult) -> None:
        text = re.sub(r"\r\n|[\r\n\u0085\u2028\u2029]", " ", dotnet_trim(result.stderr))
        units = text.encode("utf-16-le", errors="surrogatepass")
        if len(units) // 2 > 300:
            text = units[:600].decode("utf-16-le", errors="surrogatepass") + "..."
        self.exit_code = result.exit_code
        super().__init__(f"gh {operation} failed ({result.exit_code}): {text}")
