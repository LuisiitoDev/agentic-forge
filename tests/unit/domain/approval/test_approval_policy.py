"""Translated ApprovalRulesTests and approval checklist coverage."""

import pytest

from agentic_forge.domain.approval import (
    ApprovalDecision,
    ApprovalFacts,
    ApprovalPolicy,
    ApprovalRefusal,
    PlanFacts,
    WriterFacts,
    is_authorised,
)
from agentic_forge.domain.approval.task_count import is_positive
from agentic_forge.domain.workflow import AgentStatus, Reason, ResultThread, Stage, StateEffect, StateLabel
from agentic_forge.domain.workflow.transition import Transition

DECLARED = ("src/app",)


def plan(
    app: str = "2",
    infra: str = "0",
    declared: tuple[str, ...] | None = None,
    status: AgentStatus = AgentStatus.READY_FOR_REVIEW,
) -> PlanFacts:
    return PlanFacts(status, app, infra, DECLARED if declared is None else declared)


def facts(
    spec_review: bool = True,
    requester: str = "alice",
    pr_open: bool = True,
    selected_plan: PlanFacts | None = None,
    plan_missing: bool = False,
    changed: tuple[str, ...] | None = None,
    changed_unreadable: bool = False,
    role: str = "write",
    sender: str = "bob",
) -> ApprovalFacts:
    return ApprovalFacts(
        sender,
        spec_review,
        requester,
        pr_open,
        None if plan_missing else selected_plan or plan(),
        None if changed_unreadable else ("src/app/x.cs",) if changed is None else changed,
        role,
    )


def policy(allow_self: str | None = None, sensitive: str | None = None) -> ApprovalPolicy:
    return ApprovalPolicy(allow_self, sensitive)


@pytest.mark.parametrize(
    ("approval_facts", "approval_policy", "expected"),
    [
        (facts(spec_review=False), policy(), ApprovalRefusal.NOT_AWAITING_APPROVAL),
        (facts(requester=""), policy(), ApprovalRefusal.REQUESTER_UNKNOWN),
        (facts(requester="Bob", sender="bob"), policy(), ApprovalRefusal.SELF_APPROVAL),
        (facts(pr_open=False), policy(), ApprovalRefusal.NO_PLAN_PULL_REQUEST),
        (facts(plan_missing=True), policy(), ApprovalRefusal.NO_PLANNER_RESULT),
        (
            facts(selected_plan=plan(status=AgentStatus.CHANGES_REQUESTED)),
            policy(),
            ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW,
        ),
        (
            facts(selected_plan=PlanFacts(AgentStatus.READY_FOR_REVIEW, "2", "0", None)),
            policy(sensitive="infra/"),
            ApprovalRefusal.PLAN_PATHS_UNREADABLE,
        ),
        (facts(changed_unreadable=True), policy(sensitive="infra/"), ApprovalRefusal.PLAN_PATHS_UNREADABLE),
        (
            facts(changed=("infra/x.tf",), role="write"),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (
            facts(changed=("infra/x.tf",), role=""),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (
            facts(changed=("infra/x.tf",), role="write"),
            policy(sensitive="INFRA/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (facts(selected_plan=plan(declared=())), policy(), ApprovalRefusal.NO_DECLARED_PATHS),
        (facts(selected_plan=plan(declared=(" ", ""))), policy(), ApprovalRefusal.NO_DECLARED_PATHS),
        (
            facts(selected_plan=PlanFacts(AgentStatus.READY_FOR_REVIEW, "2", "0", None)),
            policy(),
            ApprovalRefusal.NO_DECLARED_PATHS,
        ),
        (facts(selected_plan=plan(infra="2")), policy(), ApprovalRefusal.INFRASTRUCTURE_TASKS),
    ],
    ids=["P5", "P8", "P9", "P12", "P14", "P16", "P18", "P19", "P30", "P31", "P20", "P36", "P37", "P35", "P39"],
)
def test_refusal_rows_match_csharp(
    approval_facts: ApprovalFacts, approval_policy: ApprovalPolicy, expected: ApprovalRefusal
) -> None:
    decision = approval_policy.evaluate(approval_facts)
    assert decision.refusal is expected
    assert decision.removes_ready_for_dev


@pytest.mark.parametrize(
    ("approval_facts", "approval_policy", "approved"),
    [
        (facts(), policy(), True),
        (facts(requester="bob", sender="bob"), policy(allow_self="true"), True),
        (facts(changed=("infra/x.tf",), role="maintain"), policy(sensitive="infra/"), True),
        (facts(changed=("infra/x.tf",), role="admin"), policy(sensitive="infra/"), True),
        (facts(changed=("infra-docs/x.md",), role="write"), policy(sensitive="infra"), True),
        (facts(changed=("infra/x.tf",), role="write"), policy(), True),
        (facts(selected_plan=plan(infra="1 task")), policy(), True),
    ],
    ids=["P6", "P7", "P29", "P28", "P23", "P2", "P42"],
)
def test_accept_rows_match_csharp(
    approval_facts: ApprovalFacts, approval_policy: ApprovalPolicy, approved: bool
) -> None:
    assert approval_policy.evaluate(approval_facts).is_approved is approved


@pytest.mark.parametrize(
    ("app_tasks", "coder_dispatched"),
    [("3", True), ("0", False), ("x3", False), ("00", False), ("", False)],
    ids=["P44", "P45-zero", "P45-nondigit", "P45-zero-padded", "P45-empty"],
)
def test_accepted_dispatches_coder_only_with_application_tasks(app_tasks: str, coder_dispatched: bool) -> None:
    decision = policy().evaluate(facts(selected_plan=plan(app=app_tasks)))
    assert decision.is_approved
    if coder_dispatched:
        assert decision.next == Transition.send(
            Stage.CODER,
            ResultThread.PLAN_PULL_REQUEST,
            StateEffect.remove(StateLabel.SPEC_REVIEW),
        )
        assert not decision.removes_ready_for_dev
    else:
        assert decision.next == Transition.block(Reason.NO_APPLICATION_TASKS)


def test_refused_exposes_sensitive_paths_that_caused_it() -> None:
    decision = policy(sensitive="infra/").evaluate(facts(changed=("infra/x.tf",), role="write"))
    assert decision.sensitive_paths == ("infra/x.tf",)


@pytest.mark.parametrize(
    ("writer_facts", "allowed"),
    [
        (WriterFacts("bob", "User", "write"), True),
        (WriterFacts("bob", "User", "admin"), True),
        (WriterFacts("bob", "User", "read"), False),
        (WriterFacts("bob", "User", "maintain"), False),
        (WriterFacts("forge[bot]", "Bot", "write"), False),
        (WriterFacts("bob", None, "write"), False),
        (WriterFacts("bob", "User", None), False),
        (WriterFacts("", "User", "write"), False),
        (WriterFacts("bob", "user", "write"), False),
        (WriterFacts("bob", " User\n", " write\n"), True),
    ],
    ids=[
        "P56-write",
        "P56-admin",
        "P57-read",
        "P57-maintain",
        "P53-bot",
        "P51-null-type",
        "P52-null-permission",
        "P50-empty",
        "P54-case",
        "P58-trim",
    ],
)
def test_human_writer_needs_human_write_access(writer_facts: WriterFacts, allowed: bool) -> None:
    assert is_authorised(writer_facts) is allowed


@pytest.mark.parametrize(
    ("text", "allowed"),
    [("true", True), ("True", False), ("1", False), ("", False), (None, False), (" true", False)],
    ids=["P1-true", "P1-case", "P1-one", "P1-empty", "P1-null", "P1-leading-space"],
)
def test_self_approval_flag_is_exactly_true(text: str | None, allowed: bool) -> None:
    assert policy(allow_self=text).allow_self_approval is allowed


def test_self_approval_is_refused_when_flag_is_true_but_not_exactly() -> None:
    result = policy(allow_self="True").evaluate(facts(requester="bob", sender="bob"))
    assert result.refusal is ApprovalRefusal.SELF_APPROVAL


@pytest.mark.parametrize(
    ("text", "positive"),
    [("0", False), ("1", True), ("10", True), ("00", False), ("", False), (None, False), ("1 ", False), ("x", False)],
    ids=["zero", "one", "ten", "zero-padded", "empty", "null", "trailing-space", "nondigit"],
)
def test_task_count_is_positive_only_for_digit_string_above_zero(text: str | None, positive: bool) -> None:
    assert is_positive(text) is positive


@pytest.mark.parametrize(
    ("text", "configured"),
    [(None, False), ("", False), (",", True), (" ", True)],
    ids=["P2-null", "P2-empty", "P3-separator", "P3-whitespace"],
)
def test_sensitive_configuration_presence(text: str | None, configured: bool) -> None:
    assert policy(sensitive=text).sensitive_paths.is_configured is configured


@pytest.mark.parametrize(
    ("approval_facts", "approval_policy", "expected"),
    [
        (facts(spec_review=False, pr_open=False), policy(), ApprovalRefusal.NOT_AWAITING_APPROVAL),
        (facts(sender="", requester="alice"), policy(), None),
        (facts(pr_open=True), policy(), None),
        (facts(selected_plan=plan()), policy(), None),
        (
            facts(changed=("infra/x.tf",), role="Admin"),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (
            facts(changed=("infra/x.tf",), role="MAINTAIN"),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (facts(changed=("infra/x.tf",), role=" admin "), policy(sensitive="infra/"), None),
        (facts(changed=("src/app/x.cs",), role=""), policy(sensitive="infra/"), None),
        (
            facts(changed=("./infra/x",), role="write"),
            policy(sensitive="infra"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (
            facts(changed=("/infra/x",), role="write"),
            policy(sensitive="infra"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (facts(changed=(" infra/x",), role="write"), policy(sensitive="infra"), None),
        (
            facts(changed=("file..txt",), role="write"),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (
            facts(changed=("../x",), role="write"),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (
            facts(changed=("infra/../x",), role="write"),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (
            facts(selected_plan=plan(declared=("infra/x.tf",)), changed=("src/app/x.cs",)),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (facts(changed=("infra/x.tf",)), policy(sensitive=","), None),
        (facts(changed=("infra/x.tf",)), policy(sensitive=" "), None),
    ],
    ids=[
        "P4",
        "P11",
        "P13",
        "P17",
        "P32-admin-case",
        "P32-maintain-case",
        "P33",
        "P34",
        "P24-dot-slash",
        "P24-root-slash",
        "P24-leading-space",
        "P26-file-dotdot",
        "P27-parent",
        "P27-nested-parent",
        "P21-declared-hit",
        "P3-comma-no-hits",
        "P3-space-no-hits",
    ],
)
def test_sensitive_and_policy_edge_cases(
    approval_facts: ApprovalFacts, approval_policy: ApprovalPolicy, expected: ApprovalRefusal | None
) -> None:
    assert approval_policy.evaluate(approval_facts).refusal is expected


@pytest.mark.parametrize(
    ("approval_facts", "approval_policy", "expected"),
    [
        (facts(requester="alice", sender="bob"), policy(), None),
        (facts(pr_open=True), policy(), None),
        (facts(selected_plan=plan()), policy(), None),
        (
            facts(selected_plan=plan(declared=("src/app",)), changed=("infra/x.tf",)),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (facts(selected_plan=plan(declared=("src/app",))), policy(), None),
        (facts(selected_plan=plan(infra="0")), policy(), None),
        (facts(selected_plan=plan(infra="00")), policy(), None),
        (facts(selected_plan=plan(infra="")), policy(), None),
        (facts(selected_plan=plan(infra="1 ")), policy(), None),
        (facts(selected_plan=plan(infra="x")), policy(), None),
    ],
    ids=["P10", "P13", "P17", "P22", "P38", "P40", "P41", "P41-empty", "P43-space", "P43-nondigit"],
)
def test_checklist_pass_and_changed_path_cases(
    approval_facts: ApprovalFacts, approval_policy: ApprovalPolicy, expected: ApprovalRefusal | None
) -> None:
    assert approval_policy.evaluate(approval_facts).refusal is expected


@pytest.mark.parametrize(
    ("sensitive", "path", "matched"),
    [
        ("infra/a, src/b\nlib/", "src/b/file.py", True),
        (" in fra ", "infra/file.py", True),
        ("infra", "infra-docs/x.md", False),
    ],
    ids=["P25-multiple-delimiters", "P25-whitespace-removed", "P23-whole-segment"],
)
def test_sensitive_prefix_parsing(sensitive: str, path: str, matched: bool) -> None:
    approval_policy = policy(sensitive=sensitive)
    result = approval_policy.evaluate(facts(changed=(path,), role="write"))
    assert (result.refusal is ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN) is matched


@pytest.mark.parametrize(
    ("approval_facts", "approval_policy", "expected"),
    [
        (facts(spec_review=False), policy(), ApprovalRefusal.NOT_AWAITING_APPROVAL),
        (facts(requester=""), policy(), ApprovalRefusal.REQUESTER_UNKNOWN),
        (facts(requester="Bob", sender="bob"), policy(), ApprovalRefusal.SELF_APPROVAL),
        (facts(pr_open=False), policy(), ApprovalRefusal.NO_PLAN_PULL_REQUEST),
        (facts(plan_missing=True), policy(), ApprovalRefusal.NO_PLANNER_RESULT),
        (
            facts(selected_plan=plan(status=AgentStatus.CHANGES_REQUESTED)),
            policy(),
            ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW,
        ),
        (
            facts(changed=("infra/x.tf",), role="write"),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (facts(selected_plan=plan(declared=())), policy(), ApprovalRefusal.NO_DECLARED_PATHS),
        (facts(selected_plan=plan(infra="2")), policy(), ApprovalRefusal.INFRASTRUCTURE_TASKS),
        (
            facts(spec_review=False, requester="bob", pr_open=False, plan_missing=True),
            policy(),
            ApprovalRefusal.NOT_AWAITING_APPROVAL,
        ),
        (facts(requester="bob", pr_open=False), policy(), ApprovalRefusal.SELF_APPROVAL),
        (facts(pr_open=False, plan_missing=True), policy(), ApprovalRefusal.NO_PLAN_PULL_REQUEST),
        (
            facts(selected_plan=plan(status=AgentStatus.CHANGES_REQUESTED, infra="2"), changed=("infra/x",)),
            policy(sensitive="infra/"),
            ApprovalRefusal.PLAN_NOT_READY_FOR_REVIEW,
        ),
        (
            facts(selected_plan=plan(declared=(), infra="2"), changed=("infra/x",)),
            policy(sensitive="infra/"),
            ApprovalRefusal.SENSITIVE_NEEDS_ADMIN_OR_MAINTAIN,
        ),
        (facts(selected_plan=plan(declared=(), infra="2")), policy(), ApprovalRefusal.NO_DECLARED_PATHS),
    ],
    ids=[
        "P4-order-spec",
        "P4-order-self",
        "P4-order-self-case",
        "P4-order-pr",
        "P4-order-plan",
        "P4-order-status",
        "P4-order-sensitive",
        "P4-order-declared",
        "P4-order-infra",
        "P4-multiple-spec-before-self",
        "P4-multiple-self-before-pr",
        "P4-multiple-pr-before-plan",
        "P4-multiple-status-before-sensitive",
        "P4-multiple-sensitive-before-declared",
        "P4-multiple-declared-before-infra",
    ],
)
def test_policy_refuses_in_rule_order(
    approval_facts: ApprovalFacts, approval_policy: ApprovalPolicy, expected: ApprovalRefusal
) -> None:
    assert approval_policy.evaluate(approval_facts).refusal is expected


@pytest.mark.parametrize(
    ("writer_facts", "allowed"),
    [
        (WriterFacts("bob", "Organization", "write"), False),
        (WriterFacts("bob", "User", "triage"), False),
        (WriterFacts("bob", "User", "Write"), False),
    ],
    ids=["P55-other-account", "P57-triage", "P59-case-permission"],
)
def test_writer_rejects_other_types_and_permissions(writer_facts: WriterFacts, allowed: bool) -> None:
    assert is_authorised(writer_facts) is allowed


def test_approval_decision_constructors_and_read_only_result() -> None:
    refusal = ApprovalDecision.refused(ApprovalRefusal.SELF_APPROVAL)
    accepted = ApprovalDecision.accepted(Transition.block(Reason.NO_APPLICATION_TASKS))
    assert refusal.refusal is ApprovalRefusal.SELF_APPROVAL
    assert refusal.sensitive_paths == ()
    assert refusal.removes_ready_for_dev and not refusal.is_approved
    assert accepted.is_approved and not accepted.removes_ready_for_dev
    assert accepted.next == Transition.block(Reason.NO_APPLICATION_TASKS)


def test_sensitive_refusal_hits_are_distinct_and_sorted_ordinal() -> None:
    selected_plan = plan(declared=("infra/z.tf", "infra/a.tf", "infra/z.tf"))
    result = policy(sensitive="infra/").evaluate(
        facts(selected_plan=selected_plan, changed=("infra/m.tf", "infra/a.tf"), role="write")
    )
    assert result.sensitive_paths == ("infra/a.tf", "infra/m.tf", "infra/z.tf")


def test_null_sensitive_setting_skips_sensitive_gate_before_path_and_role_checks() -> None:
    assert policy().evaluate(facts(changed_unreadable=True, role="")).is_approved


@pytest.mark.parametrize("expected", [ApprovalRefusal.NO_PLANNER_RESULT], ids=["P46"])
def test_accept_with_missing_plan_is_defensively_refused(expected: ApprovalRefusal) -> None:
    # The policy's plan rule normally catches this first; this exercises ApprovalPolicy.Accept directly.
    assert ApprovalPolicy._accept(facts(plan_missing=True)).refusal is expected


@pytest.mark.parametrize("expected", [ApprovalRefusal.NOT_AWAITING_APPROVAL], ids=["P47"])
def test_every_refusal_removes_ready_for_dev(expected: ApprovalRefusal) -> None:
    result = policy().evaluate(facts(spec_review=False))
    assert result.removes_ready_for_dev
    assert result.refusal is expected


@pytest.mark.parametrize("app_tasks", ["2"], ids=["P48"])
def test_accepted_decision_does_not_remove_ready_for_dev(app_tasks: str) -> None:
    result = policy().evaluate(facts(selected_plan=plan(app=app_tasks)))
    assert result.is_approved
    assert not result.removes_ready_for_dev


@pytest.mark.parametrize("expected_paths", [("infra/x.tf",)], ids=["P49"])
def test_sensitive_refusal_carries_distinct_hits(expected_paths: tuple[str, ...]) -> None:
    result = policy(sensitive="infra/").evaluate(facts(changed=("infra/x.tf",), role="write"))
    assert result.sensitive_paths == expected_paths
