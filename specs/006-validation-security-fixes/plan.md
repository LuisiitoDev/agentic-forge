# Plan: Validation Security Fixes

**Status**: Draft, for owner approval

## Order

1. **B-VAL-002 added-line extraction**: first add the validator regression tests, then update Python patch extraction to scan all added content while omitting diff metadata. Do not include a .NET validator port in this work; none exists yet. Its eventual behavior must follow the accepted specification and ADR.
2. **Sensitive-path whitespace**: add Python and .NET path regression tests, then trim changed paths before sensitive-form matching in both implementations. Keep the existing scope form and configured-prefix normalization unchanged.

Both changes are independently reviewable deviations. Do not combine either with another port or behavior change.

## Tests to add

- [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py): `added_lines` retains a `++` added-content line while excluding a `+++` file header.
- [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py): validator reports a credential on an added content line beginning with `+`, without echoing the value.
- [`.github/forge/tests/test_orchestrate_parse.py`](../../.github/forge/tests/test_orchestrate_parse.py): sensitive matching recognizes a changed path with leading whitespace.
- [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs): sensitive hit rows expect a leading-whitespace path to match.
- [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs): `RepoPath.FoldedForm` trims surrounding whitespace and preserves the existing normalization behavior.

## Required ADRs

- **ADR-0040 — Scan all added patch content in validation. Status: Proposed.** Authorizes the B-VAL-002 deviation from current Python behavior and defines the approved exclusion of diff metadata while scanning literal-plus content.
- **ADR-0041 — Trim changed paths for sensitive matching. Status: Proposed.** Authorizes changing the Python reference and .NET path model for Q-2, including the leading-whitespace fail-open case.

Create neither ADR in this spec-only work. Implementation must wait until the owner approves this spec and both ADRs are accepted.
