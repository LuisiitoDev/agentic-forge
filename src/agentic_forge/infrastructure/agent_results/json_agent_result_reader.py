"""Application adapter backed by the JSON result reader."""

import json
from typing import Any

from agentic_forge.application.ports.agent_result_reading import AgentResultReading
from agentic_forge.application.ports.plan_summary import PlanSummary
from agentic_forge.application.ports.result_refusal import ResultRefusal
from agentic_forge.infrastructure.agent_results.count_reader import read_count
from agentic_forge.infrastructure.agent_results.json_result_reader import RawInteger, read_json_result

PLAN_UNREADABLE = "plan-unreadable"


def _map_error(error: Any) -> ResultRefusal:
    return ResultRefusal(error.location, error.code, error.message)


def _build_plan(payload: str) -> PlanSummary | None:
    root = json.loads(payload, parse_int=RawInteger)
    paths: tuple[str, ...] | None = None
    if isinstance(root.get("paths"), list):
        path_values = root["paths"]
        if any(not isinstance(path, str) for path in path_values):
            return None
        paths = tuple(path_values)
    tasks = root.get("tasks")
    app = _count(tasks, "app")
    infra = _count(tasks, "infra")
    if app is None or infra is None:
        return None
    return PlanSummary(paths, app, infra)


def _count(tasks: Any, key: str) -> str | None:
    if not isinstance(tasks, dict) or key not in tasks:
        return ""
    node = tasks[key]
    if isinstance(node, bool) or not isinstance(node, int):
        return None
    raw = node.raw if isinstance(node, RawInteger) else str(node)
    reading = read_count(raw)
    return None if reading.is_refused else reading.digits


class JsonAgentResultReader:
    def read(self, comment: str | None) -> AgentResultReading:
        try:
            reading = read_json_result(comment)
            if not reading.is_valid:
                return AgentResultReading.refused(tuple(_map_error(error) for error in reading.errors))
            assert reading.agent is not None and reading.status is not None and reading.payload is not None
            if reading.agent != "planner":
                return AgentResultReading.accepted(reading.payload, reading.agent, reading.status)
            plan = _build_plan(reading.payload)
            if plan is None:
                return AgentResultReading.refused(
                    (ResultRefusal("/tasks", PLAN_UNREADABLE, "The plan's paths or task counts cannot be read."),)
                )
            return AgentResultReading.accepted(reading.payload, reading.agent, reading.status, plan)
        except (ValueError, TypeError, KeyError, json.JSONDecodeError, RecursionError):
            return AgentResultReading.refused((ResultRefusal("", PLAN_UNREADABLE, "The result could not be read."),))
