"""The `intake` command, ported from .github/forge/intake.cs:183-249."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from typing import TextIO

from agentic_forge.application.intake.decide_intake import execute
from agentic_forge.application.intake.intake_answer import IntakeAnswer
from agentic_forge.application.intake.intake_event import IntakeEvent
from agentic_forge.infrastructure.intake.intake_error import IntakeError
from agentic_forge.infrastructure.intake.intake_json import parse, read_labels
from agentic_forge.infrastructure.intake.intake_sender import ProcessCall, send
from agentic_forge.infrastructure.json.dotnet_json_writer import dumps


def _get(env: Mapping[str, str], key: str) -> str:
    """Get an environment value with intake.cs's empty default, from intake.cs:44-48."""
    return env.get(key, "")


def _event(env: Mapping[str, str]) -> IntakeEvent:
    """Map the environment into application facts, from intake.cs:52-91."""
    return IntakeEvent(
        _get(env, "EVENT_NAME"),
        _get(env, "ACTION"),
        _get(env, "REPO"),
        _get(env, "SENDER"),
        _get(env, "SENDER_TYPE"),
        _get(env, "ISSUE"),
        _get(env, "IS_PR") == "true",
        _get(env, "LABEL"),
        tuple(_get(env, "ISSUE_LABELS").split("\n")),
        _get(env, "BOT_LOGIN"),
        _get(env, "DELIVERY"),
    )


def render(answer: IntakeAnswer) -> str:
    """Render the exact one-line CLI answer in IntakeLine.cs:12-31."""
    if answer.dispatch is None:
        return "ignore " + answer.ignore_reason
    p = answer.dispatch
    return "dispatch " + dumps(
        {
            "event": p.event,
            "action": p.action,
            "target": p.target,
            "issue": p.issue,
            "sender": p.sender,
            "delivery": p.delivery,
            "label": p.label,
        }
    )


def run(
    env: Mapping[str, str] | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    process_call: ProcessCall | None = None,
) -> int:
    """Run production intake with injectable streams/environment, from intake.cs:183-207."""
    variables = dict(os.environ if env is None else env)
    output = sys.stdout if stdout is None else stdout
    errors = sys.stderr if stderr is None else stderr
    variables["BOT_LOGIN"] = ""
    labels = read_labels(_get(variables, "LABELS_JSON"))
    variables["ISSUE_LABELS"] = "\n".join(labels)
    line = render(execute(_event(variables)))
    print(line, file=output)
    if line.startswith("dispatch "):
        try:
            send(
                line[len("dispatch ") :],
                variables,
                process_call=process_call,
                stdout=lambda value: print(value, file=output),
            )
        except IntakeError as error:
            print(str(error), file=errors)
            return 1
        print("dispatched", file=output)
    return 0


def serve_test(
    stdin: TextIO | None = None, stdout: TextIO | None = None, process_call: ProcessCall | None = None
) -> int:
    """Serve the newline JSON test protocol, from intake.cs:214-249."""
    source = sys.stdin if stdin is None else stdin
    output = sys.stdout if stdout is None else stdout
    for line in source:
        request = parse(line)
        if not isinstance(request, dict):
            raise TypeError("request must be a JSON object")
        fn = request["fn"]
        raw_env = request["env"]
        if not isinstance(raw_env, dict) or any(
            not isinstance(k, str) or not isinstance(v, str) for k, v in raw_env.items()
        ):
            raise TypeError("env must contain string values")
        if fn == "decide":
            answer: dict[str, object] = {"ok": render(execute(_event(raw_env)))}
        elif fn == "send":
            try:
                payload = request["payload"]
                if not isinstance(payload, str):
                    raise TypeError("payload must be a string")
                send(payload, raw_env, process_call=process_call, stdout=lambda value: print(value, file=output))
                answer = {"ok": None}
            except IntakeError as error:
                answer = {"error": str(error)}
        else:
            raise ValueError(f"unknown fn {fn}")
        print("@@" + dumps(answer), file=output, flush=True)
    return 0


def main(args: Sequence[str]) -> int:
    """Dispatch intake subcommands, from intake.cs:30-35."""
    if list(args) == ["--test"]:
        return serve_test()
    if not args:
        return run()
    print("usage: python3 -m agentic_forge intake [--test]", file=sys.stderr)
    return 2
