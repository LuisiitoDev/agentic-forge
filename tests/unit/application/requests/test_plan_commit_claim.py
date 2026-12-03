"""Direct PlanCommitClaim edge cases from Requests/PlanCommitClaim.cs:36-60."""

from collections.abc import Callable

import pytest

from agentic_forge.application.requests.plan_commit_claim import ABSENT, PlanCommitClaim, matches, read

SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.mark.parametrize("body", ["", "heading", "heading\n", "heading\n \t\n"])
def test_absent_claim_for_empty_or_no_nonblank_body_line(body: str) -> None:
    assert read(body) is ABSENT


def test_heading_line_is_never_read_as_claim() -> None:
    assert read(f"Plan commit: {SHA}\nbody") is ABSENT


def test_skips_blank_lines_and_reads_first_nonblank_line() -> None:
    claim = read(f"heading\n \t\nPlan commit: {SHA}\nPlan commit: {'f' * 40}")
    assert claim == PlanCommitClaim(True, SHA)
    assert not claim.is_malformed


def test_crlf_is_read_like_lf() -> None:
    assert read(f"heading\r\n\r\nPlan commit: {SHA}\r\n") == PlanCommitClaim(True, SHA)


@pytest.mark.parametrize("line", [f" Plan commit: {SHA}", f"PLAN COMMIT: {SHA}", f"plan commit: {SHA}"])
def test_prefix_leading_space_or_other_case_is_absent(line: str) -> None:
    assert read(f"heading\n{line}") is ABSENT


def test_nonclaim_first_line_stops_scan() -> None:
    assert read(f"heading\nbody\nPlan commit: {SHA}") is ABSENT


@pytest.mark.parametrize(
    "line",
    [
        "Plan commit: 0123456789abcdef",
        "Plan commit: zzzz456789abcdef0123456789abcdef01234567",
        f"Plan commit:  {SHA}",
        f"Plan commit: {SHA} and more",
        "Plan commit:",
        f"Plan commit: {'a' * 39}",
        f"Plan commit: {'a' * 41}",
        f"Plan commit:\t{SHA}",
        f"Plan commit: {SHA} ",
    ],
)
def test_malformed_claim_shapes_are_present_without_sha(line: str) -> None:
    claim = read(f"heading\n{line}")
    assert claim.is_present and claim.sha is None and claim.is_malformed


def test_valid_claim_keeps_sha_case_and_matches_case_insensitively() -> None:
    upper = SHA.upper()
    claim = read(f"heading\nPlan commit: {upper}")
    assert claim.sha == upper
    assert matches(claim, SHA)


@pytest.mark.parametrize("claim", [ABSENT, PlanCommitClaim(True, None)])
def test_missing_or_malformed_claim_never_matches(claim: PlanCommitClaim) -> None:
    assert not matches(claim, SHA)


def test_valid_claim_does_not_match_empty_head() -> None:
    assert not matches(read(f"heading\nPlan commit: {SHA}"), "")


def _echeck(check: Callable[[], bool]) -> None:
    assert check()


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(lambda: read(f"Plan commit: {SHA}\nnot a claim").is_present is False, id="E141"),
        pytest.param(lambda: read(f"heading\n \t\nPlan commit: {SHA}").sha == SHA, id="E142"),
        pytest.param(lambda: read(f"heading\r\n\r\nPlan commit: {SHA}\r\n").sha == SHA, id="E143"),
        pytest.param(lambda: read(f"heading\nbody\nPlan commit: {SHA}") is ABSENT, id="E144"),
        pytest.param(lambda: read(f"heading\n Plan commit: {SHA}") is ABSENT, id="E145"),
        pytest.param(
            lambda: all(read(f"heading\n{line} {SHA}") is ABSENT for line in ("PLAN COMMIT:", "plan commit:")),
            id="E146",
        ),
        pytest.param(lambda: read("") is ABSENT and read("heading\n \t") is ABSENT, id="E147"),
        pytest.param(
            lambda: read(f"heading\nPlan commit: {SHA.upper()}") == PlanCommitClaim(True, SHA.upper()), id="E148"
        ),
        pytest.param(lambda: read("heading\nPlan commit: invalid").is_malformed, id="E149"),
        pytest.param(
            lambda: all(
                read(f"heading\n{line}").is_malformed
                for line in (
                    "Plan commit: 0123456789abcdef",
                    "Plan commit: zzzz456789abcdef0123456789abcdef01234567",
                    f"Plan commit:  {SHA}",
                    f"Plan commit: {SHA} more",
                    "Plan commit:",
                )
            ),
            id="E150",
        ),
        pytest.param(
            lambda: all(
                read(f"heading\n{line}").is_malformed
                for line in (
                    f"Plan commit: {'a' * 39}",
                    f"Plan commit: {'a' * 41}",
                    f"Plan commit:\t{SHA}",
                    f"Plan commit: {SHA} ",
                )
            ),
            id="E151",
        ),
        pytest.param(lambda: read(f"heading\nPlan commit: {SHA}\nPlan commit: {'f' * 40}").sha == SHA, id="E152"),
        pytest.param(lambda: not ABSENT.is_present and ABSENT.sha is None and not ABSENT.is_malformed, id="E153"),
        pytest.param(
            lambda: (
                not matches(PlanCommitClaim(True, None), SHA)
                and matches(read(f"heading\nPlan commit: {SHA.upper()}"), SHA)
            ),
            id="E154",
        ),
        pytest.param(lambda: not matches(read(f"heading\nPlan commit: {SHA}"), ""), id="E155"),
        pytest.param(
            lambda: read(f"## Planner result: ready-for-review\n\nPlan commit: {SHA}\n\n```json\n{{}}\n```").sha == SHA,
            id="E156",
        ),
    ],
)
def test_checklist_e141_e156(check: Callable[[], bool]) -> None:
    _echeck(check)


def test_every_trailing_carriage_return_is_trimmed() -> None:
    """PlanCommitClaim.cs:41 uses TrimEnd('\\r'), which removes every trailing CR, not only one."""
    sha = "0123456789abcdef0123456789abcdef01234567"
    claim = read(f"## Planner result: ready-for-review\nPlan commit: {sha}\r\r\n")
    assert claim.is_present
    assert claim.sha == sha
