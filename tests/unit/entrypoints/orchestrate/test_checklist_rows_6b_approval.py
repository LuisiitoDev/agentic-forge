"""Checklist 6b, sections 6 to 10b: dispatch, blocked and refused outcomes, authority, the approval policy, the scope
gate before review, starting a request and approving a plan (rows B63-B112)."""

from __future__ import annotations

from typing import Any

import pytest
from orchestrator_fakes import BOT, FakeClock, FakeGh, agent, cm, go, human, plan, result

from agentic_forge.entrypoints.orchestrate.comment import Comment
from agentic_forge.entrypoints.orchestrate.forge_error import ForgeError
from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator

P7 = [{"number": 7}]
T = "2026-11-18T10:00:00Z"
ENV = {
    "TARGET": "o/r",
    "ISSUE": "12",
    "TARGET_TOKEN": "target-token",
    "ENGINE_TOKEN": "engine-token",
    "ENGINE_REPO": "eng/forge",
    "ENGINE_REF": "main",
    "FORGE_BOT_LOGIN": BOT,
    "RUN_URL": "https://example.test/run",
}


def orch(hub: FakeGh, **env: str) -> Orchestrator:
    clock = FakeClock()
    return Orchestrator(
        {**ENV, **env}, process=hub, monotonic=clock.monotonic, sleep=clock.sleep, utc_now=clock.utc_now
    )


def approval(**more: Any) -> FakeGh:
    state: dict[str, Any] = {
        "labels": ["forge", "spec-review", "ready-for-dev"],
        "pulls": P7,
        "comments": [cm(plan("src/a.cs"), T)],
        "files": ["src/a.cs"],
    }
    state.update(more)
    return FakeGh(**state)


def approve(hub: FakeGh, capsys: pytest.CaptureFixture[str], **env: str) -> Any:
    return human("ready-for-dev", hub, capsys, **env)


# ---------------------------------------------------------------- section 6: dispatch, blocked, refused
@pytest.mark.parametrize("name", [pytest.param(n, id=f"B63-{n}") for n in ("ba", "planner", "coder", "reviewer")])
def test_b63_dispatch_names_the_workflow_and_the_fixed_fields(name: str) -> None:
    hub = FakeGh()
    orch(hub).dispatch(f"forge-{name}", "12", "-f", "extra=1")
    args = hub.dispatches[0]
    assert args[:7] == ("workflow", "run", f"forge-{name}-claude.yml", "--repo", "eng/forge", "--ref", "main")
    assert args[7:] == (
        "-f", "target=o/r", "-f", "issue=12", "-f", "thread=12", "-f", "target_repo_name=r", "-f", "extra=1"
    )  # fmt: skip


def test_b64_dispatch_logs_the_workflow_target_issue_and_thread(capsys: pytest.CaptureFixture[str]) -> None:
    orch(FakeGh()).dispatch("forge-coder", "7")
    assert capsys.readouterr().err == "[forge] dispatch forge-coder for o/r#12, result on #7\n"


def test_b65_dispatch_remembers_the_agent_and_the_time_and_the_wait_follows_only_with_await(
    capsys: pytest.CaptureFixture[str],
) -> None:
    orchestrator = orch(FakeGh(), FORGE_NOW="2026-11-18T08:59:50Z")
    orchestrator.dispatch("forge-planner", "12")
    assert (orchestrator.pending_agent, orchestrator.pending_since) == ("planner", "2026-11-18T08:59:50Z")
    orchestrator.dispatch("other", "12")  # a name without the prefix is kept whole
    assert orchestrator.pending_agent == "other"
    off = human("forge", FakeGh(labels=["forge"]), capsys, FORGE_NOW="2026-11-18T08:59:50Z")
    assert off.hub.dispatched() == ["forge-ba-claude.yml"]


def test_b66_dispatch_on_pr_adds_the_pr_and_the_branch() -> None:
    hub = FakeGh()
    orch(hub).dispatch_on_pr("forge-planner", "7")
    assert hub.fields_of() == {
        "target": "o/r", "issue": "12", "thread": "7", "target_repo_name": "r", "pr": "7", "ref": "forge/issue-12",
    }  # fmt: skip
    assert hub.dispatches[0][-4:] == ("-f", "pr=7", "-f", "ref=forge/issue-12")


@pytest.mark.parametrize(
    ("scenario", "thread"),
    [
        pytest.param("ba", "12", id="B67-ba"),
        pytest.param("first-plan", "12", id="B67-first-plan"),
        pytest.param("coder", "7", id="B67-coder"),
        pytest.param("reviewer", "7", id="B67-reviewer"),
        pytest.param("replan", "7", id="B67-replan"),
    ],
)
def test_b67_the_thread_is_the_issue_before_the_plan_pr_exists_and_the_pr_after(
    scenario: str, thread: str, capsys: pytest.CaptureFixture[str]
) -> None:
    if scenario == "ba":
        hub = FakeGh(labels=["forge"])
        human("forge", hub, capsys)
    elif scenario == "first-plan":
        hub = FakeGh(
            labels=["forge", "needs-clarification", "clarified"],
            comments=[cm(result("planner", "needs-clarification"), T)],
        )
        human("clarified", hub, capsys)
    elif scenario == "coder":
        hub = approval()
        approve(hub, capsys)
    elif scenario == "reviewer":
        hub = FakeGh(
            labels=["forge"],
            pulls=P7,
            files=["src/a.cs"],
            comments=[cm(plan("src/a.cs"), "2026-11-18T08:00:00Z"), cm(result("coder", "ready-for-review"), T)],
        )
        agent("coder", hub, capsys)
    else:
        hub = FakeGh(labels=["forge"], pulls=P7, comments=[cm(result("reviewer", "changes-requested"), T)])
        agent("reviewer", hub, capsys)
    assert hub.fields_of()["thread"] == thread


def test_b68_a_replan_without_a_pull_request_dispatches_with_an_empty_thread(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = FakeGh(labels=["forge"], pulls=[], comments=[cm(result("reviewer", "changes-requested"), T)])
    outcome = agent("reviewer", hub, capsys)
    assert outcome.code == 0
    assert hub.fields_of() == {
        "target": "o/r", "issue": "12", "thread": "", "target_repo_name": "r", "pr": "", "ref": "forge/issue-12",
    }  # fmt: skip
    assert "result on #\n" in outcome.err


def test_b69_fail_stage_logs_sets_blocked_and_comments(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "planning", "ready-for-dev"])
    orch(hub).fail_stage("why")
    assert capsys.readouterr().err == "[forge] blocked: why\n"
    assert hub.label_set() == {"forge", "ready-for-dev", "blocked"}
    assert hub.deleted() == ["needs-clarification", "planning", "spec-review", "needs-review"]
    assert len(hub.posted) == 1 and hub.posted[0].startswith("<!-- forge:orchestrator -->\n**Blocked.** why")


def test_b70_fail_stage_keeps_ready_for_dev(capsys: pytest.CaptureFixture[str]) -> None:
    hub = approval(comments=[cm(plan("src/a.cs", app=0), T)])
    approve(hub, capsys)
    assert hub.label_set() == {"blocked", "forge", "ready-for-dev"}


def test_b71_refuse_logs_removes_ready_for_dev_and_comments(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "spec-review", "ready-for-dev"])
    orch(hub).refuse("no")
    assert capsys.readouterr().err == "[forge] refused: no\n"
    assert hub.label_set() == {"forge", "spec-review"}
    assert hub.posted == ["<!-- forge:orchestrator -->\n**Not approved.** no"]


def test_b72_blocked_and_refused_requests_exit_0(capsys: pytest.CaptureFixture[str]) -> None:
    assert agent("ba", FakeGh(), capsys, CONCLUSION="failure").code == 0
    assert human("ready-for-dev", FakeGh(labels=["forge", "ready-for-dev"]), capsys).code == 0


# ---------------------------------------------------------------- section 7: authority
def test_b73_an_empty_sender_is_not_a_human_and_no_gh_call_is_made(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh()
    assert orch(hub).require_human_writer("") is False
    assert capsys.readouterr().err == "[forge] no sender\n"
    assert not hub.gh_called()


def test_b74_an_unresolvable_user_is_not_a_human(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(fail=[lambda a: a[1] == "users/alice"])
    assert orch(hub).require_human_writer("alice") is False
    assert capsys.readouterr().err == "[forge] cannot resolve alice\n"


@pytest.mark.parametrize(
    "kind", [pytest.param("Bot", id="B75-bot"), pytest.param("Organization", id="B75-organization")]
)
def test_b75_a_non_user_is_refused(kind: str, capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(user_type=kind)
    assert orch(hub).require_human_writer("alice") is False
    assert capsys.readouterr().err == f"[forge] alice is a {kind}, not a human\n"
    assert len(hub.calls) == 1  # no permission lookup


def test_b76_an_unreadable_permission_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(fail=[lambda a: "collaborators" in a[1]])
    assert orch(hub).require_human_writer("alice") is False
    assert capsys.readouterr().err == "[forge] no permission for alice\n"


@pytest.mark.parametrize(
    ("perm", "ok"),
    [
        pytest.param("admin", True, id="B77-admin"),
        pytest.param("write", True, id="B77-write"),
        pytest.param("read", False, id="B77-read"),
        pytest.param("triage", False, id="B77-triage"),
        pytest.param("maintain", False, id="B77-maintain"),
        pytest.param("none", False, id="B77-none"),
        pytest.param("Write", False, id="B77-case"),
    ],
)
def test_b77_only_admin_and_write_may_act(perm: str, ok: bool, capsys: pytest.CaptureFixture[str]) -> None:
    assert orch(FakeGh(perm=perm)).require_human_writer("alice") is ok
    err = capsys.readouterr().err
    assert err == ("" if ok else f"[forge] alice has {perm} access, write is required\n")


def test_b78_maintain_cannot_start_or_approve_so_the_sensitive_role_check_is_reached_by_admin_only(
    capsys: pytest.CaptureFixture[str],
) -> None:
    maintainer = human("forge", FakeGh(labels=["forge"], perm="maintain"), capsys)
    assert maintainer.hub.dispatches == [] and "maintain access, write is required" in maintainer.err
    # the sensitive check reads `role_name`, which may say maintain while the permission is write
    hub = approval(files=["infra/x"], role="maintain")
    assert approve(hub, capsys, FORGE_SENSITIVE_PATHS="infra/").hub.dispatched() == ["forge-coder-claude.yml"]


def test_b79_the_sender_is_passed_on_as_received(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"])
    outcome = go(
        hub,
        capsys,
        {"FORGE_KIND": "human", "P_EVENT": "issues", "P_ACTION": "labeled", "P_LABEL": "forge"},
        P_SENDER="Alice",
    )
    paths = [a[1] for a in outcome.hub.argv() if a[0] == "api"]
    assert "users/Alice" in paths and "repos/o/r/collaborators/Alice/permission" in paths


# ---------------------------------------------------------------- section 8: the approval policy and plan paths
def test_b80_requester_is_trimmed_and_empty_when_unavailable() -> None:
    assert orch(FakeGh(requester=" Bob \n")).requester() == "Bob"
    assert orch(FakeGh(requester=None)).requester() == ""


def test_b81_approver_role_is_trimmed_and_empty_is_unknown_in_the_refusal(capsys: pytest.CaptureFixture[str]) -> None:
    assert orch(FakeGh(role=" admin ")).approver_role("alice") == "admin"
    hub = approval(files=["infra/x"], role="")
    outcome = approve(hub, capsys, FORGE_SENSITIVE_PATHS="infra/")
    assert "(you have: `unknown`)" in outcome.hub.posted[0]
    unreadable = FakeGh(fail=[lambda a: True])
    assert orch(unreadable).approver_role("alice") == ""


def test_b82_pr_files_keep_the_order_drop_empty_lines_and_trim_nothing() -> None:
    hub = FakeGh(raw={"GET repos/o/r/pulls/7/files": "b\n\na \r\n c\n\n"})
    assert orch(hub).pr_files("7") == ["b", "a \r", " c"]


def test_b83_plan_paths_are_the_sorted_distinct_union() -> None:
    hub = FakeGh(files=["z/b", "src/a.cs", "a/c"])
    comment = cm(plan("src/a.cs", "docs/x", "Z"), T)
    assert orch(hub).plan_paths(orch(FakeGh(comments=[comment])).trusted_results()[0][1], "7") == [
        "Z", "a/c", "docs/x", "src/a.cs", "z/b",
    ]  # fmt: skip


def test_b84_declared_paths_that_cannot_be_read_are_a_forge_error() -> None:
    body = "## Planner result: x\n\n```yaml\nstatus: x\npaths: src\n```\n"
    with pytest.raises(ForgeError) as error:
        Orchestrator.declared_paths(Comment(body, "", ""))
    assert str(error.value) == "the plan's paths list cannot be read"
    assert Orchestrator.declared_paths(Comment("no block", "", "")) == []


def test_b85_allowed_paths_need_a_planner_result_with_readable_paths() -> None:
    with pytest.raises(ForgeError) as error:
        orch(FakeGh()).allowed_paths()
    assert str(error.value) == "no planner result"
    assert orch(FakeGh(comments=[cm(plan("src/a.cs", "docs"), T)])).allowed_paths() == ["src/a.cs", "docs"]
    unreadable = "## Planner result: x\n\n```yaml\npaths: src\n```\n"
    with pytest.raises(ForgeError, match="paths list cannot be read"):
        orch(FakeGh(comments=[cm(unreadable, T)])).allowed_paths()


# ---------------------------------------------------------------- section 9: the scope gate before review
def reviewing(hub: FakeGh, capsys: pytest.CaptureFixture[str], **env: str) -> Any:
    return agent("coder", hub, capsys, **env)


def coder_hub(files: list[str], planned: str | None = None, **more: Any) -> FakeGh:
    planned = plan("src/a.cs") if planned is None else planned
    return FakeGh(
        labels=["forge"], pulls=P7, files=files,
        comments=[cm(planned, "2026-11-18T08:00:00Z"), cm(result("coder", "ready-for-review"), T)], **more,
    )  # fmt: skip


def test_b86_a_failed_file_listing_blocks_without_a_review(capsys: pytest.CaptureFixture[str]) -> None:
    hub = coder_hub(["src/a.cs"], fail=[lambda a: a[1].endswith("/files")])
    outcome = reviewing(hub, capsys)
    assert outcome.hub.dispatches == [] and "blocked" in outcome.hub.label_set()
    assert "Could not list the files the implementation changed" in outcome.hub.posted[0]


def test_b87_unreadable_plan_paths_or_no_plan_block(capsys: pytest.CaptureFixture[str]) -> None:
    unreadable = "## Planner result: ready-for-review\n\n```yaml\nstatus: ready-for-review\npaths: src\n```\n"
    no_plan = FakeGh(
        labels=["forge"], pulls=P7, files=["src/a.cs"], comments=[cm(result("coder", "ready-for-review"), T)]
    )
    for hub in (coder_hub(["src/a.cs"], planned=unreadable), no_plan):
        outcome = reviewing(hub, capsys)
        assert outcome.hub.dispatches == [] and "Could not read the paths of the approved plan" in outcome.hub.posted[0]


def test_b88_files_outside_the_plan_block_and_all_are_listed(capsys: pytest.CaptureFixture[str]) -> None:
    hub = coder_hub([f"x/{i}" for i in range(12)] + ["src/a.cs"])
    outcome = reviewing(hub, capsys)
    posted = outcome.hub.posted[0]
    assert outcome.hub.dispatches == []
    assert all(f"- `x/{i}`" in posted for i in range(12)) and "- `src/a.cs`" not in posted


def test_b89_unapproved_sensitive_paths_block_and_ten_are_listed(capsys: pytest.CaptureFixture[str]) -> None:
    files = [f"src/auth/{i}.cs" for i in range(12)]
    hub = coder_hub(files, planned=plan("src/"))
    outcome = reviewing(hub, capsys, FORGE_SENSITIVE_PATHS="src/auth")
    assert outcome.hub.dispatches == []
    posted = outcome.hub.posted[0]
    assert posted.count("- `src/auth/") == 10 and "- `src/auth/9.cs`" in posted and "- `src/auth/10.cs`" not in posted


def test_b90_the_reviewer_is_dispatched_on_the_pull_request_without_a_label_change(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = coder_hub(["src/a.cs", ".forge/requests/12/plan.md"])
    outcome = reviewing(hub, capsys)
    assert outcome.hub.dispatched() == ["forge-reviewer-claude.yml"]
    assert outcome.hub.fields_of()["thread"] == "7" and outcome.hub.dispatches[0][-4:] == (
        "-f",
        "pr=7",
        "-f",
        "ref=forge/issue-12",
    )
    assert outcome.hub.deleted() == [] and outcome.hub.posted == []


def test_b91_start_review_checks_in_order_files_plan_scope_sensitive_dispatch() -> None:
    hub = coder_hub(["src/a.cs"])
    orch(hub, FORGE_SENSITIVE_PATHS="infra").start_review("7")
    kinds = [a[1] if a[0] == "api" else a[2] for a in hub.argv()]
    assert kinds == [
        "repos/o/r/pulls/7/files",
        "repos/o/r/pulls?head=o:forge/issue-12&state=open",
        "repos/o/r/issues/12/comments",
        "repos/o/r/issues/7/comments",
        "forge-reviewer-claude.yml",
    ]


def test_b92_a_missing_plan_pull_request_still_asks_for_pulls_slash_slash_files(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = FakeGh(
        labels=["forge"], pulls=[], comments=[cm(result("coder", "ready-for-review"), T)],
        fail=[lambda a: a[1] == "repos/o/r/pulls//files"],
    )  # fmt: skip
    outcome = agent("coder", hub, capsys)
    assert ("api", "repos/o/r/pulls//files", "--paginate", "--jq", ".[].filename") in outcome.hub.argv()
    assert (
        "Could not list the files the implementation changed" in outcome.hub.posted[0]
        and "blocked" in outcome.hub.label_set()
    )


# ---------------------------------------------------------------- section 10a/10b: start and approve
def test_b93_start_without_the_forge_label_does_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["other"])
    orch(hub).start_request()
    assert capsys.readouterr().err == "[forge] forge label is not on the issue any more\n"
    assert len(hub.calls) == 1 and hub.dispatches == []


@pytest.mark.parametrize(
    "state",
    [pytest.param(s, id=f"B94-{s}") for s in ("needs-clarification", "planning", "spec-review", "needs-review")],
)
def test_b94_an_active_state_means_already_in_progress(state: str, capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", state])
    orch(hub).start_request()
    assert capsys.readouterr().err == "[forge] request already in progress\n"
    assert hub.dispatches == [] and hub.created_labels == [] and hub.deleted() == []


def test_b95_start_creates_the_labels_clears_the_state_and_dispatches_the_ba(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = FakeGh(labels=["forge", "blocked"])
    orch(hub).start_request()
    assert len(hub.created_labels) == 9 and hub.deleted() == [
        "needs-clarification",
        "planning",
        "spec-review",
        "needs-review",
        "blocked",
    ]
    assert hub.label_set() == {"forge"} and hub.dispatched() == ["forge-ba-claude.yml"]


def test_b96_a_blocked_request_that_gets_forge_again_starts_over() -> None:
    hub = FakeGh(labels=["forge", "blocked"])
    orch(hub).start_request()
    assert hub.dispatched() == ["forge-ba-claude.yml"] and "blocked" not in hub.label_set()


def test_b97_the_plan_must_be_awaiting_approval_first(capsys: pytest.CaptureFixture[str]) -> None:
    hub = approval(labels=["forge", "ready-for-dev"])
    outcome = approve(hub, capsys)
    assert (
        "The plan is not awaiting approval." in outcome.hub.posted[0] and "ready-for-dev" not in outcome.hub.label_set()
    )
    assert not any(a[1] == "repos/o/r/issues/12" for a in outcome.hub.argv() if a[0] == "api")  # no requester lookup


def test_b98_an_unknown_requester_denies(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = approve(approval(requester=None), capsys)
    assert outcome.hub.dispatches == [] and "Could not tell who opened this request" in outcome.hub.posted[0]


@pytest.mark.parametrize(
    "requester",
    [pytest.param("alice", id="B99-same"), pytest.param("ALICE", id="B99-case"), pytest.param("Alice", id="B99-mixed")],
)
def test_b99_the_person_who_opened_the_request_may_not_approve_it(
    requester: str, capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = approve(approval(requester=requester), capsys)
    assert outcome.hub.dispatches == [] and "You opened this request" in outcome.hub.posted[0]


def test_b100_self_approval_allowed_skips_the_requester_checks(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = approve(approval(requester=None), capsys, FORGE_ALLOW_SELF_APPROVAL="true")
    assert outcome.hub.dispatched() == ["forge-coder-claude.yml"]
    assert not any(a[1] == "repos/o/r/issues/12" for a in outcome.hub.argv() if a[0] == "api")


def test_b101_no_open_plan_pull_request_refuses(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = approve(approval(pulls=[]), capsys)
    assert (
        outcome.hub.dispatches == []
        and "No open plan pull request was found for branch `forge/issue-12`." in outcome.hub.posted[0]
    )


def test_b102_no_planner_result_refuses(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = approve(approval(comments=[]), capsys)
    assert "No planner result was found." in outcome.hub.posted[0]


def test_b103_a_plan_that_is_not_ready_for_review_refuses(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = approve(approval(comments=[cm(result("planner", "needs-clarification", paths=["src/a.cs"]), T)]), capsys)
    assert "The latest plan is not ready for review." in outcome.hub.posted[0] and outcome.hub.dispatches == []


def test_b104_an_unreadable_file_list_or_plan_path_list_denies_under_a_sensitive_config(
    capsys: pytest.CaptureFixture[str],
) -> None:
    failing = approval(fail=[lambda a: a[1].endswith("/files")])
    assert (
        "Could not list the files this plan changes"
        in approve(failing, capsys, FORGE_SENSITIVE_PATHS="infra/").hub.posted[0]
    )
    unreadable = (
        "## Planner result: ready-for-review\n\n```yaml\nstatus: ready-for-review\ntasks:\n  app: 1\npaths: src\n```\n"
    )
    scalar = approval(comments=[cm(unreadable, T)])
    assert (
        "Could not list the files this plan changes"
        in approve(scalar, capsys, FORGE_SENSITIVE_PATHS="infra/").hub.posted[0]
    )


def test_b105_sensitive_hits_need_admin_or_maintain_and_ten_are_listed(capsys: pytest.CaptureFixture[str]) -> None:
    files = [f"infra/{i}.tf" for i in range(12)]
    outcome = approve(approval(files=files, role="write"), capsys, FORGE_SENSITIVE_PATHS="infra/")
    posted = outcome.hub.posted[0]
    assert outcome.hub.dispatches == [] and "(you have: `write`)" in posted
    # the plan paths are sorted ordinally (0, 1, 10, 11, 2, ... 9), and the first ten are listed
    assert posted.count("- `infra/") == 10 and "- `infra/7.tf`" in posted and "- `infra/9.tf`" not in posted


@pytest.mark.parametrize("role", [pytest.param("admin", id="B106-admin"), pytest.param("maintain", id="B106-maintain")])
def test_b106_an_admin_or_maintainer_role_approves_sensitive_paths(
    role: str, capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = approve(approval(files=["infra/x.tf"], role=role), capsys, FORGE_SENSITIVE_PATHS="infra/")
    assert outcome.hub.dispatched() == ["forge-coder-claude.yml"]


def test_b107_unreadable_declared_paths_are_treated_as_none_and_the_no_paths_text_is_shown(
    capsys: pytest.CaptureFixture[str],
) -> None:
    unreadable = (
        "## Planner result: ready-for-review\n\n```yaml\nstatus: ready-for-review\ntasks:\n  app: 1\npaths: src\n```\n"
    )
    outcome = approve(approval(comments=[cm(unreadable, T)]), capsys)
    assert "The plan declares no `paths`" in outcome.hub.posted[0] and "cannot be read" not in outcome.hub.posted[0]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("paths: []", id="B108-empty-flow"),
        pytest.param('paths: [" "]', id="B108-blank-entry"),
        pytest.param("paths:", id="B108-empty-block"),
        pytest.param("", id="B108-absent"),
    ],
)
def test_b108_a_plan_without_a_non_blank_path_is_refused(body: str, capsys: pytest.CaptureFixture[str]) -> None:
    text = f"## Planner result: ready-for-review\n\n```yaml\nstatus: ready-for-review\ntasks:\n  app: 1\n{body}\n```\n"
    outcome = approve(approval(comments=[cm(text, T)]), capsys)
    assert outcome.hub.dispatches == [] and "The plan declares no `paths`" in outcome.hub.posted[0]


def test_b109_infrastructure_tasks_are_refused_before_the_application_count_is_looked_at(
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = approve(approval(comments=[cm(plan("src/a.cs", app=0, infra=2), T)]), capsys)
    assert "(`tasks.infra: 2`)" in outcome.hub.posted[0] and outcome.hub.dispatches == []
    assert "spec-review" in outcome.hub.label_set()  # not removed: the refusal comes first


def test_b110_the_coder_is_dispatched_on_the_pull_request_and_the_approval_stays(
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = approve(approval(), capsys)
    assert outcome.hub.dispatched() == ["forge-coder-claude.yml"]
    assert outcome.hub.fields_of()["thread"] == "7" and outcome.hub.label_set() == {"forge", "ready-for-dev"}


def test_b111_a_plan_without_application_tasks_blocks_after_spec_review_was_removed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = approve(approval(comments=[cm(plan("src/a.cs", app=0), T)]), capsys)
    assert outcome.hub.dispatches == [] and outcome.hub.label_set() == {"blocked", "forge", "ready-for-dev"}
    assert "The plan has no application tasks." in outcome.hub.posted[0]


@pytest.mark.parametrize(
    ("hub_kwargs", "env", "expected"),
    [
        pytest.param(
            {"labels": ["forge", "ready-for-dev"], "requester": "alice", "pulls": []},
            {},
            "not awaiting",
            id="B112-spec-review-first",
        ),
        pytest.param({"requester": "alice", "pulls": []}, {}, "You opened", id="B112-self-approval-before-pr"),
        pytest.param({"pulls": [], "comments": []}, {}, "No open plan pull request", id="B112-pr-before-planner"),
        pytest.param(
            {"comments": [cm(result("planner", "blocked"), T)]},
            {},
            "not ready for review",
            id="B112-status-before-sensitive",
        ),
        pytest.param(
            {"comments": [cm(plan(app=0, infra=1), T)], "files": ["infra/x"], "role": "read"},
            {"FORGE_SENSITIVE_PATHS": "infra/"},
            "sensitive paths",
            id="B112-sensitive-before-declared",
        ),
        pytest.param(
            {"comments": [cm(plan(app=0, infra=1), T)]}, {}, "declares no `paths`", id="B112-declared-before-infra"
        ),
        pytest.param(
            {"comments": [cm(plan("src/a.cs", app=0, infra=1), T)]},
            {},
            "infrastructure tasks",
            id="B112-infra-before-app",
        ),
    ],
)
def test_b112_the_checks_run_in_a_fixed_order(
    hub_kwargs: dict[str, Any], env: dict[str, str], expected: str, capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = approve(approval(**hub_kwargs), capsys, **env)
    assert expected in outcome.hub.posted[0]
