"""Checklist 6b, sections 10c to 11: clarification, who answered, relaunching a stage, retry, human events and agent
results (rows B113-B153)."""

from __future__ import annotations

from typing import Any

import pytest
from orchestrator_fakes import BOT, FakeClock, FakeGh, agent, cm, go, human, plan, result

from agentic_forge.entrypoints.orchestrate.orchestrator import NEXT, Orchestrator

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


def err(capsys: pytest.CaptureFixture[str]) -> str:
    return capsys.readouterr().err


# ---------------------------------------------------------------- 10c: clarification answered
def test_b113_not_waiting_for_clarification_does_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "clarified"])
    outcome = human("clarified", hub, capsys)
    assert "[forge] not waiting for clarification\n" in outcome.err
    assert hub.dispatches == [] and hub.label_set() == {"forge"}  # clarified was consumed by the handler


@pytest.mark.parametrize(
    ("comments", "next_stage"),
    [
        pytest.param([cm(result("ba", "needs-clarification"), "2026-11-18T09:00:00Z")], "ba", id="B114-only-ba"),
        pytest.param(
            [cm(result("planner", "needs-clarification"), "2026-11-18T09:00:00Z")], "planner", id="B114-only-planner"
        ),
        pytest.param(
            [
                cm(result("ba", "complete"), "2026-11-18T09:00:00Z"),
                cm(result("planner", "needs-clarification"), "2026-11-18T10:00:00Z"),
            ],
            "planner",
            id="B114-planner-newer",
        ),
        pytest.param(
            [
                cm(result("planner", "needs-clarification"), "2026-11-18T09:00:00Z"),
                cm(result("ba", "needs-clarification"), "2026-11-18T10:00:00Z"),
            ],
            "ba",
            id="B114-ba-newer",
        ),
        pytest.param(
            [cm(result("planner", "needs-clarification"), T), cm(result("ba", "needs-clarification"), T)],
            "ba",
            id="B114-same-time-is-ba",
        ),
        pytest.param([], "ba", id="B114-nothing"),
    ],
)
def test_b114_the_next_stage_is_the_planner_only_when_its_result_is_newer_than_the_bas(
    comments: list[dict[str, Any]], next_stage: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh(labels=["forge", "needs-clarification", "clarified"], comments=comments)
    human("clarified", hub, capsys)
    assert hub.dispatched() == [f"forge-{next_stage}-claude.yml"]


def test_b115_the_planner_resumes_on_the_pr_in_the_planning_state_and_the_ba_without_a_state_change(
    capsys: pytest.CaptureFixture[str],
) -> None:
    planner = FakeGh(
        labels=["forge", "needs-clarification", "clarified"],
        pulls=P7,
        comments=[cm(result("planner", "needs-clarification"), T)],
    )
    human("clarified", planner, capsys)
    assert (
        planner.label_set() == {"forge", "planning"}
        and planner.fields_of()["thread"] == "7"
        and planner.fields_of()["pr"] == "7"
    )
    assert planner.deleted()[:2] == ["clarified", "needs-clarification"]
    ba = FakeGh(
        labels=["forge", "needs-clarification", "clarified"], comments=[cm(result("ba", "needs-clarification"), T)]
    )
    human("clarified", ba, capsys)
    assert ba.label_set() == {"forge"} and ba.dispatched() == ["forge-ba-claude.yml"]


def test_b116_the_planner_resumes_on_the_issue_when_there_is_no_plan_pr(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(
        labels=["forge", "needs-clarification", "clarified"], comments=[cm(result("planner", "needs-clarification"), T)]
    )
    human("clarified", hub, capsys)
    assert hub.fields_of() == {"target": "o/r", "issue": "12", "thread": "12", "target_repo_name": "r"}


# ---------------------------------------------------------------- 10d: who answered
def test_b117_no_label_or_a_label_not_on_the_issue_is_not_confirmed_and_no_events_call() -> None:
    hub = FakeGh(labels=["forge"])
    assert orch(hub, P_LABEL="").label_event_confirmed() is False
    assert hub.calls == []
    assert orch(hub, P_LABEL="retry").label_event_confirmed() is False
    assert len(hub.calls) == 1 and "events" not in hub.calls[0].args[1]


def test_b118_an_events_failure_is_not_confirmed() -> None:
    hub = FakeGh(labels=["forge"], events=[], fail=[lambda a: a[1].endswith("/events")])
    assert orch(hub, P_LABEL="forge", P_SENDER="alice").label_event_confirmed() is False


@pytest.mark.parametrize(
    ("output", "sender", "confirmed"),
    [
        pytest.param("alice\n", "alice", True, id="B119-same"),
        pytest.param("ALICE\n", "alice", True, id="B119-case-output"),
        pytest.param("alice\n", "Alice", True, id="B119-case-sender"),
        pytest.param("mallory\n", "alice", False, id="B119-other"),
        pytest.param("mallory\n\n alice \n\n", "alice", True, id="B119-last-non-empty-trimmed"),
        pytest.param("alice\nmallory\n", "alice", False, id="B119-last-line-wins"),
        pytest.param("alice\r\n", "alice", True, id="B119-crlf"),
    ],
)
def test_b119_the_last_non_empty_line_is_compared_with_the_sender_ignoring_case(
    output: str, sender: str, confirmed: bool
) -> None:
    hub = FakeGh(labels=["forge"], raw={"GET repos/o/r/issues/12/events": output})
    assert orch(hub, P_LABEL="forge", P_SENDER=sender).label_event_confirmed() is confirmed


def test_b120_with_paginate_the_last_line_of_the_whole_output_decides_even_when_it_is_not_the_newest_labeling() -> None:
    # two pages, each filtered by jq on its own (to verify against gh): the second page's last match comes last
    hub = FakeGh(labels=["forge"], raw={"GET repos/o/r/issues/12/events": "alice\nmallory\n"})
    assert orch(hub, P_LABEL="forge", P_SENDER="alice").label_event_confirmed() is False


def test_b121_no_matching_event_is_not_confirmed() -> None:
    hub = FakeGh(
        labels=["forge"], events=[{"event": "labeled", "label": {"name": "other"}, "actor": {"login": "alice"}}]
    )
    assert orch(hub, P_LABEL="forge", P_SENDER="alice").label_event_confirmed() is False


def test_b122_a_failure_reading_the_labels_is_not_caught_here(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], fail=[lambda a: a[1].endswith("/labels")])
    outcome = human("forge", hub, capsys)
    assert outcome.code == 1 and "ForgeError: gh api repos/o/r/issues/12/labels failed" in outcome.err
    assert "ignored" not in outcome.err


# ---------------------------------------------------------------- 10e: launch
def test_b123_launch_ba_clears_the_state_and_dispatches_the_ba() -> None:
    hub = FakeGh(labels=["forge", "blocked"])
    orch(hub).launch("ba")
    assert (
        hub.label_set() == {"forge"}
        and hub.dispatched() == ["forge-ba-claude.yml"]
        and hub.fields_of()["thread"] == "12"
    )


@pytest.mark.parametrize(
    ("pulls", "thread"), [pytest.param(P7, "7", id="B124-pr"), pytest.param([], "12", id="B124-no-pr")]
)
def test_b124_launch_planner_removes_the_approval_sets_planning_and_dispatches(
    pulls: list[dict[str, Any]], thread: str
) -> None:
    hub = FakeGh(labels=["forge", "blocked", "ready-for-dev"], pulls=pulls)
    orch(hub).launch("planner")
    assert hub.label_set() == {"forge", "planning"} and hub.fields_of()["thread"] == thread
    assert ("pr" in hub.fields_of()) is bool(pulls)


@pytest.mark.parametrize(
    ("labels", "pulls"),
    [
        pytest.param(["forge", "blocked"], P7, id="B125-not-approved"),
        pytest.param(["forge", "blocked", "ready-for-dev"], [], id="B125-no-pr"),
    ],
)
def test_b125_launch_coder_without_an_approved_plan_waits_in_spec_review(
    labels: list[str], pulls: list[dict[str, Any]]
) -> None:
    hub = FakeGh(labels=labels, pulls=pulls)
    orch(hub).launch("coder")
    assert hub.dispatches == [] and "spec-review" in hub.label_set() and "blocked" not in hub.label_set()
    assert hub.deleted() == ["needs-clarification", "planning", "needs-review", "blocked"]


def test_b126_launch_coder_for_an_approved_plan_clears_the_state_and_dispatches() -> None:
    hub = FakeGh(labels=["forge", "blocked", "ready-for-dev"], pulls=P7)
    orch(hub).launch("coder")
    assert hub.dispatched() == ["forge-coder-claude.yml"] and hub.label_set() == {"forge", "ready-for-dev"}


def test_b127_launch_of_any_other_stage_reviews_and_without_a_pr_blocks(capsys: pytest.CaptureFixture[str]) -> None:
    none = FakeGh(labels=["forge", "blocked"], pulls=[])
    orch(none).launch("reviewer")
    assert none.dispatches == [] and "There is no plan pull request to review." in none.posted[0]
    assert none.deleted() == ["needs-clarification", "planning", "spec-review", "needs-review"]  # only FailStage's
    hub = FakeGh(
        labels=["forge", "blocked"], pulls=P7, files=["src/a.cs"],
        comments=[cm(plan("src/a.cs"), "2026-11-18T08:00:00Z"), cm(result("coder", "ready-for-review"), T)],
    )  # fmt: skip
    orch(hub).launch("anything else")
    assert hub.dispatched() == ["forge-reviewer-claude.yml"] and hub.label_set() == {"forge"}
    assert err(capsys)


def test_b128_next_maps_the_four_finished_stages() -> None:
    assert NEXT == {
        "ba/complete": "planner",
        "planner/ready-for-review": "coder",
        "coder/ready-for-review": "reviewer",
        "reviewer/changes-requested": "planner",
    }


# ---------------------------------------------------------------- 10f: retry
def retry(hub: FakeGh, capsys: pytest.CaptureFixture[str]) -> Any:
    return human("retry", hub, capsys)


def blocked(*comments: dict[str, Any], **more: Any) -> FakeGh:
    state: dict[str, Any] = {"labels": ["forge", "blocked", "retry"], "comments": list(comments)}
    state.update(more)
    return FakeGh(**state)


def test_b129_retry_removes_its_label_first_even_when_the_request_is_not_blocked(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = FakeGh(labels=["forge", "retry"])
    outcome = retry(hub, capsys)
    assert hub.label_set() == {"forge"} and outcome.hub.argv()[-2:][0][:4] == (
        "api",
        "-X",
        "DELETE",
        "repos/o/r/issues/12/labels/retry",
    )


def test_b130_a_request_that_is_not_blocked_ignores_the_retry_and_reads_no_results(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = FakeGh(labels=["forge", "retry"], comments=[cm(result("ba", "complete"), T)])
    outcome = retry(hub, capsys)
    assert "[forge] retry ignored: the request is not blocked\n" in outcome.err
    assert not any("comments" in a[1] for a in hub.argv() if a[0] == "api") and hub.dispatches == []


def test_b131_no_trusted_result_starts_the_ba_again(capsys: pytest.CaptureFixture[str]) -> None:
    hub = blocked(cm(result("ba", "complete"), T, "mallory"))
    retry(hub, capsys)
    assert hub.dispatched() == ["forge-ba-claude.yml"]


@pytest.mark.parametrize("name", [pytest.param(n, id=f"B132-{n}") for n in ("ba", "planner", "coder", "reviewer")])
def test_b132_a_blocked_result_runs_the_same_stage_again(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    hub = blocked(
        cm(result(name, "blocked", paths=["src/a.cs"]), T),
        pulls=P7,
        labels=["forge", "blocked", "retry", "ready-for-dev"],
        files=["src/a.cs"],
    )
    hub.comments.insert(0, cm(plan("src/a.cs"), "2026-11-18T08:00:00Z"))
    retry(hub, capsys)
    want = {
        "ba": "forge-ba-claude.yml",
        "planner": "forge-planner-claude.yml",
        "coder": "forge-coder-claude.yml",
        "reviewer": "forge-reviewer-claude.yml",
    }[name]
    assert hub.dispatched() == ([want] if name != "reviewer" else ["forge-reviewer-claude.yml"])


@pytest.mark.parametrize(
    ("last", "dispatched"),
    [
        pytest.param(("ba", "complete"), ["forge-planner-claude.yml"], id="B133-ba-complete"),
        pytest.param(("planner", "ready-for-review"), ["forge-coder-claude.yml"], id="B133-plan-ready"),
        pytest.param(("coder", "ready-for-review"), ["forge-reviewer-claude.yml"], id="B133-coder-done"),
        pytest.param(("reviewer", "changes-requested"), ["forge-planner-claude.yml"], id="B133-changes"),
    ],
)
def test_b133_the_newest_result_decides_the_next_stage(
    last: tuple[str, str], dispatched: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    agent_name, status = last
    older = cm(plan("src/a.cs"), "2026-11-18T08:00:00Z")
    hub = blocked(older, cm(result(agent_name, status, paths=["src/a.cs"] if agent_name == "planner" else []), T), pulls=P7,  # noqa: E501
                  labels=["forge", "blocked", "retry", "ready-for-dev"], files=["src/a.cs"])  # fmt: skip
    retry(hub, capsys)
    assert hub.dispatched() == dispatched


def test_b134_a_passed_review_goes_back_to_needs_review(capsys: pytest.CaptureFixture[str]) -> None:
    hub = blocked(cm(result("reviewer", "pass"), T))
    retry(hub, capsys)
    assert hub.label_set() == {"forge", "needs-review"} and hub.dispatches == [] and hub.posted == []


def test_b135_open_questions_set_the_state_without_a_comment(capsys: pytest.CaptureFixture[str]) -> None:
    hub = blocked(cm(result("ba", "needs-clarification"), T))
    retry(hub, capsys)
    assert hub.label_set() == {"forge", "needs-clarification"} and hub.posted == []


@pytest.mark.parametrize(
    ("body", "shown"),
    [
        pytest.param(result("coder", "complete"), "coder/complete", id="B136-coder-complete"),
        pytest.param("## Coder result:\n\nno yaml", "coder/unknown", id="B136-unknown"),
        pytest.param(
            result("reviewer", "needs-clarification").replace("needs-clarification", "weird"),
            "reviewer/weird",
            id="B136-weird",
        ),
    ],
)
def test_b136_any_other_result_blocks_with_the_stage_shown(
    body: str, shown: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = blocked(cm(body, T))
    retry(hub, capsys)
    assert (
        hub.dispatches == []
        and f"The latest result is `{shown}`, so there is no stage to continue from." in hub.posted[0]
    )


# ---------------------------------------------------------------- 10g: human events
@pytest.mark.parametrize(
    ("event", "action", "label"),
    [
        pytest.param("issues", "labeled", "bug", id="B137-other-label"),
        pytest.param("issues", "labeled", "", id="B137-no-label"),
        pytest.param("issues", "labeled", "Forge", id="B137-label-case"),
        pytest.param("issues", "unlabeled", "forge", id="B137-unlabeled"),
        pytest.param("issue_comment", "labeled", "forge", id="B137-other-event"),
        pytest.param("", "", "forge", id="B137-empty-event"),
    ],
)
def test_b137_only_issues_labeled_with_one_of_four_labels_is_a_human_event(
    event: str, action: str, label: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh(labels=["forge"])
    outcome = go(
        hub,
        capsys,
        {"FORGE_KIND": "human", "P_EVENT": event, "P_ACTION": action, "P_LABEL": label, "P_SENDER": "alice"},
    )
    assert (
        outcome.err == "[forge] ignored: only the labels forge, ready-for-dev, clarified and retry are human events\n"
    )
    assert not hub.gh_called()


def test_b138_an_unconfirmed_label_event_is_ignored(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(
        labels=["forge"], events=[{"event": "labeled", "label": {"name": "forge"}, "actor": {"login": "mallory"}}]
    )
    outcome = human("forge", hub, capsys)
    assert outcome.err == "[forge] ignored: the issue does not show this sender adding this label\n"
    assert hub.dispatches == []


def test_b139_a_sender_who_is_not_an_authorised_human_is_ignored(capsys: pytest.CaptureFixture[str]) -> None:
    outcome = human("forge", FakeGh(labels=["forge"], perm="read"), capsys)
    assert outcome.err.endswith("[forge] ignored: sender is not an authorized human\n") and outcome.hub.dispatches == []


@pytest.mark.parametrize(
    ("label", "labels", "effect"),
    [
        pytest.param("forge", ["forge"], "forge-ba-claude.yml", id="B140-forge"),
        pytest.param(
            "ready-for-dev",
            ["forge", "spec-review", "ready-for-dev"],
            "forge-coder-claude.yml",
            id="B140-ready-for-dev",
        ),
        pytest.param(
            "clarified", ["forge", "needs-clarification", "clarified"], "forge-ba-claude.yml", id="B140-clarified"
        ),
        pytest.param("retry", ["forge", "blocked", "retry"], "forge-ba-claude.yml", id="B140-retry"),
    ],
)
def test_b140_each_label_runs_its_own_action(
    label: str, labels: list[str], effect: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh(labels=labels, pulls=P7, comments=[cm(plan("src/a.cs"), T)] if label == "ready-for-dev" else [])
    human(label, hub, capsys)
    assert hub.dispatched() == [effect]
    if label in ("clarified", "retry"):
        assert label in hub.deleted()  # a signal, consumed at once


def test_b141_a_rejected_human_event_leaves_the_label_alone(capsys: pytest.CaptureFixture[str]) -> None:
    for hub in (
        FakeGh(labels=["forge", "retry", "blocked"], events=[]),
        FakeGh(labels=["forge", "retry", "blocked"], perm="read"),
        FakeGh(labels=["forge", "retry", "blocked"], user_type="Bot"),
    ):
        outcome = human("retry", hub, capsys)
        assert "retry" in outcome.hub.label_set() and outcome.hub.deleted() == []


# ---------------------------------------------------------------- section 11: agent results
@pytest.mark.parametrize(
    "conclusion",
    [pytest.param(c, id=f"B142-{c or 'empty'}") for c in ("failure", "cancelled", "timed_out", "skipped", "")],
)
def test_b142_a_run_that_did_not_succeed_blocks_and_its_result_is_not_read(
    conclusion: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result("ba", "complete"), T)])
    outcome = agent("ba", hub, capsys, CONCLUSION=conclusion)
    assert f"The `ba` run ended with `{conclusion}`." in hub.posted[0] and hub.dispatches == []
    assert not any("comments" in a[1] for a in outcome.hub.argv() if a[0] == "api" and "--jq" in a)


@pytest.mark.parametrize(
    ("comments", "started"),
    [
        pytest.param([], "2026-11-18T09:00:00Z", id="B143-none"),
        pytest.param([cm(result("ba", "complete"), "2026-11-18T08:59:59Z")], "2026-11-18T09:00:00Z", id="B143-stale"),
        pytest.param([cm(result("ba", "complete"), T, "mallory")], "2026-11-18T09:00:00Z", id="B143-forged"),
        pytest.param([cm(result("planner", "ready-for-review"), T)], "2026-11-18T09:00:00Z", id="B143-other-agent"),
    ],
)
def test_b143_a_missing_stale_or_untrusted_result_blocks(
    comments: list[dict[str, Any]], started: str, capsys: pytest.CaptureFixture[str]
) -> None:
    hub = FakeGh(labels=["forge"], comments=comments)
    agent("ba", hub, capsys, RUN_STARTED_AT=started)
    assert "The `ba` run produced no result comment." in hub.posted[0] and hub.dispatches == []


def test_b143_a_result_exactly_as_new_as_the_run_is_fresh(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result("ba", "complete"), "2026-11-18T09:00:00Z")])
    assert agent("ba", hub, capsys).hub.dispatched() == ["forge-planner-claude.yml"]


def test_b144_the_agent_and_its_status_are_logged_first(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result("ba", "complete"), T)])
    assert agent("ba", hub, capsys).err.startswith("[forge] ba -> complete\n")


def test_b145_ba_complete_sets_planning_and_dispatches_the_planner_on_the_issue_even_with_a_pr(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = FakeGh(labels=["forge"], pulls=P7, comments=[cm(result("ba", "complete"), T)])
    agent("ba", hub, capsys)
    assert hub.label_set() == {"forge", "planning"} and hub.dispatched() == ["forge-planner-claude.yml"]
    assert hub.fields_of()["thread"] == "12" and "pr" not in hub.fields_of()


def test_b146_a_ready_plan_needs_its_pull_request_then_waits_in_spec_review(capsys: pytest.CaptureFixture[str]) -> None:
    none = FakeGh(labels=["forge", "planning", "ready-for-dev"], pulls=[], comments=[cm(plan("src/a.cs"), T)])
    agent("planner", none, capsys)
    assert "The planner reported a plan but no pull request exists for `forge/issue-12`." in none.posted[0]
    assert none.label_set() == {"forge", "ready-for-dev", "blocked"}
    ready = FakeGh(labels=["forge", "planning", "ready-for-dev"], pulls=P7, comments=[cm(plan("src/a.cs"), T)])
    agent("planner", ready, capsys)
    assert ready.label_set() == {"forge", "spec-review"} and ready.posted == []


def test_b147_a_finished_coder_goes_through_the_scope_gate_to_the_reviewer(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(
        labels=["forge"], pulls=P7, files=["src/a.cs"],
        comments=[cm(plan("src/a.cs"), "2026-11-18T08:00:00Z"), cm(result("coder", "ready-for-review"), T)],
    )  # fmt: skip
    agent("coder", hub, capsys)
    assert hub.dispatched() == ["forge-reviewer-claude.yml"]


def test_b148_a_passed_review_waits_for_a_human(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result("reviewer", "pass"), T)])
    agent("reviewer", hub, capsys)
    assert hub.label_set() == {"forge", "needs-review"} and hub.dispatches == []


def test_b149_requested_changes_replan_on_the_pull_request(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "ready-for-dev"], pulls=P7, comments=[cm(result("reviewer", "changes-requested"), T)])
    agent("reviewer", hub, capsys)
    assert hub.label_set() == {"forge", "planning"} and hub.dispatched() == ["forge-planner-claude.yml"]
    assert hub.fields_of()["thread"] == "7"


@pytest.mark.parametrize("name", [pytest.param("ba", id="B150-ba"), pytest.param("planner", id="B150-planner")])
def test_b150_questions_set_the_state_and_comment(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge", "planning"], comments=[cm(result(name, "needs-clarification"), T)])
    agent(name, hub, capsys)
    assert hub.label_set() == {"forge", "needs-clarification"}
    assert hub.posted == [
        "<!-- forge:orchestrator -->\n**Questions above.** Answer them in a comment, then add the label `clarified` to continue."  # noqa: E501
    ]


def test_b151_a_blocked_agent_blocks_the_request(capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result("coder", "blocked"), T)])
    agent("coder", hub, capsys)
    assert "The `coder` agent reported that it is blocked. Its result comment explains why." in hub.posted[0]
    assert "blocked" in hub.label_set()


@pytest.mark.parametrize(
    ("name", "status"),
    [
        pytest.param("reviewer", "needs-clarification", id="B152-reviewer-questions"),
        pytest.param("ba", "ready-for-review", id="B152-wrong-pair"),
        pytest.param("coder", "complete", id="B152-coder-complete"),
        pytest.param("ba", "weird", id="B152-weird"),
    ],
)
def test_b152_any_other_status_is_unknown(name: str, status: str, capsys: pytest.CaptureFixture[str]) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result(name, status), T)])
    agent(name, hub, capsys)
    assert f"The `{name}` agent reported an unknown status `{status}`." in hub.posted[0]


def test_b153_the_agent_name_is_not_validated_and_an_unknown_name_finds_no_result(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hub = FakeGh(labels=["forge"], comments=[cm(result("ba", "complete"), T)])
    agent("infra", hub, capsys)
    assert "The `infra` run produced no result comment." in hub.posted[0] and hub.dispatches == []
