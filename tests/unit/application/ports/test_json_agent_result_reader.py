"""Application result reader port tests translated from its C# integration cases."""

from pathlib import Path

import pytest

from agentic_forge.application.ports import AgentResultReading, PlanSummary, ResultRefusal
from agentic_forge.infrastructure.agent_results import PLAN_UNREADABLE, JsonAgentResultReader

ROOT = Path(__file__).resolve().parents[4]
FIXTURES = ROOT / "tests" / "AgenticForge.IntegrationTest" / "Fixtures" / "result-comments"


def _planner(fields: str, status: str = "ready-for-review") -> str:
    return (
        f"## Planner result: {status}\n\n```json\n"
        f'{{"contractVersion":"1.0","status":"{status}","type":"feature","plan_dir":".forge/requests/12/",{fields}}}\n'
        "```\n\n### Summary\nx\n"
    )


@pytest.mark.parametrize("folder", ["valid", "invalid"])
def test_translated_agent_reader_fixture_cases(folder: str) -> None:
    reader = JsonAgentResultReader()
    for fixture in sorted((FIXTURES / folder).glob("*.md")):
        result = reader.read(fixture.read_text(encoding="utf-8"))
        assert result.is_valid is (folder == "valid"), fixture.name
        if folder == "invalid":
            assert result.payload is None
            assert result.plan is None
            assert all(refusal.code for refusal in result.refusals)
        else:
            assert (result.plan is not None) is (result.agent == "planner")


def test_plan_summary_translation_and_optional_infra_count() -> None:
    result = JsonAgentResultReader().read((FIXTURES / "valid" / "planner-ready.md").read_text(encoding="utf-8"))
    assert result.plan == PlanSummary(("src/a.cs", "docs/plan"), "3", "")


@pytest.mark.parametrize(
    ("row", "fields", "status", "expected"),
    [
        pytest.param(
            "R55",
            '"tasks":{"app":3},"paths":["src/a.cs"]',
            "ready-for-review",
            PlanSummary(("src/a.cs",), "3", ""),
            id="R55",
        ),
        pytest.param(
            "R61",
            '"tasks":{"app":2,"infra":1},"paths":["src/a.cs"]',
            "ready-for-review",
            PlanSummary(("src/a.cs",), "2", "1"),
            id="R61",
        ),
        pytest.param("R64", '"tasks":{"app":0},"paths":[]', "needs-clarification", PlanSummary((), "0", ""), id="R64"),
        pytest.param(
            "R66", '"tasks":{"app":0},"paths":["a,b"]', "ready-for-review", PlanSummary(("a,b",), "0", ""), id="R66"
        ),
    ],
)
def test_plan_summary_checklist(row: str, fields: str, status: str, expected: PlanSummary) -> None:
    result = JsonAgentResultReader().read(_planner(fields, status))
    assert result.is_valid, (row, result.refusals)
    assert result.plan == expected


@pytest.mark.parametrize(
    ("row", "fields"),
    [
        pytest.param("R56", '"tasks":{"app":3.0},"paths":["src/a.cs"]', id="R56-float"),
        pytest.param("R56", '"tasks":{"app":-1},"paths":["src/a.cs"]', id="R56-negative"),
        pytest.param("R57", '"tasks":{"app":{}},"paths":["src/a.cs"]', id="R57"),
        pytest.param("R60", '"tasks":{"app":0}', id="R60"),
        pytest.param("R54", '"tasks":{"app":-0},"paths":["src/a.cs"]', id="R54-plan-unreadable"),
    ],
)
def test_unreadable_planner_results(row: str, fields: str) -> None:
    result = JsonAgentResultReader().read(
        _planner(fields, "needs-clarification" if row == "R60" else "ready-for-review")
    )
    assert not result.is_valid, row
    assert result.plan is None
    assert result.refusals
    if row == "R54":
        assert result.refusals[0].code == PLAN_UNREADABLE
    if row == "R57":
        assert result.refusals[0].code == "type"


@pytest.mark.parametrize(
    ("row", "comment"),
    [
        pytest.param("R65", (FIXTURES / "valid" / "ba-complete.md").read_text(encoding="utf-8"), id="R65"),
        pytest.param("R89", None, id="R89-null"),
        pytest.param("R89", "", id="R89-empty"),
        pytest.param("R89", "not a result", id="R89-not-result"),
        pytest.param("R89", '## Planner result: ready-for-review\n\n```json\n{"a": \n```\n', id="R89-malformed-json"),
    ],
)
def test_non_planner_has_no_plan_and_reader_never_throws(row: str, comment: str | None) -> None:
    result = JsonAgentResultReader().read(comment)
    if row == "R65":
        assert result.is_valid and result.plan is None
    else:
        assert not result.is_valid
        assert result.refusals


@pytest.mark.parametrize("row", [pytest.param("R90", id="R90")])
def test_contract_errors_map_one_to_one_to_result_refusals(row: str) -> None:
    from agentic_forge.infrastructure.agent_results import read_json_result

    comment = (FIXTURES / "invalid" / "names-a-label.md").read_text(encoding="utf-8")
    raw = read_json_result(comment)
    mapped = JsonAgentResultReader().read(comment)
    assert [(error.location, error.code, error.message) for error in raw.errors] == [
        (refusal.location, refusal.code, refusal.message) for refusal in mapped.refusals
    ], row


def test_refusal_port_factories_keep_fields_and_clear_payload() -> None:
    refusal = ResultRefusal("/tasks", "plan-unreadable", "cannot read")
    result = AgentResultReading.refused((refusal,))
    assert result.refusals == (refusal,)
    assert result.payload is None
    assert not result.is_valid
