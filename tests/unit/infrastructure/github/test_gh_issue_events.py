"""Translated cases from GhIssueEventsTests.cs."""

import pytest

from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.infrastructure.github.gh_issue_events import GhIssueEvents

from .fakes.fake_gh_runner import FakeGhRunner

REQUEST = RequestRef("octo/target", 7)


def test_events_keep_pages_order_and_projection_argv() -> None:
    output = '{"event":"labeled","label":"forge","actor":"alice"}\n{"event":"unlabeled","label":"forge","actor":"bob"}\n{"event":"labeled","label":"forge","actor":"carol"}'  # noqa: E501 (verbatim C# literal)
    runner = FakeGhRunner.returning(output)
    events = GhIssueEvents(runner).get_events(REQUEST)
    assert [(e.kind, e.label, e.actor) for e in events or []] == [
        ("labeled", "forge", "alice"),
        ("unlabeled", "forge", "bob"),
        ("labeled", "forge", "carol"),
    ]
    assert runner.calls == [
        (
            "api",
            "repos/octo/target/issues/7/events",
            "--paginate",
            "--jq",
            ".[] | {event: .event, label: .label.name, actor: .actor.login}",
        )
    ]


def test_missing_values_and_valid_kinds() -> None:
    events = GhIssueEvents(
        FakeGhRunner.returning('{"event":"closed","label":null,"actor":null}\n{"event":"renamed"}')
    ).get_events(REQUEST)
    assert [(e.kind, e.label, e.actor) for e in events or []] == [("closed", None, None), ("renamed", None, None)]


@pytest.mark.parametrize(
    "line",
    [
        '{"label":"forge","actor":"alice"}',
        '{"event":null}',
        '{"event":5}',
        '{"event":""}',
        '{"event":"Labeled"}',
        '{"event":"la beled"}',
    ],
)
def test_events_without_kind_are_ignored(line: str) -> None:
    events = GhIssueEvents(FakeGhRunner.returning(line + '\n{"event":"labeled","label":"x","actor":"a"}')).get_events(
        REQUEST
    )
    assert [(e.kind, e.label, e.actor) for e in events or []] == [("labeled", "x", "a")]


def test_odd_labels_and_actors_become_null() -> None:
    output = "\n".join(
        [
            '{"event":"labeled","label":"a\\nb","actor":"x/../y"}',
            '{"event":"labeled","label":"' + "l" * 101 + '","actor":"' + "a" * 101 + '"}',
            '{"event":"labeled","label":"   ","actor":"bad\\u0000"}',
            '{"event":"labeled","label":"needs: \\"x\\" --help","actor":"app[bot]"}',
            '{"event":"labeled","label":7,"actor":{}}',
        ]
    )
    events = GhIssueEvents(FakeGhRunner.returning(output)).get_events(REQUEST)
    assert len(events or []) == 5
    assert (events or [])[0].label is None and (events or [])[0].actor is None
    assert (events or [])[3].label == 'needs: "x" --help' and (events or [])[3].actor == "app[bot]"
    assert (events or [])[4].label is None and (events or [])[4].actor is None


def test_empty_output_and_malformed_output() -> None:
    assert GhIssueEvents(FakeGhRunner.returning("")).get_events(REQUEST) == []
    for output in [
        "not json",
        '{"event":"labeled"',
        '{"event":"labeled"}\n{',
        "12",
        '"labeled"',
        '[{"event":"labeled"}]',
    ]:
        assert GhIssueEvents(FakeGhRunner.returning(output)).get_events(REQUEST) is None


def test_failure_startup_cancellation_and_bad_request() -> None:
    assert GhIssueEvents(FakeGhRunner.failing(stdout='{"event":"labeled"}')).get_events(REQUEST) is None
    assert (
        GhIssueEvents(FakeGhRunner(lambda _: (_ for _ in ()).throw(RuntimeError("no gh")))).get_events(REQUEST) is None
    )
    with pytest.raises(InterruptedError):
        GhIssueEvents(FakeGhRunner(lambda _: (_ for _ in ()).throw(InterruptedError()))).get_events(REQUEST)
    for repo, issue in [
        ("octo/target/extra", 7),
        ("octo/../x", 7),
        ("octo/target?per_page=1", 7),
        ("octo", 7),
        ("", 7),
        ("octo/target", 0),
        ("octo/target", -1),
    ]:
        runner = FakeGhRunner.returning('{"event":"labeled"}')
        assert GhIssueEvents(runner).get_events(RequestRef(repo, issue)) is None
        assert runner.calls == []
