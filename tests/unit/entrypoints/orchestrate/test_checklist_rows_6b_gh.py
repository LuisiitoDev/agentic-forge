"""Checklist 6b, sections 3 to 5: every gh argv shape, the labels and comment writes, reading and trusting results
(rows B29-B62)."""

from __future__ import annotations

import json
from typing import Any

import pytest
from orchestrator_fakes import BOT, FakeClock, FakeGh, agent, cm, human, plan, result

from agentic_forge.entrypoints.orchestrate.forge_error import ForgeError
from agentic_forge.entrypoints.orchestrate.orchestrator import MARK, Orchestrator

P7 = [{"number": 7}]
T = "2026-11-18T10:00:00Z"
TARGET = "target-token"
ENGINE = "engine-token"


def orch(hub: FakeGh, **env: str) -> Orchestrator:
    base = {
        "TARGET": "o/r",
        "ISSUE": "12",
        "TARGET_TOKEN": TARGET,
        "ENGINE_TOKEN": ENGINE,
        "ENGINE_REPO": "eng/forge",
        "ENGINE_REF": "main",
        "FORGE_BOT_LOGIN": BOT,
        "RUN_URL": "https://example.test/run",
    }
    clock = FakeClock()
    return Orchestrator(
        {**base, **env}, process=hub, monotonic=clock.monotonic, sleep=clock.sleep, utc_now=clock.utc_now
    )


def seen(hub: FakeGh, *args: str) -> list[str]:
    """The tokens of the calls whose argv is exactly `args`."""
    return [call.token for call in hub.calls if call.args == args]


def approval(**more: Any) -> FakeGh:
    state: dict[str, Any] = {
        "labels": ["forge", "spec-review", "ready-for-dev"],
        "pulls": P7,
        "comments": [cm(plan("src/a.cs"), T)],
        "files": ["src/a.cs"],
    }
    state.update(more)
    return FakeGh(**state)


# ---------------------------------------------------------------- section 3: the argv shapes
def test_b29_g1_issue_labels(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"]), capsys)
    shape = ("api", "repos/o/r/issues/12/labels", "--paginate", "--jq", ".[].name")
    assert seen(outcome.hub, *shape)[0] == TARGET
    with pytest.raises(ForgeError, match="failed"):
        orch(FakeGh(fail=[lambda a: a == shape])).issue_labels()  # strict


def test_b30_g2_add_label() -> None:
    hub = FakeGh()
    orch(hub).add_label("planning")
    assert seen(hub, "api", "-X", "POST", "repos/o/r/issues/12/labels", "-f", "labels[]=planning") == [TARGET]
    assert "planning" in hub.labels


def test_b31_g3_remove_label_url_escaped_and_not_strict() -> None:
    hub = FakeGh(fail=[lambda a: "DELETE" in a])
    orch(hub).remove_label("needs clarification/é")
    assert seen(hub, "api", "-X", "DELETE", "repos/o/r/issues/12/labels/needs%20clarification%2F%C3%A9") == [TARGET]


def test_b32_g4_comment_body_is_the_mark_a_newline_and_the_text() -> None:
    hub = FakeGh()
    orch(hub).post_comment("hello\nworld")
    assert seen(hub, "api", "-X", "POST", "repos/o/r/issues/12/comments", "-f", f"body={MARK}\nhello\nworld") == [
        TARGET
    ]
    assert MARK == "<!-- forge:orchestrator -->"


def test_b33_g5_nine_label_creations() -> None:
    hub = FakeGh()
    orch(hub).ensure_labels()
    want = [
        ("api", "-X", "POST", "repos/o/r/labels", "-f", f"name={name}", "-f", "color=5319e7")
        for name in (
            "forge",
            "ready-for-dev",
            "clarified",
            "retry",
            "needs-clarification",
            "planning",
            "spec-review",
            "needs-review",
            "blocked",
        )
    ]
    assert hub.argv() == want
    assert {call.token for call in hub.calls} == {TARGET}


def test_b34_g6_comments_of_the_issue_and_of_the_pull_request() -> None:
    hub = FakeGh()
    orchestrator = orch(hub)
    orchestrator.comments_of("12")
    orchestrator.comments_of("7")
    assert hub.argv() == [
        ("api", "repos/o/r/issues/12/comments", "--paginate", "--jq", ".[]"),
        ("api", "repos/o/r/issues/7/comments", "--paginate", "--jq", ".[]"),
    ]
    assert {call.token for call in hub.calls} == {TARGET}


def test_b35_g7_the_plan_pull_request_head_is_owner_colon_branch_and_not_encoded() -> None:
    hub = FakeGh(pulls=P7)
    assert orch(hub).plan_pr() == "7"
    assert hub.argv() == [("api", "repos/o/r/pulls?head=o:forge/issue-12&state=open", "--jq", ".[0].number // empty")]
    path = "repos/Some-Owner/the.repo/pulls?head=Some-Owner:forge/issue-3&state=open"
    other = FakeGh(raw={f"GET {path}": "9\n"})
    assert orch(other, TARGET="Some-Owner/the.repo", ISSUE="3").plan_pr() == "9"
    assert other.argv()[0][1] == path


def test_b36_g8_dispatch_argv() -> None:
    hub = FakeGh()
    orch(hub).dispatch("forge-coder", "7", "-f", "pr=7", "-f", "ref=forge/issue-12")
    assert hub.argv() == [
        (
            "workflow",
            "run",
            "forge-coder-claude.yml",
            "--repo",
            "eng/forge",
            "--ref",
            "main",
            "-f",
            "target=o/r",
            "-f",
            "issue=12",
            "-f",
            "thread=7",
            "-f",
            "target_repo_name=r",
            "-f",
            "pr=7",
            "-f",
            "ref=forge/issue-12",
        )
    ]
    assert hub.calls[0].token == ENGINE


def test_b37_g9_the_sender_lookup(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"]), capsys)
    assert seen(outcome.hub, "api", "users/alice", "--jq", ".type") == [TARGET]


def test_b38_g10_the_permission_lookup(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"]), capsys)
    assert seen(outcome.hub, "api", "repos/o/r/collaborators/alice/permission", "--jq", ".permission") == [TARGET]


def test_b39_g11_the_requester_and_an_unreadable_one_is_unknown(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("ready-for-dev", approval(requester=None), capsys)
    assert seen(outcome.hub, "api", "repos/o/r/issues/12", "--jq", ".user.login") == [TARGET]
    assert "Could not tell who opened this request" in outcome.hub.posted[0]


def test_b40_g12_the_approver_role(capsys: pytest.CaptureFixture[str]) -> None:
    hub = approval(files=["infra/x"], role="admin")
    outcome = human("ready-for-dev", hub, capsys, FORGE_SENSITIVE_PATHS="infra/")
    assert seen(outcome.hub, "api", "repos/o/r/collaborators/alice/permission", "--jq", ".role_name") == [TARGET]
    assert outcome.hub.dispatched() == ["forge-coder-claude.yml"]


def test_b41_g13_the_files_of_a_pull_request(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("ready-for-dev", approval(), capsys, FORGE_SENSITIVE_PATHS="infra/")
    assert seen(outcome.hub, "api", "repos/o/r/pulls/7/files", "--paginate", "--jq", ".[].filename") == [TARGET]


def test_b42_g14_the_label_events_filter(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"]), capsys)
    flt = '[.[] | select(.event == "labeled" and .label.name == "forge")] | last | .actor.login // empty'
    assert seen(outcome.hub, "api", "repos/o/r/issues/12/events", "--paginate", "--jq", flt) == [TARGET]


def test_b43_g15_the_run_lookup_filter_and_one_page_of_30(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human(
        "forge",
        FakeGh(labels=["forge"]),
        capsys,
        FORGE_AWAIT="1",
        AWAIT_INTERVAL="0",
        AWAIT_FIND_TRIES="1",
        FORGE_NOW="2026-11-18T09:00:30Z",
    )
    flt = (
        '[.workflow_runs[] | select(.display_title == "forge-ba-claude o/r#12" '
        'and .created_at >= "2026-11-18T09:00:00Z")] | sort_by(.created_at) | last | .id // empty'
    )
    path = "repos/eng/forge/actions/workflows/forge-ba-claude.yml/runs?event=workflow_dispatch&per_page=30"
    assert seen(outcome.hub, "api", path, "--jq", flt) == [ENGINE]


def test_b44_g16_the_run_poll(capsys: pytest.CaptureFixture[str]) -> None:
    runs = {
        "forge-ba-claude.yml": [
            {"id": 101, "display_title": "forge-ba-claude o/r#12", "created_at": "2026-11-18T09:00:05Z"}
        ]
    }
    outcome = human(
        "forge",
        FakeGh(labels=["forge"], runs=runs, run_info={"101": {"status": "completed", "conclusion": "failure"}}),
        capsys,
        FORGE_AWAIT="1",
        AWAIT_INTERVAL="0",
        AWAIT_FIND_TRIES="1",
        FORGE_NOW="2026-11-18T08:59:50Z",
    )
    flt = '.status + " " + (.conclusion // "-") + " " + (.run_started_at // "-")'
    assert seen(outcome.hub, "api", "repos/eng/forge/actions/runs/101", "--jq", flt) == [ENGINE]


def test_b45_g17_the_hand_off_dispatch(capsys: pytest.CaptureFixture[str]) -> None:
    runs = {
        "forge-ba-claude.yml": [
            {"id": 101, "display_title": "forge-ba-claude o/r#12", "created_at": "2026-11-18T09:00:05Z"}
        ]
    }
    outcome = human(
        "forge",
        FakeGh(labels=["forge"], runs=runs, run_info={"101": {"status": "queued"}}),
        capsys,
        FORGE_AWAIT="1",
        AWAIT_INTERVAL="0",
        AWAIT_FIND_TRIES="1",
        FORGE_NOW="2026-11-18T08:59:50Z",
        FORGE_TOKEN_BUDGET="0",
        AWAIT_MAX="1000",
    )
    assert outcome.hub.dispatches[-1] == (
        "workflow", "run", "forge-orchestrator.yml", "--repo", "eng/forge", "--ref", "main", "-f", "target=o/r",
        "-f", "issue=12", "-f", "agent=ba", "-f", "since=2026-11-18T08:59:50Z", "-f", "stages=0", "-f", "waited=0",
    )  # fmt: skip
    assert outcome.hub.calls[-1].token == ENGINE


# ---------------------------------------------------------------- section 4: labels and comment writes
def test_b46_issue_labels_split_on_newline_and_has_label_is_exact() -> None:
    hub = FakeGh(labels=["forge", "Blocked"])
    orchestrator = orch(hub)
    assert orchestrator.issue_labels() == ["forge", "Blocked", ""]
    assert (
        orchestrator.has_label("forge")
        and not orchestrator.has_label("blocked")
        and not orchestrator.has_label("FORGE")
    )
    assert orchestrator.has_label("")  # the empty last entry is a member, as in C#


def test_b47_add_label_is_strict(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(
        labels=["forge"], comments=[cm(result("ba", "complete"), T)], fail=[lambda a: "labels[]=planning" in a]
    )
    outcome = agent("ba", hub, capsys)
    assert outcome.code == 1 and "ForgeError: gh api -X failed" in outcome.err
    assert hub.posted == [] and hub.dispatches == []


def test_b48_remove_label_failure_is_ignored(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(
        labels=["forge", "blocked"], comments=[cm(result("ba", "complete"), T)], fail=[lambda a: "DELETE" in a]
    )
    outcome = agent("ba", hub, capsys)
    assert outcome.code == 0
    assert "blocked" in hub.label_set() and "planning" in hub.label_set()  # the label may stay
    assert hub.dispatched() == ["forge-planner-claude.yml"]


def test_b49_post_comment_is_strict_and_starts_with_the_mark(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: a[:3] == ("api", "-X", "POST") and a[3].endswith("/comments")])
    outcome = agent("ba", hub, capsys, CONCLUSION="failure")
    assert outcome.code == 1 and "ForgeError" in outcome.err
    ok = agent("ba", FakeGh(labels=["forge"]), capsys, CONCLUSION="failure")
    assert ok.hub.posted[0].startswith("<!-- forge:orchestrator -->\n**Blocked.** ")


def test_b50_ensure_labels_ignores_failures_and_runs_in_order(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: a[:4] == ("api", "-X", "POST", "repos/o/r/labels")])
    outcome = human("forge", hub, capsys)
    assert outcome.code == 0 and outcome.hub.dispatched() == ["forge-ba-claude.yml"]
    posts = [a for a in hub.argv() if a[:4] == ("api", "-X", "POST", "repos/o/r/labels")]
    assert [p[5] for p in posts] == [
        "name=forge", "name=ready-for-dev", "name=clarified", "name=retry", "name=needs-clarification",
        "name=planning", "name=spec-review", "name=needs-review", "name=blocked",
    ]  # fmt: skip
    assert all(p[6:] == ("-f", "color=5319e7") for p in posts)


def test_b51_set_state_removes_the_other_four_then_adds_even_when_present() -> None:
    hub = FakeGh(labels=["forge", "planning"])
    orch(hub).set_state("planning")
    assert hub.deleted() == ["needs-clarification", "spec-review", "needs-review", "blocked"]
    assert hub.argv()[-1] == ("api", "-X", "POST", "repos/o/r/issues/12/labels", "-f", "labels[]=planning")
    assert hub.labels.count("planning") == 2


def test_b52_clear_state_removes_all_five_in_order() -> None:
    hub = FakeGh(labels=["forge", "blocked", "planning"])
    orch(hub).clear_state()
    assert hub.deleted() == ["needs-clarification", "planning", "spec-review", "needs-review", "blocked"]
    assert hub.labels == ["forge"]


@pytest.mark.parametrize(
    ("scenario", "removes"),
    [
        pytest.param("refuse", True, id="B53-refuse"),
        pytest.param("launch-planner", True, id="B53-launch-planner"),
        pytest.param("planner-ready", True, id="B53-planner-ready"),
        pytest.param("reviewer-changes", True, id="B53-reviewer-changes"),
        pytest.param("start", False, id="B53-start"),
        pytest.param("approve", False, id="B53-approve"),
        pytest.param("fail-stage", False, id="B53-fail-stage"),
        pytest.param("reviewer-pass", False, id="B53-reviewer-pass"),
    ],
)
def test_b53_ready_for_dev_is_removed_only_by_four_paths(
    scenario: str, removes: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    ready = ["forge", "ready-for-dev"]
    if scenario == "refuse":
        hub = FakeGh(labels=[*ready])
        human("ready-for-dev", hub, capsys)
    elif scenario == "launch-planner":
        hub = FakeGh(labels=[*ready, "blocked", "retry"], comments=[cm(result("ba", "complete"), T)])
        human("retry", hub, capsys)
    elif scenario == "planner-ready":
        hub = FakeGh(labels=[*ready, "planning"], pulls=P7, comments=[cm(plan("src/a.cs"), T)])
        agent("planner", hub, capsys)
    elif scenario == "reviewer-changes":
        hub = FakeGh(labels=[*ready], pulls=P7, comments=[cm(result("reviewer", "changes-requested"), T)])
        agent("reviewer", hub, capsys)
    elif scenario == "start":
        hub = FakeGh(labels=[*ready])
        human("forge", hub, capsys)
    elif scenario == "approve":
        hub = approval()
        human("ready-for-dev", hub, capsys)
    elif scenario == "fail-stage":
        hub = FakeGh(labels=[*ready])
        agent("ba", hub, capsys, CONCLUSION="failure")
    else:
        hub = FakeGh(labels=[*ready], comments=[cm(result("reviewer", "pass"), T)])
        agent("reviewer", hub, capsys)
    assert ("ready-for-dev" in hub.deleted()) is removes


# ---------------------------------------------------------------- section 5: results and trust
@pytest.mark.parametrize(
    ("element", "want"),
    [
        pytest.param({"a": "v"}, "v", id="B54-string"),
        pytest.param({"a": 1}, "", id="B54-number"),
        pytest.param({"a": None}, "", id="B54-null"),
        pytest.param({"a": ["x"]}, "", id="B54-array"),
        pytest.param({"b": "v"}, "", id="B54-missing"),
        pytest.param(None, "", id="B54-undefined"),
        pytest.param("a", "", id="B54-not-an-object"),
        pytest.param(["a"], "", id="B54-an-array"),
    ],
)
def test_b54_text_is_a_string_property_or_empty(element: object, want: str) -> None:
    assert Orchestrator.text(element, "a") == want


def listing(hub: FakeGh, **env: str) -> list[Any]:
    return orch(hub, **env).comments_of("12")


@pytest.mark.parametrize(
    "stream",
    [
        pytest.param("[1]", id="B55-array"),
        pytest.param("1", id="B55-number"),
        pytest.param('"text"', id="B55-string"),
        pytest.param("null", id="B55-null"),
        pytest.param('{"body": "x"}', id="B55-no-created-at"),
        pytest.param('{"created_at": 5}', id="B55-number-created-at"),
        pytest.param('{"created_at": null}', id="B55-null-created-at"),
        pytest.param('{"created_at": "a"}\n[2]', id="B55-second-value-bad"),
    ],
)
def test_b55_a_value_without_a_creation_time_fails_closed(stream: str, capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], raw={"GET repos/o/r/issues/12/comments": stream})
    outcome = agent("ba", hub, capsys)
    assert (outcome.code, outcome.err) == (1, "[forge] error: ForgeError: a comment has no creation time\n")
    assert hub.posted == [] and hub.dispatches == [] and hub.label_set() == {"forge"}


def test_b55_values_follow_each_other_in_any_layout() -> None:
    stream = '{"created_at":"a","body":"1"}{"created_at":"b"}\n\n  {"created_at":"c"}'
    comments = listing(FakeGh(raw={"GET repos/o/r/issues/12/comments": stream}))
    assert [(c.body, c.created_at) for c in comments] == [("1", "a"), ("", "b"), ("", "c")]
    assert listing(FakeGh(raw={"GET repos/o/r/issues/12/comments": "  \n"})) == []


@pytest.mark.parametrize(
    ("stream", "name"),
    [
        pytest.param('{"created_at":"a"', "JsonReaderException", id="B55-truncated"),
        pytest.param('{"created_at":"a"} x', "JsonReaderException", id="B55-garbage"),
        pytest.param('{"created_at":"a"} 01', "JsonReaderException", id="B55-leading-zero"),
        pytest.param('{"created_at":"a"} 1"a"', "JsonReaderException", id="B55-number-then-string"),
        pytest.param('{"created_at":"a","n":NaN}', "JsonReaderException", id="B55-nan"),
        pytest.param('{"created_at":"a","n":-Infinity}', "JsonReaderException", id="B55-infinity"),
        pytest.param('{"created_at":"a",}', "JsonReaderException", id="B55-trailing-comma"),
        pytest.param('{"created_at":"a"} // c', "JsonReaderException", id="B55-comment"),
        pytest.param('{"created_at":"a","x":"\x01"}', "JsonReaderException", id="B55-control-character"),
        pytest.param('{"created_at":"a","x":"\\q"}', "JsonReaderException", id="B55-bad-escape"),
        pytest.param('{"created_at":"a"}\x0b{}', "JsonReaderException", id="B55-vertical-tab"),
        pytest.param("[" * 65 + "]" * 65, "JsonReaderException", id="B55-depth-65"),
    ],
)
def test_b55_malformed_json_is_a_json_exception(stream: str, name: str, capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], raw={"GET repos/o/r/issues/12/comments": stream})
    outcome = agent("ba", hub, capsys)
    assert outcome.code == 1
    assert outcome.err.startswith(f"[forge] error: {name}: ")


def test_b55_what_system_text_json_accepts_is_accepted() -> None:
    depth64 = "[" * 63 + "]" * 63  # inside the object: 64 levels
    stream = (
        '{"created_at":"a","x":' + depth64 + ',"n":1e999,"d":"\\ud800"}\n'
        '{"created_at":"b","created_at":"c","body":"\\ud83d\\ude00"}\n'
        '{"cr\\u0065ated_at":"d"}'
    )
    comments = listing(FakeGh(raw={"GET repos/o/r/issues/12/comments": stream}))
    assert [c.created_at for c in comments] == [
        "a",
        "c",
        "d",
    ]  # a duplicate keeps the last; a lone surrogate is not read
    assert comments[1].body == "\U0001f600"


def test_b55_a_string_with_a_lone_surrogate_cannot_be_read_and_is_not_caught() -> None:
    from agentic_forge.entrypoints.orchestrate.dotnet_errors import InvalidOperationException

    for field in ("body", "created_at", "login"):
        user = '"user":{"login":"\\ud800"}' if field == "login" else '"user":null'
        body = '"body":"\\udc00"' if field == "body" else '"body":"ok"'
        created = '"created_at":"\\ud800"' if field == "created_at" else '"created_at":"a"'
        stream = "{" + ",".join([created, body, user]) + "}"
        with pytest.raises(InvalidOperationException):
            listing(FakeGh(raw={"GET repos/o/r/issues/12/comments": stream}))


def test_b56_comment_fields_body_login() -> None:
    stream = "\n".join(
        json.dumps(c)
        for c in [
            {"created_at": "a", "body": "text", "user": {"login": "bob"}},
            {"created_at": "b", "body": 5, "user": None},
            {"created_at": "c", "user": {"login": 7}},
            {"created_at": "d", "body": "x", "user": "bob"},
        ]
    )
    got = [(c.body, c.created_at, c.login) for c in listing(FakeGh(raw={"GET repos/o/r/issues/12/comments": stream}))]
    assert got == [("text", "a", "bob"), ("", "b", ""), ("", "c", ""), ("x", "d", "")]


def test_b57_trusted_results_ask_for_the_pull_request_first_then_the_comments() -> None:
    hub = FakeGh(pulls=P7)
    orch(hub).trusted_results()
    assert [a[1] for a in hub.argv()] == [
        "repos/o/r/pulls?head=o:forge/issue-12&state=open",
        "repos/o/r/issues/12/comments",
        "repos/o/r/issues/7/comments",
    ]
    quiet = FakeGh(pulls=[])
    orch(quiet).trusted_results()
    assert [a[1] for a in quiet.argv()] == [
        "repos/o/r/pulls?head=o:forge/issue-12&state=open",
        "repos/o/r/issues/12/comments",
    ]


@pytest.mark.parametrize(
    ("body", "login", "trusted"),
    [
        pytest.param("## BA result: complete", BOT, True, id="B58-ba"),
        pytest.param("## Planner result:", BOT, True, id="B58-planner"),
        pytest.param("## Coder result:x", BOT, True, id="B58-coder"),
        pytest.param("## Reviewer result: pass", BOT, True, id="B58-reviewer"),
        pytest.param("## BA result: complete", "mallory", False, id="B58-someone-else"),
        pytest.param("## BA result: complete", "FORGE[BOT]", False, id="B58-login-is-ordinal"),
        pytest.param("\n## BA result: complete", BOT, False, id="B58-heading-first"),
        pytest.param("## ba result: complete", BOT, False, id="B58-heading-case"),
        pytest.param("##  BA result:", BOT, False, id="B58-heading-spacing"),
        pytest.param("## Infra result: x", BOT, False, id="B58-other-agent"),
        pytest.param("## BA result", BOT, False, id="B58-no-colon"),
    ],
)
def test_b58_only_the_bots_comments_that_start_with_a_result_heading(body: str, login: str, trusted: bool) -> None:
    got = orch(FakeGh(comments=[cm(body, T, login)])).trusted_results()
    assert (len(got) == 1) is trusted


def test_b59_agent_names_are_lowercased_and_results_ordered_by_ordinal_creation_time() -> None:
    hub = FakeGh(
        pulls=P7,
        comments=[
            cm("## Reviewer result: pass", "2026-11-18T12:00:00Z"),
            cm("## BA result: complete", "2026-11-18T10:00:00Z"),
        ],
        pr_comments=[
            cm("## Planner result: x", "2026-11-18T11:00:00Z"),
            cm("## Coder result: y", "2026-11-18T11:00:00Z"),
        ],
    )
    got = orch(hub).trusted_results()
    assert [agent_ for agent_, _ in got] == ["ba", "planner", "coder", "reviewer"]


def test_b59_the_order_is_utf16_ordinal_and_stable() -> None:
    hub = FakeGh(
        comments=[
            cm("## BA result: 1", "\uffff"),
            cm("## BA result: 2", "\U0001f600"),
            cm("## BA result: 3", "\U0001f600"),
        ]
    )
    got = orch(hub).trusted_results()
    assert [c.body[-1] for _, c in got] == ["2", "3", "1"]  # U+1F600 is D83D DE00 in UTF-16: before U+FFFF


def test_b60_the_latest_result_is_the_newest_with_the_agents_own_heading() -> None:
    hub = FakeGh(
        comments=[
            cm("## BA result: first", "2026-11-18T09:00:00Z"),
            cm("## BA result: second", "2026-11-18T10:00:00Z"),
            cm("## Planner result: p", "2026-11-18T11:00:00Z"),
            cm(" ## BA result: leading space", "2026-11-18T12:00:00Z"),
        ]
    )
    orchestrator = orch(hub)
    latest = orchestrator.latest_result("ba")
    assert latest is not None and latest.body == "## BA result: second"
    assert orchestrator.latest_result("coder") is None
    planner = orchestrator.latest_result("planner")
    assert planner is not None and planner.body == "## Planner result: p"
    assert orchestrator.latest_result("unknown") is None


def test_b61_plan_pr_is_trimmed_and_empty_means_none() -> None:
    assert orch(FakeGh(pulls=[])).plan_pr() == ""
    assert orch(FakeGh(raw={"GET repos/o/r/pulls?head=o:forge/issue-12&state=open": " 7 \n"})).plan_pr() == "7"


def test_b62_plan_pr_is_strict(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result("ba", "complete"), T)], fail=[lambda a: "pulls?head=" in a[1]])
    outcome = agent("ba", hub, capsys)
    assert (
        outcome.code == 1
        and "ForgeError: gh api repos/o/r/pulls?head=o:forge/issue-12&state=open failed" in outcome.err
    )
    assert hub.posted == [] and hub.dispatches == []
