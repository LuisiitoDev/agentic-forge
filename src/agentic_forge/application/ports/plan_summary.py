"""Plain plan facts exposed to the Application."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PlanSummary:
    paths: tuple[str, ...] | None
    app_tasks: str
    infra_tasks: str
