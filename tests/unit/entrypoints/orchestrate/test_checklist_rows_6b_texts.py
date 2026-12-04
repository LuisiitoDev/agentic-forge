"""Checklist 6b, sections 14 to 16: the exact comments posted (B190-B218), the log lines (B219-B240) and the
workflow's environment (B241-B258)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from orchestrator_fakes import AWAIT, BASE_ENV, FakeGh, agent, chain, cm, go, human, plan, result, run_json, title

from agentic_forge.entrypoints.orchestrate.orchestrator import Orchestrator

P7 = [{"number": 7}]
T = "2026-11-18T10:00:00Z"
MARK = "<!-- forge:orchestrator -->"
RUN_URL = BASE_ENV["RUN_URL"]
SINCE = "2026-11-18T08:59:50Z"
BLOCK_TAIL = (
    f"\n\nSee the orchestrator run: {RUN_URL}\n\nFix the cause, then add the label `retry` to continue from the stage "
    "that stopped, or remove and add `forge` to start over."
)


def blocked_comment(reason: str) -> str:
    """Row 190 (C1), written out independently of the code under test."""
    return f"{MARK}\n**Blocked.** {reason}{BLOCK_TAIL}"


def refused_comment(reason: str) -> str:
    """Row 191 (C2)."""
    return f"{MARK}\n**Not approved.** {reason}"


def approval(**more: Any) -> FakeGh:
    state: dict[str, Any] = {
        "labels": ["forge", "spec-review", "ready-for-dev"],
        "pulls": P7,
        "comments": [cm(plan("src/a.cs"), T)],
        "files": ["src/a.cs"],
    }
    state.update(more)
    return FakeGh(**state)


def coder_hub(files: list[str], planned: str | None = None, **more: Any) -> FakeGh:
    return FakeGh(
        labels=["forge"], pulls=P7, files=files,
        comments=[cm(plan("src/a.cs") if planned is None else planned, "2026-11-18T08:00:00Z"), cm(result("coder", "ready-for-review"), T)],  # noqa: E501
        **more,
    )  # fmt: skip


def queued() -> FakeGh:
    return FakeGh(
        labels=["forge"],
        runs={"forge-ba-claude.yml": [run_json(101, title("ba"), "2026-11-18T09:00:05Z")]},
        run_info={"101": {"status": "queued"}},
    )


# ---------------------------------------------------------------- section 14: the comments
def test_b190_c1_the_blocked_comment(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("ba", FakeGh(labels=["forge"]), capsys, CONCLUSION="failure")
    assert outcome.hub.posted == [blocked_comment("The `ba` run ended with `failure`.")]


def test_b191_c2_the_not_approved_comment(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("ready-for-dev", FakeGh(labels=["forge", "ready-for-dev"]), capsys)
    assert outcome.hub.posted == [refused_comment("The plan is not awaiting approval.")]


def test_b192_c3_the_questions_comment(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("ba", FakeGh(labels=["forge"], comments=[cm(result("ba", "needs-clarification"), T)]), capsys)
    assert outcome.hub.posted == [
        f"{MARK}\n**Questions above.** Answer them in a comment, then add the label `clarified` to continue."
    ]


def test_b193_r1_a_run_that_ended_badly(capsys: pytest.CaptureFixture[str]) -> None:
    assert agent("coder", FakeGh(), capsys, CONCLUSION="timed_out").hub.posted == [
        blocked_comment("The `coder` run ended with `timed_out`.")
    ]


def test_b194_r2_a_run_without_a_result(capsys: pytest.CaptureFixture[str]) -> None:
    assert agent("ba", FakeGh(), capsys).hub.posted == [blocked_comment("The `ba` run produced no result comment.")]


def test_b195_r3_files_that_cannot_be_listed(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("coder", coder_hub([], fail=[lambda a: a[1].endswith("/files")]), capsys)
    assert outcome.hub.posted == [
        blocked_comment("Could not list the files the implementation changed, so it is not reviewed.")
    ]


def test_b196_r4_a_plan_whose_paths_cannot_be_read(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent(
        "coder", FakeGh(labels=["forge"], pulls=P7, comments=[cm(result("coder", "ready-for-review"), T)]), capsys
    )
    assert outcome.hub.posted == [
        blocked_comment("Could not read the paths of the approved plan, so the implementation is not reviewed.")
    ]


def test_b197_r5_files_outside_the_plan_all_listed(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("coder", coder_hub(["src/a.cs", "src/b.cs", "docs/c.md"]), capsys)
    assert outcome.hub.posted == [
        blocked_comment(
            "The implementation changed files outside the paths the approved plan declares "
            "(`paths` of the Planner result):\n\n- `src/b.cs`\n- `docs/c.md`"
        )
    ]


def test_b198_r6_sensitive_paths_the_plan_did_not_declare_ten_listed(capsys: pytest.CaptureFixture[str]) -> None:
    files = [f"src/auth/{i}.cs" for i in range(11)]
    outcome = agent("coder", coder_hub(files, planned=plan("src/")), capsys, FORGE_SENSITIVE_PATHS="src/auth")
    listing = "\n".join(f"- `src/auth/{i}.cs`" for i in range(10))
    assert outcome.hub.posted == [
        blocked_comment(
            "The implementation changed sensitive paths that the approved plan did not declare, so no admin or "
            f"maintain approver saw them. Replan with these paths and approve again:\n\n{listing}"
        )
    ]


def test_b199_r7_a_plan_without_its_pull_request(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("planner", FakeGh(labels=["forge"], comments=[cm(plan("src/a.cs"), T)]), capsys)
    assert outcome.hub.posted == [
        blocked_comment("The planner reported a plan but no pull request exists for `forge/issue-12`.")
    ]


def test_b200_r8_a_blocked_agent(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("coder", FakeGh(labels=["forge"], comments=[cm(result("coder", "blocked"), T)]), capsys)
    assert outcome.hub.posted == [
        blocked_comment("The `coder` agent reported that it is blocked. Its result comment explains why.")
    ]


def test_b201_r9_an_unknown_status(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("reviewer", FakeGh(labels=["forge"], comments=[cm(result("reviewer", "odd"), T)]), capsys)
    assert outcome.hub.posted == [blocked_comment("The `reviewer` agent reported an unknown status `odd`.")]


def test_b202_r10_too_many_stages(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", chain(), capsys, **{**AWAIT, "FORGE_MAX_STAGES": "0"})
    assert outcome.hub.posted == [
        blocked_comment("This request went through too many stages in one orchestration (limit 0).")
    ]


def test_b203_r11_a_run_that_did_not_start(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"]), capsys, **AWAIT)
    assert outcome.hub.posted == [
        blocked_comment(
            "The `ba` run did not start: no run titled `forge-ba-claude o/r#12` appeared after the dispatch."
        )
    ]


def test_b204_r12_a_run_that_did_not_finish(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", queued(), capsys, **{**AWAIT, "AWAIT_MAX": "0"})
    assert outcome.hub.posted == [blocked_comment("The `ba` run did not finish within 0 seconds.")]


def test_b205_r13_a_hand_off_that_could_not_be_started(capsys: pytest.CaptureFixture[str]) -> None:
    hub = queued()
    hub.fail.append(lambda a: a[0] == "workflow" and "forge-orchestrator.yml" in a)
    outcome = human("forge", hub, capsys, **{**AWAIT, "FORGE_TOKEN_BUDGET": "0"})
    assert outcome.hub.posted == [
        blocked_comment(
            "The `ba` run was still going when the orchestrator's token was about to expire, and a new orchestrator "
            "run could not be started to keep waiting. See the `ba` run in the engine's Actions tab, then start the "
            "request again."
        )
    ]


def test_b206_r14_no_plan_pull_request_to_review(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "blocked", "retry"], comments=[cm(result("reviewer", "blocked"), T)])
    assert human("retry", hub, capsys).hub.posted == [blocked_comment("There is no plan pull request to review.")]


def test_b207_r15_no_stage_to_continue_from(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "blocked", "retry"], comments=[cm(result("coder", "complete"), T)])
    assert human("retry", hub, capsys).hub.posted == [
        blocked_comment("The latest result is `coder/complete`, so there is no stage to continue from.")
    ]
    empty = FakeGh(labels=["forge", "blocked", "retry"], comments=[cm("## Coder result:\n", T)])
    assert "`coder/unknown`" in human("retry", empty, capsys).hub.posted[0]


def refusal(hub: FakeGh, capsys: pytest.CaptureFixture[str], **env: str) -> list[str]:
    return human("ready-for-dev", hub, capsys, **env).hub.posted


def test_b208_r16_not_awaiting_approval(capsys: pytest.CaptureFixture[str]) -> None:
    assert refusal(approval(labels=["forge", "ready-for-dev"]), capsys) == [
        refused_comment("The plan is not awaiting approval.")
    ]


def test_b209_r17_the_requester_is_unknown(capsys: pytest.CaptureFixture[str]) -> None:
    assert refusal(approval(requester=None), capsys) == [
        refused_comment("Could not tell who opened this request, so the approval is denied.")
    ]


def test_b210_r18_you_opened_this_request(capsys: pytest.CaptureFixture[str]) -> None:
    assert refusal(approval(requester="alice"), capsys) == [
        refused_comment("You opened this request, so another person with write access must approve the plan.")
    ]


def test_b211_r19_no_open_plan_pull_request(capsys: pytest.CaptureFixture[str]) -> None:
    assert refusal(approval(pulls=[]), capsys) == [
        refused_comment("No open plan pull request was found for branch `forge/issue-12`.")
    ]


def test_b212_r20_no_planner_result(capsys: pytest.CaptureFixture[str]) -> None:
    assert refusal(approval(comments=[]), capsys) == [refused_comment("No planner result was found.")]


def test_b213_r21_the_plan_is_not_ready(capsys: pytest.CaptureFixture[str]) -> None:
    hub = approval(comments=[cm(result("planner", "blocked"), T)])
    assert refusal(hub, capsys) == [refused_comment("The latest plan is not ready for review.")]


def test_b214_r22_the_files_of_the_plan_cannot_be_listed(capsys: pytest.CaptureFixture[str]) -> None:
    hub = approval(fail=[lambda a: a[1].endswith("/files")])
    assert refusal(hub, capsys, FORGE_SENSITIVE_PATHS="infra/") == [
        refused_comment("Could not list the files this plan changes, so the approval is denied.")
    ]


def test_b215_r23_sensitive_paths_need_a_stronger_approver(capsys: pytest.CaptureFixture[str]) -> None:
    hub = approval(files=[f"infra/{i}" for i in range(11)], role="")
    listing = "\n".join(f"- `infra/{i}`" for i in sorted(map(str, range(11)))[:10])
    assert refusal(hub, capsys, FORGE_SENSITIVE_PATHS="infra/") == [
        refused_comment(
            "This plan touches sensitive paths, so it must be approved by someone with the admin or maintain role "
            f"(you have: `unknown`):\n\n{listing}"
        )
    ]


def test_b216_r24_the_plan_declares_no_paths(capsys: pytest.CaptureFixture[str]) -> None:
    assert refusal(approval(comments=[cm(plan(), T)]), capsys) == [
        refused_comment(
            "The plan declares no `paths`, and the Coder may change only the paths the approved plan declares. "
            "Ask for a replan that lists them."
        )
    ]


def test_b217_r25_infrastructure_tasks(capsys: pytest.CaptureFixture[str]) -> None:
    assert refusal(approval(comments=[cm(plan("src/a.cs", infra=3), T)]), capsys) == [
        refused_comment(
            "This plan has infrastructure tasks (`tasks.infra: 3`), and the engine does not run infrastructure "
            "work: a person does it. Ask for a replan without them."
        )
    ]
    huge = "9" * 5000
    body = plan("src/a.cs").replace("infra: 0", f"infra: 000{huge}")
    posted = refusal(approval(comments=[cm(body, T)]), capsys)
    assert f"(`tasks.infra: {huge}`)" in posted[0]  # BigInteger prints every digit, without the leading zeros


def test_b218_r26_no_application_tasks(capsys: pytest.CaptureFixture[str]) -> None:
    hub = approval(comments=[cm(plan("src/a.cs", app=0), T)])
    assert refusal(hub, capsys) == [blocked_comment("The plan has no application tasks.")]


# ---------------------------------------------------------------- section 15: the log lines
def test_b219_l1_dispatch(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        human("forge", FakeGh(labels=["forge"]), capsys).err == "[forge] dispatch forge-ba for o/r#12, result on #12\n"
    )


def test_b220_l2_blocked(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        agent("ba", FakeGh(), capsys, CONCLUSION="failure").err
        == "[forge] blocked: The `ba` run ended with `failure`.\n"
    )


def test_b221_l3_refused(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "ready-for-dev"])
    assert human("ready-for-dev", hub, capsys).err == "[forge] refused: The plan is not awaiting approval.\n"


def test_b222_l4_no_sender(capsys: pytest.CaptureFixture[str]) -> None:
    # unreachable from a human event (an empty sender is never confirmed by the issue's events), so asked directly
    orchestrator = Orchestrator({**BASE_ENV}, process=FakeGh())
    assert orchestrator.require_human_writer("") is False
    assert capsys.readouterr().err == "[forge] no sender\n"


def test_b223_l5_cannot_resolve(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: a[1] == "users/alice"])
    assert (
        human("forge", hub, capsys).err
        == "[forge] cannot resolve alice\n[forge] ignored: sender is not an authorized human\n"
    )


def test_b224_l6_not_a_human(capsys: pytest.CaptureFixture[str]) -> None:
    assert human("forge", FakeGh(labels=["forge"], user_type="Bot"), capsys).err == (
        "[forge] alice is a Bot, not a human\n[forge] ignored: sender is not an authorized human\n"
    )


def test_b225_l7_no_permission(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: "collaborators" in a[1]])
    assert (
        human("forge", hub, capsys).err
        == "[forge] no permission for alice\n[forge] ignored: sender is not an authorized human\n"
    )


def test_b226_l8_write_is_required(capsys: pytest.CaptureFixture[str]) -> None:
    assert human("forge", FakeGh(labels=["forge"], perm="read"), capsys).err == (
        "[forge] alice has read access, write is required\n[forge] ignored: sender is not an authorized human\n"
    )


def test_b227_l9_the_forge_label_is_gone(capsys: pytest.CaptureFixture[str]) -> None:
    orch = Orchestrator({**BASE_ENV}, process=FakeGh(labels=[]))
    orch.start_request()
    assert capsys.readouterr().err == "[forge] forge label is not on the issue any more\n"


def test_b228_l10_already_in_progress(capsys: pytest.CaptureFixture[str]) -> None:
    assert human("forge", FakeGh(labels=["forge", "planning"]), capsys).err == "[forge] request already in progress\n"


def test_b229_l11_not_waiting_for_clarification(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        human("clarified", FakeGh(labels=["forge", "clarified"]), capsys).err
        == "[forge] not waiting for clarification\n"
    )


def test_b230_l12_retry_ignored(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        human("retry", FakeGh(labels=["forge", "retry"]), capsys).err
        == "[forge] retry ignored: the request is not blocked\n"
    )


def test_b231_l13_not_a_human_event(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = go(
        FakeGh(),
        capsys,
        {"FORGE_KIND": "human", "P_EVENT": "issues", "P_ACTION": "edited", "P_LABEL": "forge", "P_SENDER": "alice"},
    )
    assert (
        outcome.err == "[forge] ignored: only the labels forge, ready-for-dev, clarified and retry are human events\n"
    )


def test_b232_l14_the_issue_does_not_show_the_sender_adding_the_label(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], events=[])
    assert human("forge", hub, capsys).err == "[forge] ignored: the issue does not show this sender adding this label\n"


def test_b233_l15_the_sender_is_not_authorised(capsys: pytest.CaptureFixture[str]) -> None:
    assert human("forge", FakeGh(labels=["forge"], perm="read"), capsys).err.endswith(
        "[forge] ignored: sender is not an authorized human\n"
    )


def test_b234_l16_the_agent_and_its_status(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = agent("reviewer", FakeGh(labels=["forge"], comments=[cm(result("reviewer", "pass"), T)]), capsys)
    assert outcome.err == "[forge] reviewer -> pass\n"


def test_b235_l17_waiting_for_a_run(capsys: pytest.CaptureFixture[str]) -> None:
    assert "[forge] waiting for ba run 101\n" in human("forge", queued(), capsys, **{**AWAIT, "AWAIT_MAX": "0"}).err


def test_b236_l18_a_run_completed(capsys: pytest.CaptureFixture[str]) -> None:
    hub = chain()
    assert (
        "[forge] ba run 101 completed: success\n"
        in human("forge", hub, capsys, **{**AWAIT, "FORGE_MAX_STAGES": "1"}).err
    )


def test_b237_l19_handing_off(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        "[forge] handing off the wait for ba after 0s\n"
        in human("forge", queued(), capsys, **{**AWAIT, "FORGE_TOKEN_BUDGET": "0"}).err
    )


def test_b238_l20_bad_resume_inputs(capsys: pytest.CaptureFixture[str]) -> None:
    assert go(FakeGh(), capsys, FORGE_KIND="resume", P_AGENT="x").err == "[forge] bad resume inputs\n"


def test_b239_l21_unknown_kind(capsys: pytest.CaptureFixture[str]) -> None:
    assert go(FakeGh(), capsys, FORGE_KIND="nope").err == "[forge] unknown kind nope\n"


def test_b240_l22_error_type_and_message(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        go(
            FakeGh(),
            capsys,
            FORGE_KIND="agent",
            ISSUE="12",
            TARGET_TOKEN="x",
            AGENT="ba",
            CONCLUSION="success",
            ENGINE_REPO="r",
            fail_me="1",
        ).code
        == 0
    )
    hub = FakeGh(fail=[lambda a: True])
    outcome = go(hub, capsys, {"FORGE_KIND": "agent", "AGENT": "ba", "CONCLUSION": "success"})
    assert (
        outcome.err
        == "[forge] error: ForgeError: gh api repos/o/r/pulls?head=o:forge/issue-12&state=open failed (1): boom: failed\n"  # noqa: E501
    )
    assert outcome.hub.posted == []


# ---------------------------------------------------------------- section 16: the workflow's environment
WORKFLOW = (Path(__file__).resolve().parents[4] / ".github/workflows/forge-orchestrator.yml").read_text(
    encoding="utf-8"
)


def step_env() -> dict[str, str]:
    """The `env:` of the Orchestrate step, as written."""
    lines = WORKFLOW.split("- name: Orchestrate\n")[1].split("\n")
    env: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip().startswith("run:"):
            break
        if line.startswith("          ") and not line.lstrip().startswith("#") and ":" in line:
            key, _, value = line.strip().partition(": ")
            env[key] = value
    return env


def test_b241_the_kind_comes_from_the_resolve_step() -> None:
    assert step_env()["FORGE_KIND"] == "${{ needs.resolve.outputs.kind }}"
    assert "kind human" in WORKFLOW or "out kind" in WORKFLOW


def test_b242_target_and_issue_are_the_validated_outputs() -> None:
    env = step_env()
    assert (
        env["TARGET"] == "${{ needs.resolve.outputs.target }}" and env["ISSUE"] == "${{ needs.resolve.outputs.issue }}"
    )


def test_b243_the_target_token_is_scoped_to_one_repository() -> None:
    assert step_env()["TARGET_TOKEN"] == "${{ steps.app.outputs.token }}"
    for line in (
        "repositories: ${{ needs.resolve.outputs.repo }}",
        "permission-issues: write",
        "permission-pull-requests: read",
        "permission-contents: read",
    ):
        assert line in WORKFLOW


def test_b244_the_engine_token_is_the_workflow_token_with_actions_write() -> None:
    assert step_env()["ENGINE_TOKEN"] == "${{ github.token }}"
    assert "contents: read\n      actions: write" in WORKFLOW


def test_b245_engine_repo_and_ref() -> None:
    env = step_env()
    assert env["ENGINE_REPO"] == "${{ github.repository }}" and env["ENGINE_REF"] == "${{ github.ref_name }}"


def test_b246_the_bot_login_is_the_variable_and_may_be_empty() -> None:
    assert step_env()["FORGE_BOT_LOGIN"] == "${{ vars.FORGE_BOT_LOGIN }}"


def test_b247_policy_variables() -> None:
    env = step_env()
    assert env["FORGE_ALLOW_SELF_APPROVAL"] == "${{ vars.FORGE_ALLOW_SELF_APPROVAL }}"
    assert env["FORGE_SENSITIVE_PATHS"] == "${{ vars.FORGE_SENSITIVE_PATHS }}"


def test_b248_the_run_url() -> None:
    assert (
        step_env()["RUN_URL"] == "${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}"
    )


def test_b249_the_event_is_fixed_to_issues_labeled() -> None:
    env = step_env()
    assert (env["P_EVENT"], env["P_ACTION"]) == ("issues", "labeled")


def test_b250_the_payload_fields_come_from_resolve() -> None:
    env = step_env()
    for key, output in (
        ("P_SENDER", "sender"),
        ("P_LABEL", "label"),
        ("P_AGENT", "agent"),
        ("P_SINCE", "since"),
        ("P_STAGES", "stages"),
        ("P_WAITED", "waited"),
    ):
        assert env[key] == f"${{{{ needs.resolve.outputs.{output} }}}}"


def test_b251_the_wait_is_always_on() -> None:
    assert step_env()["FORGE_AWAIT"] == '"1"'


def test_b252_the_token_budget_is_the_variable() -> None:
    assert step_env()["FORGE_TOKEN_BUDGET"] == "${{ vars.FORGE_TOKEN_BUDGET }}"


def test_b253_what_the_workflow_does_not_set_takes_its_default() -> None:
    env = step_env()
    for key in (
        "AWAIT_INTERVAL",
        "AWAIT_FIND_TRIES",
        "AWAIT_MAX",
        "FORGE_MAX_STAGES",
        "FORGE_NOW",
        "RUN_STARTED_AT",
        "AGENT",
        "CONCLUSION",
    ):
        assert key not in env
    orchestrator = Orchestrator({**BASE_ENV})
    assert (orchestrator.env_get("AWAIT_INTERVAL", "20"), orchestrator.env_get("AWAIT_MAX", "5400")) == ("20", "5400")


def test_b254_dotnet_telemetry_is_off() -> None:
    env = step_env()
    assert env["DOTNET_NOLOGO"] == '"1"' and env["DOTNET_CLI_TELEMETRY_OPTOUT"] == '"1"'


def test_b255_the_step_runs_the_orchestrator_after_a_sparse_checkout_of_the_forge_folder() -> None:
    assert "sparse-checkout: .github/forge" in WORKFLOW
    assert (
        "run: dotnet run .github/forge/orchestrate.cs" in WORKFLOW or "python3 -m agentic_forge orchestrate" in WORKFLOW
    )


def test_b256_one_orchestration_per_request_without_cancelling() -> None:
    assert "group: forge-request-${{ needs.resolve.outputs.target }}-${{ needs.resolve.outputs.issue }}" in WORKFLOW
    assert "cancel-in-progress: false" in WORKFLOW


def test_b257_the_job_timeout_is_a_backstop_after_the_token_budget() -> None:
    assert "timeout-minutes: 75" in WORKFLOW
    from agentic_forge.entrypoints.orchestrate.token_budget import token_budget

    assert token_budget("") == 3300 and 3300 / 60 < 75


def test_b258_the_route_job_runs_only_for_a_valid_resolve() -> None:
    assert "if: needs.resolve.outputs.valid == 'true'" in WORKFLOW
