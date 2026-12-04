"""Fakes for the orchestrator tests: a scripted `gh` (the injected process call), a fake clock and a fake sleep.

No real `gh`, no network, no real sleep. The fake answers each argv shape of orchestrate.cs from in-memory state, the
way `.github/forge/tests/bin/gh` does from files; where that script runs the real `jq`, this one computes what the
filter selects (it reads the title and the margin of the run filter, and the label of the events filter, from the
filter text, so a test also sees what the filter says)."""

from __future__ import annotations

import json
import re
import urllib.parse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from agentic_forge.entrypoints.orchestrate.gh_call import ProcessResult
from agentic_forge.entrypoints.orchestrate.orchestrator import run

BOT = "forge[bot]"
FENCE = "```"
NOW = datetime(2026, 11, 18, 9, 0, 0, tzinfo=UTC)

BASE_ENV: dict[str, str] = {
    "TARGET": "o/r",
    "ISSUE": "12",
    "TARGET_TOKEN": "target-token",
    "ENGINE_TOKEN": "engine-token",
    "ENGINE_REPO": "eng/forge",
    "ENGINE_REF": "main",
    "FORGE_BOT_LOGIN": BOT,
    "RUN_URL": "https://github.com/eng/forge/actions/runs/1",
}
HUMAN: dict[str, str] = {
    "FORGE_KIND": "human",
    "P_EVENT": "issues",
    "P_ACTION": "labeled",
    "P_SENDER": "alice",
}
AGENT: dict[str, str] = {"FORGE_KIND": "agent", "RUN_STARTED_AT": "2026-11-18T09:00:00Z", "CONCLUSION": "success"}
AWAIT: dict[str, str] = {
    "FORGE_AWAIT": "1",
    "AWAIT_INTERVAL": "0",
    "AWAIT_FIND_TRIES": "2",
    "AWAIT_MAX": "1000",
    "FORGE_NOW": "2026-11-18T08:59:50Z",
}


def cm(body: str, created_at: str, user: str | None = BOT) -> dict[str, Any]:
    """A comment as GitHub returns it."""
    return {"body": body, "created_at": created_at, "user": None if user is None else {"login": user}}


def result(agent: str, status: str, app: int = 1, infra: int = 0, paths: Sequence[str] | None = None) -> str:
    """An agent's result comment (heading, yaml block). A planner declares `src/a.cs` unless told otherwise."""
    title = "BA" if agent == "ba" else agent.capitalize()
    if paths is None:
        paths = ["src/a.cs"] if agent == "planner" else []
    listed = "paths:\n" + "".join(f"  - {p}\n" for p in paths) if paths else ""
    return (
        f"## {title} result: {status}\n\n{FENCE}yaml\nstatus: {status}\ntasks:\n  app: {app}\n  infra: {infra}\n"
        f"{listed}{FENCE}\n"
    )


def plan(*paths: str, app: int = 1, infra: int = 0) -> str:
    """A planner result that lists exactly these paths."""
    return result("planner", "ready-for-review", app, infra, list(paths))


@dataclass(frozen=True)
class Call:
    """One `gh` call: the argv (without `gh`) and the environment the child got."""

    args: tuple[str, ...]
    env: Mapping[str, str]

    @property
    def token(self) -> str:
        return self.env["GH_TOKEN"]


@dataclass
class FakeClock:
    """The monotonic clock, the wall clock and the sleep. `sleep` advances both clocks and is recorded."""

    wall: datetime = NOW
    mono: float = 1000.0
    sleeps: list[float] = field(default_factory=list)
    tick: float = 0.0  # seconds that pass at every reading of the monotonic clock

    def monotonic(self) -> float:
        self.mono += self.tick
        return self.mono

    def utc_now(self) -> datetime:
        return self.wall

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.mono += seconds
        self.wall += timedelta(seconds=seconds)

    def advance(self, seconds: float) -> None:
        self.mono += seconds
        self.wall += timedelta(seconds=seconds)


def _api(args: Sequence[str]) -> tuple[str, str, str, list[str]]:
    """(method, path, jq filter, -f fields) of an `api` call."""
    method, path, jq, fields = "GET", "", "", []
    rest = list(args[1:])
    i = 0
    while i < len(rest):
        item = rest[i]
        if item == "-X":
            method = rest[i + 1]
            i += 2
        elif item == "--jq":
            jq = rest[i + 1]
            i += 2
        elif item == "--paginate":
            i += 1
        elif item == "-f":
            fields.append(rest[i + 1])
            i += 2
        else:
            path = item
            i += 1
    return method, path, jq, fields


class FakeGh:
    """A scripted GitHub: the state of the issue, the plan pull request and the engine's runs, and every call kept."""

    def __init__(self, **state: Any) -> None:
        self.labels: list[str] = list(state.pop("labels", ["forge"]))
        self.comments: list[dict[str, Any]] = list(state.pop("comments", []))
        self.pr_comments: list[dict[str, Any]] = list(state.pop("pr_comments", []))
        self.pulls: list[dict[str, Any]] = list(state.pop("pulls", []))
        self.files: list[str] = list(state.pop("files", []))
        self.events: list[dict[str, Any]] | None = state.pop("events", None)
        self.requester: str | None = state.pop("requester", "bob")
        self.user_type: str = state.pop("user_type", "User")
        self.perm: str = state.pop("perm", "write")
        self.role: str | None = state.pop("role", None)  # role_name; defaults to the permission
        self.runs: dict[str, list[dict[str, Any]]] = dict(state.pop("runs", {}))
        self.run_info: dict[str, Any] = dict(state.pop("run_info", {}))
        self.fail: list[Callable[[tuple[str, ...]], bool]] = list(state.pop("fail", []))
        self.fail_comments_after: int | None = state.pop("fail_comments_after", None)
        self.fail_role_after: bool = state.pop("fail_role_after", False)
        self.raw: dict[str, str] = dict(state.pop("raw", {}))  # exact stdout by route key, for odd outputs
        if state:
            raise TypeError(f"unknown state {sorted(state)}")
        self.calls: list[Call] = []
        self.posted: list[str] = []
        self.dispatches: list[tuple[str, ...]] = []
        self.created_labels: list[str] = []
        self.unhandled: list[tuple[str, ...]] = []
        self._comment_reads = 0
        self._collaborator_reads = 0

    # -- the injected process call
    def __call__(self, argv: Sequence[str], env: Mapping[str, str]) -> ProcessResult:
        assert argv[0] == "gh"
        args = tuple(argv[1:])
        self.calls.append(Call(args, dict(env)))
        if any(predicate(args) for predicate in self.fail):
            return ProcessResult(1, "stdout that is dropped", "boom: failed\n")
        answer = self._answer(args)
        if answer is None:
            self.unhandled.append(args)
            return ProcessResult(1, "", "unhandled\n")
        return answer

    def _answer(self, args: tuple[str, ...]) -> ProcessResult | None:
        if args[0] == "workflow":
            self.dispatches.append(args)
            return ProcessResult(0, "", "")
        if args[0] != "api":
            return None
        method, path, jq, fields = _api(args)
        key = f"{method} {path}"
        if key in self.raw:
            return ProcessResult(0, self.raw[key], "")
        owner_repo = "repos/o/r"
        if key == f"GET {owner_repo}/issues/12/labels":
            return ProcessResult(0, "".join(n + "\n" for n in self.labels), "")
        if key == f"POST {owner_repo}/issues/12/labels":
            self.labels.append(fields[0][len("labels[]=") :])
            return ProcessResult(0, "", "")
        if method == "DELETE" and path.startswith(f"{owner_repo}/issues/12/labels/"):
            name = urllib.parse.unquote(path.rsplit("/", 1)[-1])
            self.labels = [n for n in self.labels if n != name]
            return ProcessResult(0, "", "")
        if method == "GET" and re.fullmatch(rf"{owner_repo}/issues/\d+/comments", path):
            return self._comments(path)
        if key == f"POST {owner_repo}/issues/12/comments":
            self.posted.append(fields[0][len("body=") :])
            return ProcessResult(0, "", "")
        if key == f"POST {owner_repo}/labels":
            self.created_labels.append(fields[0][len("name=") :])
            return ProcessResult(0, "", "")
        if method == "GET" and path.startswith(f"{owner_repo}/pulls?head="):
            return ProcessResult(0, f"{self.pulls[0]['number']}\n" if self.pulls else "", "")
        if method == "GET" and re.fullmatch(rf"{owner_repo}/pulls/[^/]*/files", path):
            return ProcessResult(0, "".join(f + "\n" for f in self.files), "")
        if key == f"GET {owner_repo}/issues/12/events":
            return self._events(jq)
        if key == f"GET {owner_repo}/issues/12":
            if self.requester is None:
                return ProcessResult(1, "", "not found\n")
            return ProcessResult(0, self.requester + "\n", "")
        if method == "GET" and path.startswith("users/"):
            return ProcessResult(0, self.user_type + "\n", "")
        if method == "GET" and path.startswith(f"{owner_repo}/collaborators/"):
            self._collaborator_reads += 1
            if self.fail_role_after and self._collaborator_reads > 1:
                return ProcessResult(1, "", "not found\n")
            return ProcessResult(
                0, (self.role if jq == ".role_name" and self.role is not None else self.perm) + "\n", ""
            )
        if method == "GET" and "/actions/workflows/" in path and "/runs?" in path:
            return self._runs(path, jq)
        if method == "GET" and "/actions/runs/" in path:
            return self._run_info(path)
        return None

    def _comments(self, path: str) -> ProcessResult:
        reads = self._comment_reads
        self._comment_reads += 1
        if self.fail_comments_after is not None and reads >= self.fail_comments_after:
            return ProcessResult(1, "", "boom\n")
        source = self.comments if path.endswith("/12/comments") else self.pr_comments
        return ProcessResult(0, "".join(json.dumps(c, indent=2) + "\n" for c in source), "")

    def _events(self, jq: str) -> ProcessResult:
        label = re.search(r'\.label\.name == "(.*)"\)\]', jq)
        assert label is not None, jq
        events = self.events if self.events is not None else []
        matching = [e for e in events if e.get("event") == "labeled" and e["label"]["name"] == label.group(1)]
        return ProcessResult(0, f"{matching[-1]['actor']['login']}\n" if matching else "", "")

    def _runs(self, path: str, jq: str) -> ProcessResult:
        workflow = path.split("/actions/workflows/")[1].split("/runs")[0]
        title = re.search(r'\.display_title == "(.*?)" and', jq)
        margin = re.search(r'\.created_at >= "(.*?)"\)\]', jq)
        assert title is not None and margin is not None, jq
        found = [
            run_
            for run_ in self.runs.get(workflow, [])
            if run_["display_title"] == title.group(1) and run_["created_at"] >= margin.group(1)
        ]
        found.sort(key=lambda r: r["created_at"])
        return ProcessResult(0, f"{found[-1]['id']}\n" if found else "", "")

    def _run_info(self, path: str) -> ProcessResult:
        run_id = path.rsplit("/", 1)[-1]
        info = self.run_info.get(run_id)
        if info is None:
            return ProcessResult(1, "", "not found\n")
        if isinstance(info, list):
            current = info.pop(0) if len(info) > 1 else info[0]
        else:
            current = info
        line = f"{current['status']} {current.get('conclusion') or '-'} {current.get('run_started_at') or '-'}\n"
        return ProcessResult(0, line, "")

    # -- what the tests look at
    def argv(self) -> list[tuple[str, ...]]:
        return [call.args for call in self.calls]

    def dispatched(self) -> list[str]:
        """The workflow files dispatched, in order (`forge-ba-claude.yml`, ...)."""
        return [args[2] for args in self.dispatches]

    def fields_of(self, index: int = -1) -> dict[str, str]:
        """The `-f key=value` pairs of a dispatch."""
        args = self.dispatches[index]
        return {args[i + 1].split("=", 1)[0]: args[i + 1].split("=", 1)[1] for i, a in enumerate(args) if a == "-f"}

    def label_set(self) -> set[str]:
        return set(self.labels)

    def deleted(self) -> list[str]:
        return [urllib.parse.unquote(a[-1].rsplit("/", 1)[-1]) for a in self.argv() if "DELETE" in a]

    def gh_called(self) -> bool:
        return len(self.calls) > 0


@dataclass
class Outcome:
    """The exit code of a run, what it wrote to stderr, and the world it ran in."""

    code: int
    err: str
    hub: FakeGh
    clock: FakeClock


def go(
    hub: FakeGh, capsys: Any, env: Mapping[str, str] | None = None, clock: FakeClock | None = None, **more: str
) -> Outcome:
    """Run the orchestrator once, in a fresh environment of BASE_ENV, `env` and `more`."""
    clock = FakeClock() if clock is None else clock
    merged = {**BASE_ENV, **(env or {}), **more}
    if hub.events is None and merged.get("P_LABEL") and merged.get("P_SENDER") is not None:
        hub.events = [
            {"event": "labeled", "label": {"name": merged["P_LABEL"]}, "actor": {"login": merged["P_SENDER"]}}
        ]
    capsys.readouterr()
    code = run(merged, process=hub, monotonic=clock.monotonic, sleep=clock.sleep, utc_now=clock.utc_now)
    return Outcome(code, capsys.readouterr().err, hub, clock)


def human(label: str, hub: FakeGh, capsys: Any, **more: str) -> Outcome:
    """A human event: `alice` added `label`."""
    return go(hub, capsys, {**HUMAN, "P_LABEL": label}, **more)


def agent(name: str, hub: FakeGh, capsys: Any, **more: str) -> Outcome:
    """An agent event: the `name` run finished with success."""
    return go(hub, capsys, {**AGENT, "AGENT": name}, **more)


def title(name: str) -> str:
    """The run-name an agent workflow sets for target o/r issue 12."""
    return f"forge-{name}-claude o/r#12"


def run_json(run_id: int, run_title: str, created_at: str) -> dict[str, Any]:
    return {"id": run_id, "display_title": run_title, "created_at": created_at}


def chain(**more: Any) -> FakeGh:
    """The hub of a chain: the BA run (101) and then the planner run (102) are found and complete with success."""
    state: dict[str, Any] = {
        "labels": ["forge"],
        "runs": {
            "forge-ba-claude.yml": [
                run_json(99, "forge-ba-claude o/x#12", "2026-11-18T09:00:06Z"),
                run_json(101, title("ba"), "2026-11-18T09:00:05Z"),
            ],
            "forge-planner-claude.yml": [run_json(102, title("planner"), "2026-11-18T09:06:00Z")],
        },
        "run_info": {
            "101": {"status": "completed", "conclusion": "success", "run_started_at": "2026-11-18T09:00:08Z"},
            "102": {"status": "completed", "conclusion": "success", "run_started_at": "2026-11-18T09:06:03Z"},
        },
    }
    state.update(more)
    return FakeGh(**state)
