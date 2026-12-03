"""Read and validate the JSON block in an agent result comment."""

import json
import re
from typing import Any

from agentic_forge.domain.contracts.validation import validate_agent_result
from agentic_forge.domain.text import dotnet_trim
from agentic_forge.infrastructure.agent_results.json_duplicates import ObjectPairs, find_duplicates
from agentic_forge.infrastructure.agent_results.json_fence import extract_json_fence
from agentic_forge.infrastructure.agent_results.json_result_reading import JsonResultReading

_HEADING = re.compile(r"^## (BA|Planner|Coder|Reviewer) result: ([a-z-]+)$")
_ENGINE_KEYS = ("schema", "agent", "body")


class RawInteger(int):
    """Integer value retaining its source token for CountReader compatibility."""

    raw: str

    def __new__(cls, raw: str) -> "RawInteger":
        value = int.__new__(cls, raw)
        value.raw = raw
        return value


def _constant(value: str) -> Any:
    raise ValueError(f"{value} is not valid JSON")


def _serialize(value: Any) -> str:
    if isinstance(value, RawInteger):
        return value.raw
    if isinstance(value, dict):
        return (
            "{"
            + ",".join(f"{json.dumps(key, ensure_ascii=True)}:{_serialize(child)}" for key, child in value.items())
            + "}"
        )
    if isinstance(value, list):
        return "[" + ",".join(_serialize(child) for child in value) + "]"
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"))


def _decode_pairs(value: Any) -> Any:
    if isinstance(value, ObjectPairs):
        return {key: _decode_pairs(child) for key, child in value}
    if isinstance(value, list):
        return [_decode_pairs(child) for child in value]
    return value


def _parse_json(text: str) -> Any:
    value = json.loads(text, object_pairs_hook=ObjectPairs, parse_int=RawInteger, parse_constant=_constant)
    if find_duplicates(value):
        raise ValueError("duplicate property")
    value = _decode_pairs(value)

    def verify(item: Any, depth: int = 1) -> None:
        # System.Text.Json's MaxDepth (64) counts nested objects and arrays only; a scalar adds no level.
        if isinstance(item, (dict, list)) and depth > 64:
            raise ValueError("maximum JSON depth exceeded")
        if isinstance(item, dict):
            for key, child in item.items():
                if any(0xD800 <= ord(character) <= 0xDFFF for character in key):
                    raise ValueError("lone surrogate")
                verify(child, depth + 1)
        elif isinstance(item, list):
            for child in item:
                verify(child, depth + 1)
        elif isinstance(item, str) and any(0xD800 <= ord(character) <= 0xDFFF for character in item):
            raise ValueError("lone surrogate")

    verify(value)
    return value


def read_json_result(comment: str | None) -> JsonResultReading:
    if comment is None or comment == "":
        return JsonResultReading.refusal("", "empty-comment", "The comment is empty.")
    lines = [line.removesuffix("\r") for line in comment.split("\n")]
    heading = _HEADING.fullmatch(lines[0])
    if heading is None:
        return JsonResultReading.refusal("", "no-heading", "The comment does not start with a result heading.")
    fence = extract_json_fence(lines)
    if not fence.is_found:
        return JsonResultReading.refusal("", fence.code or "", fence.message or "")
    try:
        block = _parse_json(fence.text or "")
    except (ValueError, json.JSONDecodeError, RecursionError):
        return JsonResultReading.refusal("", "invalid-json", "The json fence is not valid JSON, or repeats a key.")
    if not isinstance(block, dict):
        return JsonResultReading.refusal("", "invalid-json", "The json fence is not a JSON object.")
    for key in _ENGINE_KEYS:
        if key in block:
            return JsonResultReading.refusal(
                "/" + key, "engine-field", f"The block must not set '{key}': the engine fills it in."
            )
    agent = heading.group(1).lower()
    heading_status = heading.group(2)
    body = dotnet_trim("\n".join(lines[fence.closing_line + 1 :]))
    payload_value: dict[str, Any] = {"schema": "agentic-forge/agent-result/1", "agent": agent, "body": body, **block}
    payload = _serialize(payload_value)
    errors = validate_agent_result(payload)
    if errors:
        return JsonResultReading.refused(tuple(errors))
    if block.get("status") != heading_status:
        return JsonResultReading.refusal(
            "/status",
            "status-mismatch",
            f"The heading says '{heading_status}' and the block says '{block.get('status')}'.",
        )
    return JsonResultReading.accepted(payload, agent, heading_status)
