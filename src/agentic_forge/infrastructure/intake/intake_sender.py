"""Dispatch sender ported from .github/forge/intake.cs:96-171."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping

from agentic_forge.infrastructure.intake.intake_error import IntakeError
from agentic_forge.infrastructure.intake.intake_json import parse
from agentic_forge.infrastructure.json.dotnet_json_writer import dumps

ProcessCall = Callable[..., subprocess.CompletedProcess[bytes]]


def _split_lines(value: str) -> list[str]:
    """Split the .NET/Python shared line separators, from intake.cs:96-99."""
    if not value:
        return []
    parts = re.split(r"\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]", value)
    if parts[-1] == "":
        parts.pop()
    return parts


def _gh_error(stderr: str, token: str) -> str:
    """Select and sanitize gh's first useful line, from intake.cs:101-113."""
    lines = _split_lines(stderr)
    http = [line for line in lines if line.startswith("HTTP ")]
    selected = http if http else lines[:1]
    result = selected[0] if selected else "no answer"
    if token:
        result = result.replace(token, "***")
    result = re.sub(r"[^\x20-\x7e]", "", result)
    return result[:200]


def _post(
    path: str, body: str, env: Mapping[str, str], token: str, process_call: ProcessCall | None = None
) -> tuple[int, str]:
    """POST with a cleared child environment and UTF-8 body, from intake.cs:115-140."""
    repo = env["ENGINE_REPO"]  # C# dictionary indexer throws KeyNotFoundException; keep this uncaught.
    executable = shutil.which("gh", path=os.environ.get("PATH"))
    if executable is None:
        raise FileNotFoundError("gh")
    child_env = dict(env)
    child_env["GH_TOKEN"] = token
    arguments = [executable, "api", "-X", "POST", f"repos/{repo}/{path}", "--input", "-"]
    run = subprocess.run if process_call is None else process_call
    result = run(arguments, input=body.encode("utf-8"), env=child_env, capture_output=True, check=False)
    stderr = result.stderr.decode("utf-8", errors="replace")
    return result.returncode, stderr


def send(
    payload: str,
    env: Mapping[str, str],
    *,
    process_call: ProcessCall | None = None,
    stdout: Callable[[str], None] = print,
) -> None:
    """Send workflow_dispatch with a 403 repository_dispatch fallback, from intake.cs:146-171."""
    token = env.get("DISPATCH_TOKEN", "")
    if token == "":
        raise IntakeError("no dispatch token")
    payload_node = parse(payload)
    if not isinstance(payload_node, dict):
        raise TypeError("payload must be a JSON object")
    inputs = {
        "target": payload_node["target"],
        "issue": dumps(payload_node["issue"]),
        "label": payload_node["label"],
        "sender": payload_node["sender"],
        "delivery": payload_node["delivery"],
    }
    body = dumps({"ref": env.get("ENGINE_BRANCH", "") or "main", "inputs": inputs})
    code, stderr = _post("actions/workflows/forge-orchestrator.yml/dispatches", body, env, token, process_call)
    if code == 0:
        return
    first = _gh_error(stderr, token)
    if not first.startswith("HTTP 403"):
        raise IntakeError(f"dispatch failed: {first}")
    repo = env["ENGINE_REPO"]
    stdout(
        f"::warning::workflow_dispatch refused ({first}). The dispatch token needs Actions: write on {repo} "
        "(ADR-0031); sending repository_dispatch, which needs Contents: write, instead."
    )
    legacy = dumps({"event_type": "forge", "client_payload": payload_node})
    code, legacy_stderr = _post("dispatches", legacy, env, token, process_call)
    if code != 0:
        raise IntakeError(f"dispatch failed: {first}; repository_dispatch: {_gh_error(legacy_stderr, token)}")
