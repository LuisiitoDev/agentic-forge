"""Strict count reading from AgenticForge.Infrastructure/AgentResults/CountReader.cs."""

import re
from dataclasses import dataclass

COUNT_NOT_INTEGER = "count-not-integer"


@dataclass(frozen=True)
class CountReading:
    """Accepted digit text or a refusal, matching CountReading.cs:3-20."""

    digits: str | None
    refusal_code: str | None

    @property
    def is_refused(self) -> bool:
        """Report a refusal, matching CountReading.cs:12."""
        return self.refusal_code is not None

    @staticmethod
    def accepted(digits: str) -> "CountReading":
        """Create an accepted reading, matching CountReading.cs:18."""
        return CountReading(digits, None)

    @staticmethod
    def refused(code: str) -> "CountReading":
        """Create a refused reading, matching CountReading.cs:20."""
        return CountReading(None, code)


def read_count(raw: str | None) -> CountReading:
    """Accept ASCII digit text only, matching CountReader.cs:9-16."""
    if raw is None or re.fullmatch(r"[0-9]+", raw, flags=re.ASCII) is None:
        return CountReading.refused(COUNT_NOT_INTEGER)
    return CountReading.accepted(raw)
