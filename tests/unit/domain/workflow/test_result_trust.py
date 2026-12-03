"""Translated ResultTrustTests cases; the W1-W7 checklist rows are in test_stage_rules.py."""

import pytest

from agentic_forge.domain.workflow.agent_status import AgentStatus
from agentic_forge.domain.workflow.agent_statuses import parse
from agentic_forge.domain.workflow.result_comment import ResultComment
from agentic_forge.domain.workflow.result_trust import latest, trusted
from agentic_forge.domain.workflow.stage import Stage

BOT = "forge[bot]"


def comment(author: str | None, created_at: str, body: str, status: str = "complete") -> ResultComment:
    return ResultComment(author, created_at, body, status)


@pytest.mark.parametrize(
    ("author", "body", "status", "expected"),
    [
        (BOT, "## Planner result: x", AgentStatus.COMPLETE, True),
        ("alice", "## Planner result: x", AgentStatus.COMPLETE, False),
        (None, "## Planner result: x", AgentStatus.COMPLETE, False),
        (BOT, "## Coder results: x", AgentStatus.COMPLETE, False),
        (BOT, "text ## Coder result: x", AgentStatus.COMPLETE, False),
    ],
    ids=["bot-result", "human-author", "null-author", "near-miss-heading", "heading-not-at-start"],
)
def test_trusted_requires_bot_and_stage_heading(
    author: str | None, body: str, status: AgentStatus, expected: bool
) -> None:
    found = trusted([comment(author, "2026-12-01T10:00:00Z", body, "complete")], BOT)
    assert (len(found) == 1) is expected
    if expected:
        assert found[0].status is status


def test_latest_is_newest_by_created_at_not_first_in_input() -> None:
    found = latest(
        [
            comment(BOT, "2026-12-01T11:00:00Z", "## Reviewer result: x", "changes-requested"),
            comment(BOT, "2026-12-01T10:00:00Z", "## Reviewer result: x", "pass"),
        ],
        BOT,
        Stage.REVIEWER,
    )
    assert found is not None and found.status is AgentStatus.CHANGES_REQUESTED


def test_latest_on_a_tie_takes_the_last_input() -> None:
    found = latest(
        [
            comment(BOT, "2026-12-01T10:00:00Z", "## BA result: x", "blocked"),
            comment(BOT, "2026-12-01T10:00:00Z", "## BA result: x", "complete"),
        ],
        BOT,
        Stage.BA,
    )
    assert found is not None and found.status is AgentStatus.COMPLETE


def test_latest_of_a_stage_ignores_other_stages() -> None:
    found = latest(
        [
            comment(BOT, "2026-12-01T10:00:00Z", "## BA result: x"),
            comment(BOT, "2026-12-01T11:00:00Z", "## Planner result: x"),
        ],
        BOT,
        Stage.BA,
    )
    assert found is not None and found.stage is Stage.BA


def test_latest_is_none_when_no_trusted_result_exists() -> None:
    assert latest([comment("alice", "2026-12-01T10:00:00Z", "## Planner result: x")], BOT, Stage.PLANNER) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ready-for-review", AgentStatus.READY_FOR_REVIEW),
        ("Ready-For-Review", AgentStatus.UNKNOWN),
        ("", AgentStatus.UNKNOWN),
        ("changes-requested", AgentStatus.CHANGES_REQUESTED),
        ("needs-clarification", AgentStatus.NEEDS_CLARIFICATION),
        ("blocked", AgentStatus.BLOCKED),
    ],
)
def test_status_is_exact_match_or_unknown(text: str, expected: AgentStatus) -> None:
    assert parse(text) is expected
