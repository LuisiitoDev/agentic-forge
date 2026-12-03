"""Read workflow runs, following GhWorkflowRuns.cs:17-96."""

import re
from datetime import datetime

from agentic_forge.application.ports.workflow_run_info import WorkflowRunInfo
from agentic_forge.application.ports.workflow_runs import WorkflowRuns
from agentic_forge.infrastructure.github.gh_inputs import is_repository
from agentic_forge.infrastructure.github.gh_json import parse_values, text
from agentic_forge.infrastructure.github.gh_runner import GhRunner

_WORD = re.compile(r"\A[a-z_]{1,40}\Z", re.ASCII)
_ZONE = re.compile(
    r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,7})?(?:Z|[+-][0-9]{2}:[0-9]{2})\Z", re.ASCII
)


class GhWorkflowRuns(WorkflowRuns):
    """Synchronous run reader, from GhWorkflowRuns.cs:17-96."""

    def __init__(self, runner: GhRunner, engine_repository: str) -> None:
        if runner is None:
            raise TypeError("runner")
        if not is_repository(engine_repository):
            raise ValueError("The engine repository is not owner/name.")
        self._runner, self._engine_repository = runner, engine_repository

    def get_run(self, run_id: int) -> WorkflowRunInfo | None:
        if run_id <= 0:
            raise ValueError("The run id must be positive.")
        try:
            result = self._runner.run(("api", f"repos/{self._engine_repository}/actions/runs/{run_id}"))
        except Exception as error:
            if isinstance(error, InterruptedError):
                raise
            return None
        if not result.succeeded:
            return None
        values = parse_values(result.stdout)
        if values is None or len(values) != 1 or not isinstance(values[0], dict):
            return None
        run = values[0]
        found = run.get("id")
        if type(found) is not int or not -(2**63) <= found < 2**63 or found != run_id:
            return None
        status, conclusion = text(run, "status"), text(run, "conclusion")
        status = status if status is not None and _WORD.fullmatch(status) else ""
        conclusion = conclusion if conclusion is not None and _WORD.fullmatch(conclusion) else None
        started = text(run, "run_started_at")
        if started is not None and not self._is_instant(started):
            started = None
        return WorkflowRunInfo(found, status, conclusion, started)

    @staticmethod
    def _is_instant(value: str) -> bool:
        if _ZONE.fullmatch(value) is None:
            return False
        candidate = value[:-1] + "+00:00" if value.endswith("Z") else value
        if "." in candidate:
            fraction_start = candidate.index(".")
            zone_start = min(
                (
                    candidate.find(sign, fraction_start)
                    for sign in ("+", "-")
                    if candidate.find(sign, fraction_start) >= 0
                ),
                default=len(candidate),
            )
            candidate = candidate[:fraction_start] + candidate[fraction_start:zone_start][:7] + candidate[zone_start:]
        zone_match = re.search(r"([+-])([0-9]{2}):([0-9]{2})\Z", value)
        if zone_match is not None:
            hours, minutes = int(zone_match.group(2)), int(zone_match.group(3))
            if hours > 14 or minutes > 59 or (hours == 14 and minutes != 0):
                return False
        try:
            return datetime.fromisoformat(candidate).tzinfo is not None
        except ValueError:
            return False
