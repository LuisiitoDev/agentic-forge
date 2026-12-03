"""Translations of ConfirmLabelSenderTests.cs (all facts and theory cases)."""

import pytest
from fakes.fake_issue_events import FakeIssueEvents
from fakes.fake_label_event_github_reader import FakeLabelEventGitHubReader

from agentic_forge.application.ports.issue_event import IssueEvent
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.application.requests.confirm_label_sender import ConfirmLabelSender
from agentic_forge.application.requests.label_sender_refusal import LabelSenderRefusal as Refusal

REQUEST = RequestRef("o/r", 12)


def context() -> tuple[FakeLabelEventGitHubReader, FakeIssueEvents, ConfirmLabelSender]:
    github, events = FakeLabelEventGitHubReader(), FakeIssueEvents()
    github.labels.update(("forge", "ready-for-dev"))
    return github, events, ConfirmLabelSender(github, events)


def labeled(actor: str | None, label: str = "ready-for-dev") -> IssueEvent:
    return IssueEvent("labeled", label, actor)


def unlabeled(actor: str | None, label: str = "ready-for-dev") -> IssueEvent:
    return IssueEvent("unlabeled", label, actor)


def test_matching_actor_is_confirmed() -> None:
    _, events, use_case = context()
    events.events = [labeled("alice")]
    result = use_case.execute(REQUEST, "ready-for-dev", "alice")
    assert result.is_confirmed and result.refusal is None


@pytest.mark.parametrize(("actor", "sender"), [("Alice", "alice"), ("alice", "ALICE"), ("  alice  ", "alice")])
def test_logins_compare_case_insensitively_after_trimming_the_actor(actor: str, sender: str) -> None:
    _, events, use_case = context()
    events.events = [labeled(actor)]
    assert use_case.execute(REQUEST, "ready-for-dev", sender).is_confirmed


def test_other_actor_is_refused() -> None:
    _, events, use_case = context()
    events.events = [labeled("mallory")]
    result = use_case.execute(REQUEST, "ready-for-dev", "alice")
    assert not result.is_confirmed and result.refusal is Refusal.ACTOR_MISMATCH


@pytest.mark.parametrize(
    ("history", "expected"),
    [([labeled("alice"), labeled("mallory")], Refusal.ACTOR_MISMATCH), ([labeled("mallory"), labeled("alice")], None)],
)
def test_only_the_latest_labeled_event_counts(history: list[IssueEvent], expected: Refusal | None) -> None:
    _, events, use_case = context()
    events.events = history
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").refusal is expected


def test_label_removed_and_added_again_is_judged_by_the_latest_addition() -> None:
    _, events, use_case = context()
    events.events = [labeled("alice"), unlabeled("alice"), labeled("mallory")]
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").refusal is Refusal.ACTOR_MISMATCH


def test_an_unlabeled_event_after_the_addition_does_not_change_the_actor() -> None:
    _, events, use_case = context()
    events.events = [labeled("alice"), unlabeled("mallory")]
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").is_confirmed


def test_events_of_other_labels_are_ignored() -> None:
    _, events, use_case = context()
    events.events = [labeled("alice"), labeled("mallory", "forge"), IssueEvent("commented", None, "mallory")]
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").is_confirmed


def test_the_label_name_compares_exactly() -> None:
    github, events, use_case = context()
    github.labels.add("Ready-For-Dev")
    events.events = [labeled("alice")]
    assert use_case.execute(REQUEST, "Ready-For-Dev", "alice").refusal is Refusal.NO_MATCHING_EVENT


def test_no_events_is_refused() -> None:
    _, _, use_case = context()
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").refusal is Refusal.NO_MATCHING_EVENT


def test_unreadable_events_are_refused() -> None:
    _, events, use_case = context()
    events.events = None
    result = use_case.execute(REQUEST, "ready-for-dev", "alice")
    assert not result.is_confirmed and result.refusal is Refusal.EVENTS_UNREADABLE


def test_a_latest_event_without_actor_is_refused_and_no_earlier_event_is_used() -> None:
    _, events, use_case = context()
    events.events = [labeled("alice"), labeled(None)]
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").refusal is Refusal.ACTOR_MISMATCH


def test_a_label_no_longer_on_the_issue_is_refused_without_reading_events() -> None:
    github, events, use_case = context()
    github.labels.remove("ready-for-dev")
    events.events = [labeled("alice")]
    assert use_case.execute(REQUEST, "ready-for-dev", "alice").refusal is Refusal.LABEL_NOT_ON_ISSUE
    assert events.reads == 0


def test_an_empty_label_is_refused() -> None:
    github, events, use_case = context()
    assert use_case.execute(REQUEST, "", "alice").refusal is Refusal.LABEL_NOT_ON_ISSUE
    assert events.reads == 0


@pytest.mark.parametrize("sender", ["", " ", "alice\nmallory", "alice[bot]", "al\0ice", "alice; rm -rf /", '"alice"'])
def test_odd_sender_strings_that_are_not_the_actor_are_refused(sender: str) -> None:
    _, events, use_case = context()
    events.events = [labeled("alice")]
    result = use_case.execute(REQUEST, "ready-for-dev", sender)
    assert not result.is_confirmed and result.refusal is Refusal.ACTOR_MISMATCH


@pytest.mark.parametrize("actor", ["alice\nmallory", "", '"alice"'])
def test_odd_actor_strings_never_match_a_plain_sender(actor: str) -> None:
    _, events, use_case = context()
    events.events = [labeled(actor)]
    assert not use_case.execute(REQUEST, "ready-for-dev", "alice").is_confirmed


def test_an_odd_string_confirms_only_against_itself() -> None:
    _, events, use_case = context()
    odd = 'weird-User"; $(x)'
    events.events = [labeled(odd)]
    assert use_case.execute(REQUEST, "ready-for-dev", odd.upper()).is_confirmed


def test_null_guards_and_port_errors_match_the_sync_contract() -> None:
    github, events, use_case = context()
    with pytest.raises(TypeError):
        ConfirmLabelSender(None, events)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        ConfirmLabelSender(github, None)  # type: ignore[arg-type]
    for args in ((None, "forge", "alice"), (REQUEST, None, "alice"), (REQUEST, "forge", None)):
        with pytest.raises(TypeError):
            use_case.execute(*args)  # type: ignore[arg-type]

    error = LookupError("port failed")

    class RaisingEvents(FakeIssueEvents):
        def get_events(self, request: RequestRef) -> list[IssueEvent] | None:
            raise error

    github.labels.add("ready-for-dev")
    with pytest.raises(LookupError) as raised:
        ConfirmLabelSender(github, RaisingEvents()).execute(REQUEST, "ready-for-dev", "alice")
    assert raised.value is error
