# Tasks: trim changed paths for sensitive matching (Q-2)

**Status**: Draft, for owner approval

## Regression tests to add after approval

- [ ] Add a [`test_orchestrate_parse.py`](../../.github/forge/tests/test_orchestrate_parse.py) test: a changed path with leading whitespace matches a configured sensitive prefix.
- [ ] Update the leading-whitespace row in [`PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs) `HitRows`: `" infra/x"` is expected to match `infra`.
- [ ] Add a [`PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs) path-form case: `RepoPath.FoldedForm` trims surrounding whitespace and keeps its other normalization rules.
