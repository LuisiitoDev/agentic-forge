#!/usr/bin/env python3
"""The JSON result block of an agent, validated once at delivery and rewritten as the engine's own comment (ADR-0047).

An agent's result comment is `## <Agent> result: <status>`, then one fence labelled `json` holding the result fields,
then the agent's Markdown. This module extracts that fence, parses it with a real JSON parser, completes it with
schema, agent and body, validates it against the agent-result/1 contract (contract.py), checks that the heading agrees
with it, and refuses values the legacy YAML readers could not carry exactly. A valid block is rebuilt as: heading,
a YAML fence generated from the validated values in one fixed shape, the canonical JSON fence, the Markdown body.
The agent's own fences before the json fence are discarded, so the regex readers only read engine-written YAML.

A comment with no json fence is not handled here (deliver.py keeps the legacy YAML passthrough for it).

Python, standard library only.
"""
import json
import os
import re
import sys
import unicodedata

# The contract validator lives in the engine package (ADR-0049); the engine checkout holds src/ next to .github/.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src"))
from agentic_forge.domain.contracts import contract  # noqa: E402

TITLES = {"BA": "ba", "Planner": "planner", "Coder": "coder", "Reviewer": "reviewer"}
_HEADING = re.compile(r"^## (BA|Planner|Coder|Reviewer) result: ([a-z-]+)$")
_FENCE_OPEN = re.compile(r"^(`{3,})(.*)$")
_FENCE_CLOSE = re.compile(r"^(`{3,})\s*$")
_COMPLETED = ("schema", "agent", "body")  # filled in by the engine, never written by the agent
_ORDER = ("contractVersion", "status", "type", "plan_dir", "tasks", "paths", "tasks_done", "tasks_not_done",
          "build", "tests", "verdict", "blocking", "advisory")
_UNSAFE_CHARS = set("\"'#,[]")


class ResultRejected(Exception):
    """The result block cannot be published; `reasons` are shown in the blocked result."""

    def __init__(self, reasons):
        super().__init__("; ".join(reasons))
        self.reasons = list(reasons)


def _fences(lines):
    """(info, content lines, index after the closing line) of each fence, in order. A fence opens with 3 or more
    backticks and closes with at least as many and no label (CommonMark). An unclosed fence is refused: every reader
    would disagree on where it ends."""
    out, i = [], 0
    while i < len(lines):
        m = _FENCE_OPEN.match(lines[i])
        if not m:
            i += 1
            continue
        ticks, info, content = len(m.group(1)), m.group(2).strip().lower(), []
        i += 1
        while i < len(lines):
            close = _FENCE_CLOSE.match(lines[i])
            if close and len(close.group(1)) >= ticks:
                break
            content.append(lines[i])
            i += 1
        if i >= len(lines):
            raise ResultRejected(["a code fence in the result is never closed"])
        i += 1
        out.append((info, content, i))
    return out


def has_json_fence(text):
    """True when the result is in the JSON protocol: the first code fence after the heading is labelled json (the
    agent specs put the block there). A result whose first fence is anything else is a legacy YAML result and passes
    through as before, even if its body later shows a json example; it is read, as it always was, by the YAML readers
    (guard, validation and the approval policy are unchanged for it). An unclosed or malformed json block still counts
    as the protocol, so it is refused by canonical_comment rather than passed through."""
    for line in text.split("\n")[1:]:
        m = _FENCE_OPEN.match(line)
        if m:
            return m.group(2).strip().lower() == "json"
    return False


def _unsafe_value(value):
    """Why a path or id cannot be written to the legacy YAML exactly, or None (ADR-0047 decision 4)."""
    if value == "":
        return "is empty"
    if value != value.strip():
        return "starts or ends with whitespace"
    if value.startswith("-"):
        return "starts with '-'"
    for ch in value:
        if ch in _UNSAFE_CHARS:
            return f"contains {ch!r}"
        cat = unicodedata.category(ch)
        if cat[0] == "C" or cat in ("Zl", "Zp") or (cat == "Zs" and ch != " "):
            return f"contains the control or invisible character U+{ord(ch):04X}"
    return None


def _duplicates(value, where=""):
    found = []
    if isinstance(value, dict):
        found += [f"{where}/{name}" for name in getattr(value, "duplicates", [])]
        for name, item in value.items():
            found += _duplicates(item, f"{where}/{name}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found += _duplicates(item, f"{where}/{index}")
    return found


def _yaml(block):
    """The YAML fence the legacy readers expect: plain scalars, integers and block lists, in a fixed order. Unsafe
    values were refused before this runs. tasks_done and tasks_not_done are not written (no reader reads them), and
    neither is an empty paths list (a reader gives [] for an absent key)."""
    lines = [f"status: {block['status']}"]
    for key in ("type", "plan_dir"):
        if key in block:
            lines.append(f"{key}: {block[key]}")
    if "tasks" in block:
        lines.append("tasks:")
        lines += [f"  {key}: {block['tasks'][key]}" for key in ("app", "infra") if key in block["tasks"]]
    if block.get("paths"):
        lines.append("paths:")
        lines += [f"  - {path}" for path in block["paths"]]
    for key in ("build", "tests", "verdict", "blocking", "advisory"):
        if key in block:
            lines.append(f"{key}: {block[key]}")
    return "\n".join(lines)


def canonical_comment(result, agent, neutralize=lambda text: text):
    """The comment to post for a result with a json fence. Raises ResultRejected with the reasons otherwise.
    `result` starts with the heading; `agent` is the dispatched role (lower case); `neutralize` is applied to the
    Markdown body only, never to the validated values."""
    lines = result.split("\n")
    heading = _HEADING.match(lines[0])
    if not heading:
        raise ResultRejected(["the result does not start with a result heading"])
    if TITLES[heading.group(1)] != agent:
        raise ResultRejected([f"the heading names the {heading.group(1)} role but the {agent} agent was dispatched"])
    fences = [f for f in _fences(lines) if f[0] == "json"]
    if len(fences) != 1:
        raise ResultRejected([f"expected exactly one json block, found {len(fences)}"])
    _, content, after = fences[0]

    try:
        block = contract._parse("\n".join(content))
    except ValueError:
        raise ResultRejected(["the json block is not valid JSON"])
    if not isinstance(block, dict):
        raise ResultRejected(["the json block is not a JSON object"])
    reasons = [f"the field '{p}' appears more than once" for p in _duplicates(block)]
    reasons += [f"the field '{name}' is written by the engine, not the agent" for name in _COMPLETED if name in block]
    if reasons:
        raise ResultRejected(reasons)

    body = "\n".join(lines[after:]).strip()
    payload = dict(block, schema="agentic-forge/agent-result/1", agent=agent, body=body)
    errors = contract.agent_result_v1().validate(json.dumps(payload))
    if errors:
        raise ResultRejected([f"{e.location or '/'} [{e.code}] {e.message}" for e in errors])

    if heading.group(2) != block["status"]:
        raise ResultRejected([f"the heading status '{heading.group(2)}' differs from the json status '{block['status']}'"])
    for key in ("paths", "tasks_done", "tasks_not_done"):
        for value in block.get(key, []):
            why = _unsafe_value(value)
            if why:
                reasons.append(f"a value of '{key}' {why}: {value!r}")
    if reasons:
        raise ResultRejected(reasons)

    canonical = json.dumps({k: block[k] for k in _ORDER if k in block}, separators=(",", ":"), ensure_ascii=True)
    parts = [lines[0], "", "```yaml", _yaml(block), "```", "", "```json", canonical, "```"]
    body = neutralize(body)
    return "\n".join(parts) + ("\n\n" + body if body else "") + "\n"
