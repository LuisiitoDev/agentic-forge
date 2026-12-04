"""Checklist 6b, section 17: the tests of the existing engine suite, as in-process cases of the Python port.

TF<n> are the scenarios of `test_flow.py`, TA<n> of `test_await.py` (both ran `orchestrate.cs`). TC<n> and TL<n> are
rows about tests that ran the Python reference `orchestrate.py`: each case here asserts the behaviour of
`orchestrate.cs` instead (the C# wins), noting where the two differ. TS1 cannot apply."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from orchestrator_fakes import (
    AWAIT,
    BASE_ENV,
    BOT,
    FakeGh,
    agent,
    chain,
    cm,
    go,
    human,
    plan,
    result,
    run_json,
    title,
)

from agentic_forge.entrypoints.orchestrate.orchestrator import run
from agentic_forge.entrypoints.orchestrate.token_budget import token_budget

P7 = [{"number": 7}]
T = "2026-11-18T10:00:00Z"
PLAN_FILE = [".forge/requests/12/plan.md"]


def labels_of(outcome: Any) -> set[str]:
    return set(outcome.hub.label_set())


def posted(outcome: Any) -> str:
    return "\n".join(outcome.hub.posted)


def coder_comments(infra: int = 0) -> list[dict[str, Any]]:
    return [
        cm(plan("src/a.cs", app=2, infra=infra), "2026-11-18T08:30:00Z"),
        cm(result("coder", "ready-for-review"), T),
    ]


# ---------------------------------------------------------------- TF1: test_agent_results
def ba(status: str, created: str = T, user: str | None = BOT) -> list[dict[str, Any]]:
    return [cm(result("ba", status), created, user)]


TF1: list[Any] = [
    pytest.param(
        "ba",
        dict(labels=["forge"], comments=ba("complete")),
        {},
        "forge-planner-claude.yml",
        {"forge", "planning"},
        "",
        id="TF1-ba-complete",
    ),
    pytest.param(
        "ba",
        dict(labels=["forge"], comments=ba("needs-clarification")),
        {},
        "",
        {"forge", "needs-clarification"},
        "add the label `clarified`",
        id="TF1-ba-clarification",
    ),
    pytest.param(
        "planner",
        dict(
            labels=["forge", "planning", "ready-for-dev"],
            pulls=P7,
            comments=[cm(result("planner", "ready-for-review", 2, 1), T)],
        ),
        {},
        "",
        {"forge", "spec-review"},
        "",
        id="TF1-planner-ready",
    ),
    pytest.param(
        "planner",
        dict(labels=["forge", "planning"], pulls=[], comments=[cm(result("planner", "ready-for-review"), T)]),
        {},
        "",
        {"blocked", "forge"},
        "Blocked",
        id="TF1-planner-no-pr",
    ),
    pytest.param(
        "ba",
        dict(labels=["forge", "planning"], comments=ba("complete", "2026-11-18T08:00:00Z")),
        {},
        "",
        {"blocked", "forge"},
        "no result",
        id="TF1-stale",
    ),
    pytest.param(
        "ba",
        dict(labels=["forge"], comments=ba("complete", user="mallory")),
        {},
        "",
        {"blocked", "forge"},
        "no result",
        id="TF1-forged",
    ),
    pytest.param(
        "ba",
        dict(labels=["forge"], comments=[cm(result("planner", "ready-for-review"), T)]),
        {},
        "",
        {"blocked", "forge"},
        "no result",
        id="TF1-other-agent-heading",
    ),
    pytest.param(
        "ba",
        dict(labels=["forge"], comments=[cm("Some note first\n" + result("ba", "complete"), T)]),
        {},
        "",
        {"blocked", "forge"},
        "no result",
        id="TF1-heading-must-be-first",
    ),
    pytest.param(
        "coder",
        dict(labels=["forge", "planning"]),
        {"CONCLUSION": "failure"},
        "",
        {"blocked", "forge"},
        "ended with",
        id="TF1-failure",
    ),
    pytest.param(
        "coder",
        dict(labels=["forge"], pulls=P7, files=PLAN_FILE, comments=coder_comments(1)),
        {},
        "forge-reviewer-claude.yml",
        {"forge"},
        "",
        id="TF1-coder-to-review-with-infra-listed",
    ),
    pytest.param(
        "coder",
        dict(labels=["forge"], pulls=P7, files=PLAN_FILE, comments=coder_comments(0)),
        {},
        "forge-reviewer-claude.yml",
        {"forge"},
        "",
        id="TF1-coder-to-review",
    ),
    pytest.param(
        "coder",
        dict(labels=["forge"], pulls=P7, files=["src/x.cs"], comments=coder_comments(0)),
        {},
        "",
        {"blocked", "forge"},
        "src/x.cs",
        id="TF1-scope-gate",
    ),
    pytest.param(
        "reviewer",
        dict(labels=["forge"], comments=[cm(result("reviewer", "pass"), T)]),
        {},
        "",
        {"forge", "needs-review"},
        "",
        id="TF1-reviewer-pass",
    ),
    pytest.param(
        "reviewer",
        dict(labels=["forge", "needs-review"], pulls=P7, comments=[cm(result("reviewer", "changes-requested"), T)]),
        {},
        "forge-planner-claude.yml",
        {"forge", "planning"},
        "",
        id="TF1-replan",
    ),
    pytest.param(
        "reviewer",
        dict(labels=["forge"], comments=[cm(result("reviewer", "needs-clarification"), T)]),
        {},
        "",
        {"blocked", "forge"},
        "unknown status",
        id="TF1-reviewer-odd-status",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("name", "state", "env", "dispatch", "want", "note"), TF1)
def test_tf1_agent_results(
    name: str,
    state: dict[str, Any],
    env: dict[str, str],
    dispatch: str,
    want: set[str],
    note: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = agent(name, FakeGh(**state), capsys, **env)
    assert outcome.hub.dispatched() == ([dispatch] if dispatch else [])
    assert labels_of(outcome) == want and note in posted(outcome) and outcome.hub.unhandled == []
    assert "forge-infra" not in " ".join(outcome.hub.dispatched())


# ---------------------------------------------------------------- TF2: test_human_events
def appr(**more: Any) -> dict[str, Any]:
    state: dict[str, Any] = {
        "labels": ["forge", "spec-review"],
        "pulls": P7,
        "comments": [cm(plan("src/a.cs", app=2), T)],
    }
    state.update(more)
    return state


TF2: list[Any] = [
    pytest.param("forge", dict(labels=["forge"]), {}, "forge-ba-claude.yml", {"forge"}, "", id="TF2-start"),
    pytest.param(
        "forge",
        dict(labels=["forge", "planning"]),
        {},
        "",
        {"forge", "planning"},
        "",
        id="TF2-start-is-idempotent",
    ),
    pytest.param("forge", dict(labels=["forge"], user_type="Bot"), {}, "", {"forge"}, "", id="TF2-bot-ignored"),
    pytest.param("forge", dict(labels=["forge"], perm="read"), {}, "", {"forge"}, "", id="TF2-read-permission-ignored"),
    pytest.param(
        "ready-for-dev",
        appr(labels=["forge", "spec-review", "ready-for-dev"]),
        {},
        "forge-coder-claude.yml",
        {"forge", "ready-for-dev"},
        "",
        id="TF2-approve",
    ),
    pytest.param(
        "ready-for-dev",
        appr(labels=["forge", "spec-review", "ready-for-dev"], comments=[cm(plan("src/a.cs", app=2, infra=1), T)]),
        {},
        "",
        {"forge", "spec-review"},
        "does not run infrastructure work",
        id="TF2-infra-refused",
    ),
    pytest.param(
        "ready-for-dev",
        appr(labels=["forge", "spec-review", "ready-for-dev"], comments=[cm(plan("src/a.cs", app=0, infra=2), T)]),
        {},
        "",
        {"forge", "spec-review"},
        "a person does it",
        id="TF2-only-infra-refused",
    ),
    pytest.param(
        "ready-for-dev",
        appr(labels=["forge", "spec-review", "ready-for-dev"], comments=[cm(plan("src/a.cs", app=0, infra=0), T)]),
        {},
        "",
        {"blocked", "forge", "ready-for-dev"},
        "Blocked",
        id="TF2-no-application-tasks",
    ),
    pytest.param(
        "ready-for-dev",
        dict(labels=["forge", "ready-for-dev"]),
        {},
        "",
        {"forge"},
        "not awaiting",
        id="TF2-not-awaiting",
    ),
    pytest.param(
        "ready-for-dev",
        appr(labels=["forge", "spec-review", "ready-for-dev"], perm="read"),
        {},
        "",
        {"forge", "spec-review", "ready-for-dev"},
        "",
        id="TF2-approve-without-permission",
    ),
    pytest.param(
        "clarified",
        dict(
            labels=["forge", "needs-clarification", "clarified"],
            comments=[cm(result("ba", "needs-clarification"), T)],
        ),
        {},
        "forge-ba-claude.yml",
        {"forge"},
        "",
        id="TF2-clarified-resumes-the-ba",
    ),
    pytest.param(
        "clarified",
        dict(
            labels=["forge", "needs-clarification", "clarified"],
            pulls=P7,
            comments=[cm(result("planner", "needs-clarification"), T)],
        ),
        {},
        "forge-planner-claude.yml",
        {"forge", "planning"},
        "",
        id="TF2-clarified-resumes-the-planner",
    ),
    pytest.param(
        "clarified",
        dict(labels=["forge", "clarified"]),
        {},
        "",
        {"forge"},
        "",
        id="TF2-clarified-when-not-waiting",
    ),
    pytest.param(
        "clarified",
        dict(labels=["forge", "needs-clarification", "clarified"], perm="read"),
        {},
        "",
        {"forge", "needs-clarification", "clarified"},
        "",
        id="TF2-clarified-by-a-reader",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("label", "state", "env", "dispatch", "want", "note"), TF2)
def test_tf2_human_events(
    label: str,
    state: dict[str, Any],
    env: dict[str, str],
    dispatch: str,
    want: set[str],
    note: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = human(label, FakeGh(**state), capsys, **env)
    assert outcome.hub.dispatched() == ([dispatch] if dispatch else [])
    assert labels_of(outcome) == want and note in posted(outcome) and outcome.hub.unhandled == []


def test_tf2_a_comment_event_no_longer_resumes(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "needs-clarification"])
    outcome = go(
        hub, capsys, {"FORGE_KIND": "human", "P_EVENT": "issue_comment", "P_ACTION": "created", "P_SENDER": "alice"}
    )
    assert outcome.hub.dispatches == [] and labels_of(outcome) == {"forge", "needs-clarification"}


# ---------------------------------------------------------------- TF3: test_results_on_the_plan_pull_request
def test_tf3_a_coder_result_on_the_pr_gives_the_reviewer_on_thread_7(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(
        labels=["forge"],
        pulls=P7,
        files=PLAN_FILE,
        comments=[cm(plan("src/a.cs"), "2026-11-18T08:00:00Z")],
        pr_comments=[cm(result("coder", "ready-for-review"), T)],
    )
    outcome = agent("coder", hub, capsys)
    assert outcome.hub.dispatched() == ["forge-reviewer-claude.yml"] and outcome.hub.fields_of()["thread"] == "7"


def test_tf3_a_reviewer_result_on_the_pr(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], pulls=P7, pr_comments=[cm(result("reviewer", "pass"), T)])
    assert labels_of(agent("reviewer", hub, capsys)) == {"forge", "needs-review"}


def test_tf3_a_forged_result_on_the_pr_blocks(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], pulls=P7, pr_comments=[cm(result("reviewer", "pass"), T, "mallory")])
    outcome = agent("reviewer", hub, capsys)
    assert labels_of(outcome) == {"blocked", "forge"} and outcome.hub.dispatches == []


def test_tf3_a_replan_result_on_the_pr_goes_to_spec_review(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "planning"], pulls=P7, pr_comments=[cm(plan("src/a.cs"), T)])
    assert labels_of(agent("planner", hub, capsys)) == {"forge", "spec-review"}


@pytest.mark.parametrize(
    ("scenario", "thread"),
    [
        pytest.param("ba", "12", id="TF3-ba-thread-is-the-issue"),
        pytest.param("replan", "7", id="TF3-replan-thread-is-the-pr"),
        pytest.param("coder", "7", id="TF3-coder-thread-is-the-pr"),
    ],
)
def test_tf3_threads(scenario: str, thread: str, capsys: pytest.CaptureFixture[str]) -> None:
    if scenario == "ba":
        outcome = agent("ba", FakeGh(labels=["forge"], pulls=P7, comments=ba("complete")), capsys)
    elif scenario == "replan":
        outcome = agent(
            "reviewer",
            FakeGh(labels=["forge"], pulls=P7, pr_comments=[cm(result("reviewer", "changes-requested"), T)]),
            capsys,
        )
    else:
        outcome = human("ready-for-dev", FakeGh(**appr(labels=["forge", "spec-review", "ready-for-dev"])), capsys)
    assert outcome.hub.fields_of()["thread"] == thread


# ---------------------------------------------------------------- TF4: test_approval_policy
def policy(**more: Any) -> dict[str, Any]:
    state = appr(labels=["forge", "spec-review", "ready-for-dev"], files=["src/a.cs"], requester="bob")
    state.update(more)
    return state


TF4: list[Any] = [
    pytest.param(policy(requester="alice"), {}, "", "You opened this request", id="TF4-self-approval-refused"),
    pytest.param(
        policy(requester="alice"),
        {"FORGE_ALLOW_SELF_APPROVAL": "true"},
        "forge-coder-claude.yml",
        "",
        id="TF4-self-approval-allowed",
    ),
    pytest.param(policy(requester="ALICE"), {}, "", "You opened this request", id="TF4-self-approval-case"),
    pytest.param(policy(requester=None), {}, "", "Could not tell who opened", id="TF4-requester-unknown"),
    pytest.param(
        policy(comments=[cm(plan("infra/main.bicep", app=2), T)], role="write"),
        {"FORGE_SENSITIVE_PATHS": "infra/"},
        "",
        "admin or maintain",
        id="TF4-sensitive-plan-path-write",
    ),
    pytest.param(
        policy(files=["ci.yml"], role="write"),
        {"FORGE_SENSITIVE_PATHS": "ci.yml"},
        "",
        "ci.yml",
        id="TF4-sensitive-pr-file-write",
    ),
    pytest.param(
        policy(comments=[cm(plan("infra/main.bicep", app=2), T)], role="maintain"),
        {"FORGE_SENSITIVE_PATHS": "infra/"},
        "forge-coder-claude.yml",
        "",
        id="TF4-sensitive-maintain",
    ),
    pytest.param(
        policy(comments=[cm(plan("infra/main.bicep", app=2), T)], perm="admin"),
        {"FORGE_SENSITIVE_PATHS": "infra/"},
        "forge-coder-claude.yml",
        "",
        id="TF4-sensitive-admin",
    ),
    pytest.param(policy(), {"FORGE_SENSITIVE_PATHS": "infra/"}, "forge-coder-claude.yml", "", id="TF4-not-sensitive"),
    pytest.param(
        policy(comments=[cm(plan("infra-docs/x", app=2), T)]),
        {"FORGE_SENSITIVE_PATHS": "infra/"},
        "forge-coder-claude.yml",
        "",
        id="TF4-segment-boundary",
    ),
    pytest.param(
        policy(comments=[cm(plan("INFRA/main.bicep", app=2), T)], role="write"),
        {"FORGE_SENSITIVE_PATHS": "infra/"},
        "",
        "admin or maintain",
        id="TF4-case-insensitive",
    ),
    pytest.param(
        policy(comments=[cm(plan("src/../infra/x.bicep", app=2), T)], role="write"),
        {"FORGE_SENSITIVE_PATHS": "infra/"},
        "",
        "admin or maintain",
        id="TF4-traversal",
    ),
    pytest.param(
        policy(comments=[cm(plan("infra/main.bicep", app=2), T)], fail_role_after=True),
        {"FORGE_SENSITIVE_PATHS": "infra/"},
        "",
        "unknown",
        id="TF4-role-unknown",
    ),
    pytest.param(
        policy(fail=[lambda a: a[1].endswith("/files")]),
        {"FORGE_SENSITIVE_PATHS": "infra/"},
        "",
        "Could not list",
        id="TF4-files-unknown",
    ),
    pytest.param(
        policy(comments=[cm(plan("src/a.cs", app=2), T)], files=["db/x.sql"], role="write"),
        {"FORGE_SENSITIVE_PATHS": "infra/ ,\ndb"},
        "",
        "db/x.sql",
        id="TF4-list-parsing",
    ),
    pytest.param(
        policy(comments=[cm(plan("infra/main.bicep", app=2), T)], role="write"),
        {},
        "forge-coder-claude.yml",
        "",
        id="TF4-no-config",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("state", "env", "dispatch", "note"), TF4)
def test_tf4_approval_policy(
    state: dict[str, Any], env: dict[str, str], dispatch: str, note: str, capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = human("ready-for-dev", FakeGh(**state), capsys, **env)
    assert outcome.hub.dispatched() == ([dispatch] if dispatch else [])
    assert note in posted(outcome)


# ---------------------------------------------------------------- TF5: test_scope_after_implementation
def coder(files: list[str], planned: str, **more: Any) -> FakeGh:
    return FakeGh(
        labels=["forge"],
        pulls=P7,
        files=files,
        comments=[cm(planned, "2026-11-18T08:00:00Z"), cm(result("coder", "ready-for-review"), T)],
        **more,
    )


TF5: list[Any] = [
    pytest.param(
        ["src/b.cs"],
        plan("src/a.cs"),
        {},
        {},
        "",
        "outside the paths the approved plan declares",
        id="TF5-file-outside-the-plan",
    ),
    pytest.param(
        ["README.md"],
        plan("README.md"),
        {},
        {},
        "forge-reviewer-claude.yml",
        "",
        id="TF5-a-root-file-the-plan-declares",
    ),
    pytest.param(
        ["src/x/y.cs"],
        plan("src/"),
        {},
        {},
        "forge-reviewer-claude.yml",
        "",
        id="TF5-a-directory-the-plan-declares",
    ),
    pytest.param(
        ["src/auth/login.cs"],
        plan("src/"),
        {"FORGE_SENSITIVE_PATHS": "src/auth/"},
        {},
        "",
        "did not declare",
        id="TF5-sensitive-under-a-declared-directory",
    ),
    pytest.param(
        ["src/auth/login.cs"],
        plan("src/auth/"),
        {"FORGE_SENSITIVE_PATHS": "src/auth/"},
        {},
        "forge-reviewer-claude.yml",
        "",
        id="TF5-sensitive-and-declared",
    ),
    pytest.param(
        ["src/a.cs"],
        plan("src/a.cs"),
        {},
        {"fail_comments_after": 2},
        "",
        "Could not read the paths",
        id="TF5-plan-lookup-fails",
    ),
    pytest.param(
        ["src/a.cs"],
        "## Planner result: ready-for-review\n\n```yaml\nstatus: ready-for-review\npaths: src\n```\n",
        {},
        {},
        "",
        "Could not read the paths",
        id="TF5-unreadable-plan-paths",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("files", "planned", "env", "extra", "dispatch", "note"), TF5)
def test_tf5_scope_after_implementation(
    files: list[str],
    planned: str,
    env: dict[str, str],
    extra: dict[str, Any],
    dispatch: str,
    note: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = agent("coder", coder(files, planned, **extra), capsys, **env)
    assert outcome.hub.dispatched() == ([dispatch] if dispatch else [])
    assert note in posted(outcome)


# ---------------------------------------------------------------- TF6: test_the_label_event_is_checked_on_the_issue
def event(label: str, actor: str) -> dict[str, Any]:
    return {"event": "labeled", "label": {"name": label}, "actor": {"login": actor}}


TF6: list[Any] = [
    pytest.param(
        None,
        {},
        "forge-coder-claude.yml",
        {"forge", "ready-for-dev"},
        id="TF6-claimed-by-the-one-who-added-it",
    ),
    pytest.param(
        [event("ready-for-dev", "mallory")],
        {},
        "",
        {"forge", "spec-review", "ready-for-dev"},
        id="TF6-someone-else-added-it",
    ),
    pytest.param(
        [event("ready-for-dev", "mallory"), event("ready-for-dev", "Alice")],
        {},
        "forge-coder-claude.yml",
        {"forge", "ready-for-dev"},
        id="TF6-the-last-labeling-counts",
    ),
    pytest.param(
        [event("forge", "alice")],
        {},
        "",
        {"forge", "spec-review", "ready-for-dev"},
        id="TF6-only-that-label-counts",
    ),
    pytest.param("fail", {}, "", {"forge", "spec-review", "ready-for-dev"}, id="TF6-events-unreadable"),
]  # fmt: skip


@pytest.mark.parametrize(("events", "env", "dispatch", "want"), TF6)
def test_tf6_the_label_event_is_checked(
    events: Any, env: dict[str, str], dispatch: str, want: set[str], capsys: pytest.CaptureFixture[str]
) -> None:
    state = appr(labels=["forge", "spec-review", "ready-for-dev"], requester="bob")
    if events == "fail":
        state["fail"] = [lambda a: a[1].endswith("/events")]
    elif events is not None:
        state["events"] = events
    outcome = human("ready-for-dev", FakeGh(**state), capsys, **env)
    assert outcome.hub.dispatched() == ([dispatch] if dispatch else []) and labels_of(outcome) == want


def test_tf6_a_label_that_is_not_on_the_issue_or_not_handled_changes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    gone = human("ready-for-dev", FakeGh(**appr(labels=["forge", "spec-review"])), capsys)
    assert gone.hub.dispatches == [] and labels_of(gone) == {"forge", "spec-review"}
    unknown = human("bug", FakeGh(labels=["forge", "bug"]), capsys)
    assert unknown.hub.dispatches == [] and labels_of(unknown) == {"forge", "bug"}


# ---------------------------------------------------------------- TF7: test_retry_continues_from_the_stage_that_stopped
def stuck(
    *comments: dict[str, Any], labels: tuple[str, ...] = ("forge", "blocked", "retry"), **more: Any
) -> dict[str, Any]:
    return {"labels": list(labels), "comments": list(comments), **more}


PLAN_OK = cm(plan("src/a.cs"), "2026-11-18T08:00:00Z")
TF7: list[Any] = [
    pytest.param("retry", stuck(), "forge-ba-claude.yml", {"forge"}, "", id="TF7-no-result-ba-again"),
    pytest.param(
        "retry",
        stuck(cm(result("ba", "complete"), T)),
        "forge-planner-claude.yml",
        {"forge", "planning"},
        "12",
        id="TF7-ba-done",
    ),
    pytest.param(
        "retry",
        stuck(cm(result("ba", "complete"), T), pulls=P7),
        "forge-planner-claude.yml",
        {"forge", "planning"},
        "7",
        id="TF7-ba-done-plan-pr-exists",
    ),
    pytest.param(
        "retry",
        stuck(cm(result("planner", "ready-for-review", paths=["src/a.cs"]), T), pulls=P7),
        "",
        {"forge", "spec-review"},
        "",
        id="TF7-plan-ready-not-approved",
    ),
    pytest.param(
        "retry",
        stuck(
            cm(result("planner", "ready-for-review", paths=["src/a.cs"]), T),
            pulls=P7,
            labels=("forge", "blocked", "retry", "ready-for-dev"),
        ),
        "forge-coder-claude.yml",
        {"forge", "ready-for-dev"},
        "7",
        id="TF7-plan-approved",
    ),
    pytest.param(
        "retry",
        stuck(PLAN_OK, cm(result("coder", "ready-for-review"), T), pulls=P7, files=["src/a.cs"]),
        "forge-reviewer-claude.yml",
        {"forge"},
        "7",
        id="TF7-coder-done",
    ),
    pytest.param(
        "retry",
        stuck(PLAN_OK, cm(result("coder", "ready-for-review"), T), pulls=P7, files=["src/other.cs"]),
        "",
        {"blocked", "forge"},
        "",
        id="TF7-coder-done-outside-the-plan",
    ),
    pytest.param(
        "retry",
        stuck(
            cm(result("reviewer", "changes-requested"), T),
            pulls=P7,
            labels=("forge", "blocked", "retry", "ready-for-dev"),
        ),
        "forge-planner-claude.yml",
        {"forge", "planning"},
        "7",
        id="TF7-reviewer-asked-for-changes",
    ),
    pytest.param(
        "retry",
        stuck(cm(result("reviewer", "pass"), T), labels=("forge", "blocked", "retry", "ready-for-dev")),
        "",
        {"forge", "needs-review", "ready-for-dev"},
        "",
        id="TF7-reviewer-passed",
    ),
    pytest.param(
        "retry",
        stuck(
            PLAN_OK,
            cm(result("coder", "blocked"), T),
            pulls=P7,
            labels=("forge", "blocked", "retry", "ready-for-dev"),
        ),
        "forge-coder-claude.yml",
        {"forge", "ready-for-dev"},
        "7",
        id="TF7-blocked-coder-runs-again",
    ),
    pytest.param(
        "retry",
        stuck(PLAN_OK, cm(result("coder", "blocked"), T), pulls=P7),
        "",
        {"forge", "spec-review"},
        "",
        id="TF7-blocked-coder-without-approval-waits",
    ),
    pytest.param(
        "retry",
        stuck(cm(result("ba", "needs-clarification"), T)),
        "",
        {"forge", "needs-clarification"},
        "",
        id="TF7-questions-still-open",
    ),
    pytest.param(
        "retry",
        stuck(cm(result("ba", "complete"), T, "mallory")),
        "forge-ba-claude.yml",
        {"forge"},
        "12",
        id="TF7-a-result-by-someone-else-is-not-read",
    ),
    pytest.param(
        "retry",
        {"labels": ["forge", "retry"], "comments": [cm(result("ba", "complete"), T)]},
        "",
        {"forge"},
        "",
        id="TF7-not-blocked-consumed",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("label", "state", "dispatch", "want", "thread"), TF7)
def test_tf7_retry_continues_from_the_stage_that_stopped(
    label: str, state: dict[str, Any], dispatch: str, want: set[str], thread: str, capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = human(label, FakeGh(**state), capsys)
    assert outcome.hub.dispatched() == ([dispatch] if dispatch else []) and labels_of(outcome) == want
    if thread:
        assert outcome.hub.fields_of()["thread"] == thread


def test_tf7_retry_by_a_reader_or_by_someone_who_did_not_add_it_is_ignored(capsys: pytest.CaptureFixture[str]) -> None:
    for state in (stuck(perm="read"), stuck(events=[event("retry", "mallory")])):
        outcome = human("retry", FakeGh(**state), capsys)
        assert outcome.hub.dispatches == [] and labels_of(outcome) == {"forge", "blocked", "retry"}


# ---------------------------------------------------------------- TF8, TF9
def test_tf8_a_plan_without_paths_is_not_approved(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human(
        "ready-for-dev",
        FakeGh(**appr(labels=["forge", "spec-review", "ready-for-dev"], comments=[cm(plan(app=2), T)])),
        capsys,
    )
    assert (
        outcome.hub.dispatches == []
        and labels_of(outcome) == {"forge", "spec-review"}
        and "declares no `paths`" in posted(outcome)
    )


def test_tf9_the_dispatch_shapes(capsys: pytest.CaptureFixture[str]) -> None:
    ba_run = human("forge", FakeGh(labels=["forge"]), capsys)
    assert ba_run.hub.dispatches[0][2] == "forge-ba-claude.yml"
    planner = agent("ba", FakeGh(labels=["forge"], comments=ba("complete")), capsys)
    assert planner.hub.dispatches[0][2] == "forge-planner-claude.yml"
    replan = agent(
        "reviewer",
        FakeGh(labels=["forge"], pulls=P7, comments=[cm(result("reviewer", "changes-requested"), T)]),
        capsys,
    )
    assert replan.hub.dispatches[0][2] == "forge-planner-claude.yml"
    assert replan.hub.fields_of()["pr"] == "7" and replan.hub.fields_of()["ref"] == "forge/issue-12"
    reviewer = agent("coder", FakeGh(labels=["forge"], pulls=P7, files=PLAN_FILE, comments=coder_comments()), capsys)
    assert reviewer.hub.dispatches[0][2] == "forge-reviewer-claude.yml" and reviewer.hub.fields_of()["thread"] == "7"
    for outcome in (ba_run, planner, replan, reviewer):
        assert not any(".lock.yml" in " ".join(d) for d in outcome.hub.dispatches)


# ---------------------------------------------------------------- TA1-TA8: test_await
def start(hub: FakeGh, capsys: pytest.CaptureFixture[str], **more: str) -> Any:
    return human("forge", hub, capsys, **{**AWAIT, **more})


def chain_comments() -> list[dict[str, Any]]:
    return [
        cm(result("ba", "complete"), "2026-11-18T09:05:00Z"),
        cm(plan("src/a.cs"), "2026-11-18T09:10:00Z", "forge[bot]"),
    ]


def test_ta1_the_chain_ba_planner_gate(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(pulls=P7, comments=chain_comments()), capsys)
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml", "forge-planner-claude.yml"] and labels_of(outcome) == {
        "forge",
        "spec-review",
    }


def test_ta1_a_ba_that_asks_ends_the_chain(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(comments=[cm(result("ba", "needs-clarification"), "2026-11-18T09:05:00Z")]), capsys)
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"] and labels_of(outcome) == {
        "forge",
        "needs-clarification",
    }


def test_ta1_the_stage_limit(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(pulls=P7, comments=chain_comments()), capsys, FORGE_MAX_STAGES="1")
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml", "forge-planner-claude.yml"]
    assert labels_of(outcome) == {"blocked", "forge"} and "too many stages" in posted(outcome)


def test_ta1_no_wait_when_off(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(), capsys, FORGE_AWAIT="0")
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"] and labels_of(outcome) == {"forge"}


def test_ta2_every_dispatch_names_the_target_repository(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(pulls=P7, comments=chain_comments()), capsys)
    assert [
        d for d in outcome.hub.dispatches if "target_repo_name=r" in d[-1] or "target_repo_name=r" in d
    ].__len__() == 2


def test_ta3_a_run_that_never_appears(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(FakeGh(labels=["forge"]), capsys)
    assert (
        outcome.hub.dispatched() == ["forge-ba-claude.yml"]
        and labels_of(outcome) == {"blocked", "forge"}
        and "did not start" in posted(outcome)
    )


def test_ta3_decoy_and_stale_runs_are_ignored(capsys: pytest.CaptureFixture[str]) -> None:
    runs = {
        "forge-ba-claude.yml": [
            run_json(99, "forge-ba-claude o/x#12", "2026-11-18T09:00:06Z"),
            run_json(98, title("ba"), "2026-11-18T08:00:00Z"),
        ]
    }
    outcome = start(FakeGh(labels=["forge"], runs=runs), capsys)
    assert labels_of(outcome) == {"blocked", "forge"} and "did not start" in posted(outcome)


def test_ta3_a_run_created_just_before_the_dispatch_counts(capsys: pytest.CaptureFixture[str]) -> None:
    runs = {
        "forge-ba-claude.yml": [run_json(101, title("ba"), "2026-11-18T08:59:25Z")]
    }  # 25 s before since: inside the margin
    outcome = start(chain(runs=runs), capsys, FORGE_MAX_STAGES="1")
    assert "[forge] waiting for ba run 101\n" in outcome.err


def test_ta4_failures(capsys: pytest.CaptureFixture[str]) -> None:
    failed = start(chain(run_info={"101": {"status": "completed", "conclusion": "failure"}}), capsys)
    assert "ended with" in posted(failed) and labels_of(failed) == {"blocked", "forge"}
    slow = start(chain(run_info={"101": {"status": "in_progress"}}), capsys, AWAIT_MAX="0")
    assert "did not finish" in posted(slow)
    budget = chain(
        run_info={"101": {"status": "in_progress"}},
        fail=[lambda a: a[0] == "workflow" and "forge-orchestrator.yml" in a],
    )
    assert "token" in posted(start(budget, capsys, FORGE_TOKEN_BUDGET="0"))
    stale = chain(comments=[cm(result("ba", "complete"), "2026-11-18T08:00:00Z")])
    assert "no result" in posted(start(stale, capsys))


def test_ta5_the_hand_off_when_the_token_runs_out(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(run_info={"101": {"status": "in_progress"}}), capsys, FORGE_TOKEN_BUDGET="0")
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml", "forge-orchestrator.yml"]
    fields = outcome.hub.fields_of()
    assert {k: fields[k] for k in ("target", "issue", "agent", "since", "stages")} == {
        "target": "o/r",
        "issue": "12",
        "agent": "ba",
        "since": "2026-11-18T08:59:50Z",
        "stages": "0",
    }
    assert re.fullmatch(r"[0-9]+", fields["waited"])


@pytest.mark.parametrize(
    ("raw", "want"),
    [
        pytest.param("", 3300, id="TA6-empty"),
        pytest.param("30", 30, id="TA6-30"),
        pytest.param("99999", 3300, id="TA6-capped"),
        pytest.param("x", 3300, id="TA6-malformed"),
        pytest.param(" 60 ", 60, id="TA6-trimmed"),
    ],
)
def test_ta6_the_token_budget_is_capped(raw: str, want: int) -> None:
    assert token_budget(raw) == want


def test_ta7_resume_reads_the_result_and_dispatches_the_planner(capsys: pytest.CaptureFixture[str]) -> None:
    hub = chain(pulls=P7, comments=chain_comments())
    outcome = go(hub, capsys, {"FORGE_KIND": "resume", "P_AGENT": "ba", "P_SINCE": "2026-11-18T08:59:50Z"}, **AWAIT)
    assert (
        outcome.hub.dispatched() == ["forge-planner-claude.yml"]
        and "forge-ba-claude.yml" not in outcome.hub.dispatched()
    )


@pytest.mark.parametrize(
    ("env", "note"),
    [
        pytest.param({"P_WAITED": "1000"}, "did not finish", id="TA7-time-already-waited"),
        pytest.param({"FORGE_NOW": "2026-11-18T09:20:00Z"}, "did not finish", id="TA7-queue-time-before-the-resume"),
        pytest.param({"P_STAGES": "12"}, "too many stages", id="TA7-stages-already-spent"),
    ],
)
def test_ta7_resume_counts_what_was_already_spent(
    env: dict[str, str], note: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = chain(run_info={"101": {"status": "in_progress"}})
    outcome = go(
        hub,
        capsys,
        {"FORGE_KIND": "resume", "P_AGENT": "ba", "P_SINCE": "2026-11-18T08:59:50Z"},
        **{**AWAIT, "AWAIT_MAX": "900", **env},
    )
    assert note in posted(outcome)


def test_ta7_bad_inputs_do_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = go(
        FakeGh(labels=["forge"]),
        capsys,
        {"FORGE_KIND": "resume", "P_AGENT": "infra", "P_SINCE": "2026-11-18T08:59:50Z"},
        **AWAIT,
    )
    assert outcome.hub.dispatches == [] and labels_of(outcome) == {"forge"}


@pytest.mark.parametrize(
    "conclusion",
    [
        pytest.param(c, id=f"TA8-{c}")
        for c in ("failure", "timed_out", "cancelled", "action_required", "neutral", "skipped")
    ],
)
def test_ta8_a_run_that_did_not_succeed_is_never_retried_on_another_engine(
    conclusion: str, capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = start(chain(run_info={"101": {"status": "completed", "conclusion": conclusion}}), capsys)
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"] and "ended with" in posted(outcome)


def test_ta8_success_without_a_result_and_a_failed_run_with_a_result(capsys: pytest.CaptureFixture[str]) -> None:
    none = start(chain(), capsys)
    assert none.hub.dispatched() == ["forge-ba-claude.yml"] and "produced no result" in posted(none)
    failed = start(
        chain(
            run_info={"101": {"status": "completed", "conclusion": "failure"}},
            comments=[cm(result("ba", "complete"), "2026-11-18T09:05:00Z")],
        ),
        capsys,
    )
    assert failed.hub.dispatched() == ["forge-ba-claude.yml"] and "ended with" in posted(failed)


# ---------------------------------------------------------------- TC1-TC25: tests of the Python reference,
# asserted on orchestrate.cs
@pytest.mark.parametrize("missing", [pytest.param(k, id=f"TC1-{k}") for k in BASE_ENV])
def test_tc1_a_missing_variable_exits_1_with_the_csharp_message(
    missing: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh()
    assert run({k: v for k, v in BASE_ENV.items() if k != missing}, process=hub) == 1
    # the Python reference said KeyError('VAR'); orchestrate.cs says KeyNotFoundException with a message
    assert capsys.readouterr().err == f"[forge] error: KeyNotFoundException: missing environment variable {missing}\n"
    assert hub.calls == []


def test_tc2_non_digit_counts_read_as_zero(capsys: pytest.CaptureFixture[str]) -> None:
    bad = start(FakeGh(labels=["forge"]), capsys, P_STAGES="x", P_WAITED="y")
    assert "did not start" in posted(bad)
    over = start(FakeGh(labels=["forge"]), capsys, P_STAGES="5", FORGE_MAX_STAGES="3")
    assert "too many stages" in posted(over)


@pytest.mark.parametrize("kind", [pytest.param("", id="TC3-empty"), pytest.param("bogus", id="TC3-bogus")])
def test_tc3_an_unknown_kind_exits_1_without_gh(kind: str, capsys: pytest.CaptureFixture[str]) -> None:
    outcome = go(FakeGh(), capsys, FORGE_KIND=kind)
    assert (outcome.code, outcome.err) == (1, f"[forge] unknown kind {kind}\n") and not outcome.hub.gh_called()


def test_tc4_a_failed_label_read_is_a_forge_error_not_a_runtime_error(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: a[1].endswith("/labels")])
    outcome = human("forge", hub, capsys)
    assert (
        outcome.code == 1
        and "[forge] error: ForgeError: gh api repos/o/r/issues/12/labels failed (1): boom: failed" in outcome.err
    )
    assert hub.posted == [] and hub.dispatches == [] and labels_of(outcome) == {"forge"}


def test_tc5_an_unreadable_stage_limit_is_a_format_exception_after_the_dispatch(
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = start(FakeGh(labels=["forge"]), capsys, FORGE_MAX_STAGES="many")
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"] and outcome.code == 1
    assert "[forge] error: FormatException: The input string 'many' was not in a correct format." in outcome.err
    assert outcome.hub.posted == [] and labels_of(outcome) == {"forge"}


def test_tc6_a_comment_without_a_creation_time_is_a_forge_error_not_a_type_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = FakeGh(
        labels=["forge"], raw={"GET repos/o/r/issues/12/comments": '{"body":"## BA result: x","created_at":null}'}
    )
    outcome = agent("ba", hub, capsys)
    assert (outcome.code, outcome.err) == (1, "[forge] error: ForgeError: a comment has no creation time\n")


def test_tc7_every_stderr_line_has_the_prefix_and_stdout_is_empty(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(pulls=P7, comments=chain_comments()), capsys)
    assert outcome.err != "" and all(line.startswith("[forge] ") for line in outcome.err.strip().split("\n"))
    assert capsys.readouterr().out == ""


def test_tc8_only_workflow_run_uses_the_engine_token(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = start(chain(pulls=P7, comments=chain_comments()), capsys)
    engine = {
        c.args[0] if c.args[0] == "workflow" else c.args[1].split("/")[1] if "/actions/" in c.args[1] else "?"
        for c in outcome.hub.calls
        if c.token == "engine-token"
    }
    assert engine == {"workflow", "eng"} or engine <= {"workflow", "eng", "?"}
    assert all(
        c.token == "target-token" for c in outcome.hub.calls if c.args[0] == "api" and "/actions/" not in c.args[1]
    )


def test_tc9_ensure_labels_sends_nine_posts_and_failures_do_not_stop_it(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: a[:4] == ("api", "-X", "POST", "repos/o/r/labels")])
    human("forge", hub, capsys)
    assert len([a for a in hub.argv() if a[:4] == ("api", "-X", "POST", "repos/o/r/labels")]) == 9


def test_tc10_a_result_without_a_user_is_untrusted_for_a_non_empty_bot_login(
    capsys: pytest.CaptureFixture[str],
) -> None:
    untrusted = agent("ba", FakeGh(labels=["forge"], comments=ba("complete", user=None)), capsys)
    assert "produced no result comment" in posted(untrusted)
    trusted = agent("ba", FakeGh(labels=["forge"], comments=ba("complete")), capsys)
    assert trusted.hub.dispatched() == ["forge-planner-claude.yml"]


def test_tc11_no_sender(capsys: pytest.CaptureFixture[str]) -> None:
    from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator

    hub = FakeGh()
    assert Orchestrator(dict(BASE_ENV), process=hub).require_human_writer("") is False
    assert capsys.readouterr().err == "[forge] no sender\n" and not hub.gh_called()


def test_tc12_a_failed_user_lookup(capsys: pytest.CaptureFixture[str]) -> None:
    from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator

    hub = FakeGh(fail=[lambda a: a[1] == "users/alice"])
    assert Orchestrator(dict(BASE_ENV), process=hub).require_human_writer("alice") is False
    assert capsys.readouterr().err == "[forge] cannot resolve alice\n"


def test_tc13_a_failed_permission_lookup(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: "collaborators" in a[1]])
    outcome = human("forge", hub, capsys)
    assert "[forge] no permission for alice\n[forge] ignored: sender is not an authorized human\n" in outcome.err
    assert (
        outcome.hub.dispatches == []
        and labels_of(outcome) == {"forge"}
        and not any("POST" in a or "DELETE" in a for a in hub.argv())
    )


def test_tc14_a_coder_result_without_a_planner_result(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent(
        "coder",
        FakeGh(labels=["forge"], pulls=P7, files=["src/a.cs"], comments=[cm(result("coder", "ready-for-review"), T)]),
        capsys,
    )
    assert "Could not read the paths of the approved plan" in posted(outcome) and outcome.hub.dispatches == []


def test_tc15_a_file_listing_failure(capsys: pytest.CaptureFixture[str]) -> None:
    hub = coder(["src/a.cs"], plan("src/a.cs"), fail=[lambda a: a[1].endswith("/files")])
    outcome = agent("coder", hub, capsys)
    assert (
        "Could not list the files the implementation changed, so it is not reviewed." in posted(outcome)
        and outcome.hub.dispatches == []
    )


def test_tc16_the_human_event_gate(capsys: pytest.CaptureFixture[str]) -> None:
    for event_name, action, label in (
        ("issues", "edited", "forge"),
        ("issues", "labeled", "bug"),
        ("issues", "labeled", ""),
        ("pull_request", "labeled", "forge"),
    ):
        outcome = go(
            FakeGh(),
            capsys,
            {"FORGE_KIND": "human", "P_EVENT": event_name, "P_ACTION": action, "P_LABEL": label, "P_SENDER": "alice"},
        )
        assert (
            outcome.err
            == "[forge] ignored: only the labels forge, ready-for-dev, clarified and retry are human events\n"
        )
        assert not outcome.hub.gh_called()


def test_tc17_start_without_the_forge_label(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"], events=[event("forge", "alice")]), capsys)
    assert outcome.hub.dispatched() == ["forge-ba-claude.yml"]
    from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator

    orchestrator = Orchestrator(dict(BASE_ENV), process=FakeGh(labels=[]))
    orchestrator.start_request()
    assert "forge label is not on the issue any more\n" in capsys.readouterr().err


def test_tc18_no_plan_pull_request_on_approval(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("ready-for-dev", FakeGh(**appr(labels=["forge", "spec-review", "ready-for-dev"], pulls=[])), capsys)
    assert "No open plan pull request was found for branch `forge/issue-12`." in posted(
        outcome
    ) and "**Not approved.**" in posted(outcome)


def test_tc19_no_planner_result_on_approval(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human(
        "ready-for-dev", FakeGh(**appr(labels=["forge", "spec-review", "ready-for-dev"], comments=[])), capsys
    )
    assert "No planner result was found." in posted(outcome)


def test_tc20_a_plan_that_needs_clarification_is_not_ready(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(
        **appr(
            labels=["forge", "spec-review", "ready-for-dev"], comments=[cm(result("planner", "needs-clarification"), T)]
        )
    )
    assert "The latest plan is not ready for review." in posted(human("ready-for-dev", hub, capsys))


def test_tc21_retry_with_no_stage_to_continue_from(capsys: pytest.CaptureFixture[str]) -> None:
    done = human("retry", FakeGh(**stuck(cm(result("coder", "complete"), T))), capsys)
    assert "The latest result is `coder/complete`, so there is no stage to continue from." in posted(done)
    bare = human("retry", FakeGh(**stuck(cm("## Coder result: x\n", T))), capsys)
    assert "`coder/unknown`" in posted(bare)


def test_tc22_retry_of_a_review_without_a_pull_request(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("retry", FakeGh(**stuck(cm(result("reviewer", "blocked"), T))), capsys)
    assert "There is no plan pull request to review." in posted(outcome) and outcome.hub.dispatches == []


def test_tc23_a_blocked_coder_blocks_the_request(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("coder", FakeGh(labels=["forge"], comments=[cm(result("coder", "blocked"), T)]), capsys)
    assert "The `coder` agent reported that it is blocked. Its result comment explains why." in posted(outcome)
    assert "blocked" in labels_of(outcome)


@pytest.mark.parametrize(
    ("target", "issue", "name"),
    [
        pytest.param('o/r"x', "12", "ba", id="TC24-target"),
        pytest.param("o/r", "12a", "ba", id="TC24-issue"),
        pytest.param("o/r", "12", "BA", id="TC24-agent-upper"),
        pytest.param("o/r", "12", "ba1", id="TC24-agent-digit"),
    ],
)
def test_tc24_find_run_returns_empty_without_a_call_for_a_bad_name(target: str, issue: str, name: str) -> None:
    from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator

    hub = FakeGh()
    assert (
        Orchestrator({**BASE_ENV, "TARGET": target, "ISSUE": issue}, process=hub).find_run(name, "2026-11-18T08:59:50Z")
        == ""
    )
    assert hub.calls == []


def test_tc25_find_run_needs_a_valid_since() -> None:
    from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator

    hub = FakeGh(runs={"forge-ba-claude.yml": [run_json(555, title("ba"), "2026-11-18T09:00:05Z")]})
    orchestrator = Orchestrator(dict(BASE_ENV), process=hub)
    assert orchestrator.find_run("ba", "2026-11-18 08:59:00") == "" and hub.calls == []
    assert orchestrator.find_run("ba", "2026-11-18T08:59:00Z") == "555"


# ---------------------------------------------------------------- TS1, TL1-TL5
@pytest.mark.skip(
    reason="TS1 asserts that the git snapshot 470a3f9 holds orchestrate.py, intake.py and the workflow: "
    "it tests the old Python reference's history, not an orchestrate.cs rule"
)
def test_ts1_the_snapshot_is_the_reference() -> None:
    raise AssertionError("not applicable")


WORKFLOW = (Path(__file__).resolve().parents[4] / ".github/workflows/forge-orchestrator.yml").read_text(
    encoding="utf-8"
)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(t, id=f"TL1-{t}")
        for t in ("malformed sender", "label not handled", "malformed target", "target is not on the allowlist")
    ],
)
def test_tl1_the_resolve_step_validates_in_the_workflow_not_in_the_script(text: str) -> None:
    # the resolve step is bash in the workflow; the behaviour is read from its text (not run here)
    assert f'skip "{text}"' in WORKFLOW


def test_tl2_an_unreadable_interval_is_a_format_exception_after_the_dispatch_and_zero_is_fine(
    capsys: pytest.CaptureFixture[str],
) -> None:
    bad = start(FakeGh(labels=["forge"]), capsys, AWAIT_INTERVAL="soon")
    assert bad.hub.dispatched() == ["forge-ba-claude.yml"]
    assert bad.err.endswith("[forge] error: FormatException: The input string 'soon' was not in a correct format.\n")
    zero = start(FakeGh(labels=["forge"]), capsys, AWAIT_INTERVAL="0")
    assert "error" not in zero.err


def test_tl3_nothing_reads_a_delivery_value() -> None:
    source = Path(__file__).resolve().parents[4] / ".github/forge/orchestrate.cs"
    ported = sorted((Path(__file__).resolve().parents[4] / "src/agentic_forge/entrypoints/orchestrate").glob("*.py"))
    assert "delivery" not in source.read_text(encoding="utf-8").lower()
    assert all("delivery" not in path.read_text(encoding="utf-8").lower() for path in ported)


@pytest.mark.skip(
    reason="TL4 is about the intake workflow hard-coding the engine repository and branch: not orchestrator behaviour"
)
def test_tl4_the_intake_workflow_names_the_engine() -> None:
    raise AssertionError("not applicable")


@pytest.mark.parametrize("kind", [pytest.param(None, id="TL5-unset"), pytest.param("x", id="TL5-x")])
def test_tl5_an_unset_or_unknown_kind_exits_1_without_gh(kind: str | None, capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh()
    env = dict(BASE_ENV) if kind is None else {**BASE_ENV, "FORGE_KIND": kind}
    assert run(env, process=hub) == 1
    assert capsys.readouterr().err == f"[forge] unknown kind {kind or ''}\n" and not hub.gh_called()
