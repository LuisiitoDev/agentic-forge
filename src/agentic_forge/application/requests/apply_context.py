"""Facts used in apply comments, from Requests/ApplyContext.cs:15-24."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ApplyContext:
    """Signal and checked comment facts, per Requests/ApplyContext.cs:15-24."""

    consumed_label: str | None = None
    agent: str | None = None
    conclusion: str | None = None
    status: str | None = None
    files: tuple[str, ...] | list[str] | None = None
    run_url: str | None = None


NONE = ApplyContext()
