"""JSON result reader port tests, including checklist coverage and translated C# cases."""

import json
from pathlib import Path

import pytest

from agentic_forge.infrastructure.agent_results import JsonAgentResultReader, read_json_result

ROOT = Path(__file__).resolve().parents[4]
FIXTURES = ROOT / "tests" / "AgenticForge.IntegrationTest" / "Fixtures" / "result-comments"


def _comment(block: str, heading: str = "## Coder result: ready-for-review", body: str = "") -> str:
    return f"{heading}\n\n```json\n{block}\n```\n{body}"


@pytest.mark.parametrize("folder", ["valid", "invalid"])
def test_translated_fixture_cases(folder: str) -> None:
    for fixture in sorted((FIXTURES / folder).glob("*.md")):
        comment = fixture.read_text(encoding="utf-8")
        result = read_json_result(comment)
        assert result.is_valid is (folder == "valid"), fixture.name
        if folder == "invalid":
            assert result.payload is None
            assert result.errors
        else:
            lines = comment.splitlines()
            heading = lines[0].split()
            opening = next(index for index, line in enumerate(lines) if line == "```json")
            closing = next(index for index in range(opening + 1, len(lines)) if lines[index] == "```")
            block = json.loads("\n".join(lines[opening + 1 : closing]))
            body = "\n".join(lines[closing + 1 :]).strip()
            expected = {"schema": "agentic-forge/agent-result/1", "agent": heading[1].lower(), "body": body, **block}
            assert json.loads(result.payload or "") == expected


@pytest.mark.parametrize(
    ("row", "comment", "code"),
    [
        pytest.param("R1", "```json\n{}\n```\n", "no-heading", id="R1"),
        pytest.param(
            "R2",
            _comment('{"contractVersion":"1.0","status":"blocked"}', "## coder result: blocked"),
            "no-heading",
            id="R2",
        ),
        pytest.param(
            "R3",
            _comment('{"contractVersion":"1.0","status":"Blocked"}', "## Coder result: Blocked"),
            "no-heading",
            id="R3",
        ),
        pytest.param(
            "R6",
            "## Coder result: ready-for-review\n```JSON\n{}\n```",
            "no-json-fence",
            id="R6",
        ),
        pytest.param("R5", "## Coder result: ready-for-review\n~~~json\n{}\n~~~", "no-json-fence", id="R5"),
        pytest.param(
            "R8",
            "## Coder result: ready-for-review\n```json x\n{}\n```",
            "no-json-fence",
            id="R8",
        ),
        pytest.param("R9", "## Coder result: ready-for-review\n\n```text\n{}\n```", "no-json-fence", id="R9"),
        pytest.param(
            "R10",
            _comment('{"contractVersion":"1.0","status":"ready-for-review"}') + "\n```json\n{}\n```",
            "multiple-json-fences",
            id="R10",
        ),
        pytest.param("R11", "## Coder result: ready-for-review\n\n```json\n{}\n", "unclosed-fence", id="R11"),
        pytest.param("R12", "## Coder result: ready-for-review\n\n````json\n{}\n````", "unclosed-fence", id="R12"),
        pytest.param(
            "R14", "## Coder result: ready-for-review\n\n````md\n```json\n{}\n```\n````", "unclosed-fence", id="R14"
        ),
        pytest.param("R16", _comment(""), "invalid-json", id="R16"),
        pytest.param("R23", _comment('{"contractVersion":'), "invalid-json", id="R23"),
        pytest.param("R25", _comment("[1]"), "invalid-json", id="R25"),
        pytest.param("R26", _comment('{"status":"ready-for-review","status":"blocked"}'), "invalid-json", id="R26"),
        pytest.param(
            "R27",
            _comment('{"contractVersion":"1.0","status":"ready-for-review","status":"ready-for-review"}'),
            "invalid-json",
            id="R27",
        ),
        pytest.param(
            "R28",
            _comment('{"contractVersion":"1.0","status":"ready-for-review","agent":"coder"}'),
            "engine-field",
            id="R28",
        ),
        pytest.param(
            "R29",
            _comment('{"contractVersion":"1.0","status":"ready-for-review","Body":"x"}'),
            "additionalProperties",
            id="R29",
        ),
        pytest.param(
            "R35",
            _comment('{"contractVersion":"1.0","status":"ready-for-review"}', "## Coder result: blocked"),
            "status-mismatch",
            id="R35",
        ),
        pytest.param(
            "R86",
            _comment('{"contractVersion":"1.0","status":"ready-for-review","x":' + "[" * 64 + "0" + "]" * 64 + "}"),
            "invalid-json",
            id="R86",
        ),
        pytest.param("R88", "", "empty-comment", id="R88-empty"),
        pytest.param("R88", None, "empty-comment", id="R88-null"),
        pytest.param(
            "R92",
            "## Coder result: ready-for-review\n\n```yaml\nstatus: ready-for-review\n```",
            "no-json-fence",
            id="R92",
        ),
    ],
)
def test_json_reader_refusal_checklist(row: str, comment: str | None, code: str) -> None:
    result = read_json_result(comment)
    assert not result.is_valid
    assert any(error.code == code for error in result.errors), row
    assert result.payload is None


@pytest.mark.parametrize(
    ("row", "block", "heading", "expected_agent", "expected_status", "expected_body"),
    [
        pytest.param(
            "R4",
            '{"contractVersion":"1.0","status":"ready-for-review","type":"feature","plan_dir":".forge/requests/1/","tasks":{"app":0},"paths":["a"]}',
            "## Planner result: ready-for-review",
            "planner",
            "ready-for-review",
            "",
            id="R4",
        ),
        pytest.param(
            "R15",
            '{"contractVersion":"1.0","status":"complete"}',
            "## BA result: complete\nignored intro",
            "ba",
            "complete",
            "after",
            id="R15",
        ),
        pytest.param(
            "R17",
            '{"contractVersion":"1.0","status":"complete"}',
            "## BA result: complete",
            "ba",
            "complete",
            "text",
            id="R17",
        ),
        pytest.param(
            "R22",
            '{"contractVersion":"1.0","status":"ready-for-review"}',
            "## Coder result: ready-for-review",
            "coder",
            "ready-for-review",
            "Plan commit: abc",
            id="R22",
        ),
        pytest.param(
            "R41",
            '{"contractVersion":"1.0","status":"blocked"}',
            "## Coder result: blocked",
            "coder",
            "blocked",
            "",
            id="R41",
        ),
        pytest.param(
            "R42",
            '{"contractVersion":"1.0","status":"complete"}',
            "## BA result: complete",
            "ba",
            "complete",
            "",
            id="R42",
        ),
    ],
)
def test_json_reader_acceptance_checklist(
    row: str, block: str, heading: str, expected_agent: str, expected_status: str, expected_body: str
) -> None:
    result = read_json_result(_comment(block, heading, expected_body))
    assert result.is_valid, (row, result.errors)
    assert result.agent == expected_agent
    assert result.status == expected_status
    payload = json.loads(result.payload or "")
    assert payload["body"] == expected_body


@pytest.mark.parametrize(
    ("row", "block"),
    [
        pytest.param("R24", '{"contractVersion":"1.0","status":"ready-for-review","x":NaN}', id="R24"),
        pytest.param("R24", '{"contractVersion":"1.0","status":"ready-for-review","x":Infinity}', id="R24-infinity"),
        pytest.param(
            "R24", '{"contractVersion":"1.0","status":"ready-for-review","x":-Infinity}', id="R24-negative-infinity"
        ),
        pytest.param("R87", '{"contractVersion":"1.0","status":"ready-for-review","x":"\\ud800"}', id="R87"),
        pytest.param(
            "R87", '{"contractVersion":"1.0","status":"ready-for-review","x":"\\udc00"}', id="R87-low-surrogate"
        ),
    ],
)
def test_dotnet_json_parser_compatibility_refusals(row: str, block: str) -> None:
    result = read_json_result(_comment(block))
    assert not result.is_valid, row
    assert result.errors[0].code == "invalid-json"


def test_crlf_comment_and_dotnet_body_trim() -> None:
    source = (FIXTURES / "valid" / "coder-ready.md").read_text(encoding="utf-8")
    result = read_json_result(source.replace("\n", "\r\n"))
    assert result.is_valid
    body = read_json_result(
        _comment('{"contractVersion":"1.0","status":"complete"}', "## BA result: complete", "\x1ctext\x1f")
    )
    assert json.loads(body.payload or "")["body"] == "\x1ctext\x1f"


@pytest.mark.parametrize("row", [pytest.param("R7", id="R7")])
def test_fence_trailing_whitespace_and_duplicate_names_are_decoded(row: str) -> None:
    spaced = '## BA result: complete\n```json  \n{"contractVersion":"1.0","status":"complete"}\n```  \n'
    assert read_json_result(spaced).is_valid, row
    duplicate = read_json_result(
        _comment('{"contractVersion":"1.0","status":"ready-for-review","sta\\u0074us":"ready-for-review"}')
    )
    assert duplicate.errors[0].code == "invalid-json"  # R27


def test_parser_rejects_trailing_comma_bom_and_comments() -> None:
    for block in (
        '{"contractVersion":"1.0","status":"ready-for-review",}',
        '\ufeff{"contractVersion":"1.0","status":"ready-for-review"}',
        '{/*x*/"contractVersion":"1.0","status":"ready-for-review"}',
    ):
        assert read_json_result(_comment(block)).errors[0].code == "invalid-json"


def test_comments_and_surrogate_keys_are_refused() -> None:
    assert (
        read_json_result(_comment('{"contractVersion":"1.0","status":"ready-for-review","x":"\\ud800"}')).errors[0].code
        == "invalid-json"
    )


def test_reader_never_throws_for_malformed_input() -> None:
    for comment in (None, "", "not a result", '## Planner result: ready-for-review\n\n```json\n{"a": \n```\n'):
        assert not JsonAgentResultReader().read(comment).is_valid


@pytest.mark.parametrize("row", [pytest.param("R91", id="R91")])
def test_payload_uses_engine_fields_then_original_block_key_order(row: str) -> None:
    comment = _comment(
        '{"contractVersion":"1.0","status":"complete","tasks_done":[],"build":"passed"}', "## BA result: complete"
    )
    result = read_json_result(comment)
    assert result.is_valid, row
    assert list(json.loads(result.payload or "")) == [
        "schema",
        "agent",
        "body",
        "contractVersion",
        "status",
        "tasks_done",
        "build",
    ]


@pytest.mark.parametrize(
    ("containers", "accepted"),
    [pytest.param(64, True, id="depth-64-containers"), pytest.param(65, False, id="depth-65-containers")],
)
def test_the_depth_limit_counts_containers_only(containers: int, accepted: bool) -> None:
    """System.Text.Json MaxDepth 64: 64 nested containers holding a scalar parse; 65 do not."""
    from agentic_forge.infrastructure.agent_results.json_result_reader import _parse_json

    text = "[" * containers + "0" + "]" * containers
    if accepted:
        assert _parse_json(text) is not None
    else:
        with pytest.raises(ValueError):
            _parse_json(text)
