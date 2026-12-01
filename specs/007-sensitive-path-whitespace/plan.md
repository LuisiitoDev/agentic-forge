# Plan: trim changed paths for sensitive matching (Q-2)

**Status**: Draft, for owner approval

## Order

1. Add the regression tests in [spec 007](spec.md), Acceptance tests 1 to 3. They must fail on the current code.
2. Trim changed paths before the sensitive form in `norm_path` (Python) and `RepoPath.FoldOf` (.NET). Then the tests pass.

Both implementations change together, in the same approved deviation. Do not combine this with the B-VAL-002 change in [spec 006](../006-validation-security-fixes/plan.md), a port, or any other behavior change.

## Tests to add

- [`.github/forge/tests/test_orchestrate_parse.py`](../../.github/forge/tests/test_orchestrate_parse.py): `sensitive_hits` recognizes a changed path with leading whitespace.
- [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs): the sensitive-hit rows expect a leading-whitespace path to match.
- [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs): `RepoPath.FoldedForm` trims surrounding whitespace and keeps its existing normalization.

## Required ADR

- **ADR-0041 — Trim changed paths for sensitive matching.** Status: Proposed. Authorizes the Q-2 change in the Python reference and the .NET path model.

Do not create the ADR in this spec-only work. Implementation waits for owner approval of this spec and an accepted ADR-0041.
