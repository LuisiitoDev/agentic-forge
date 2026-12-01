# Tasks: Validation Security Fixes

**Status**: Draft, for owner approval

## Regression tests to add after approval

- [ ] Add a [`test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py) test proving `added_lines` keeps content beginning with a literal `+` and excludes a `+++` file header.
- [ ] Add a [`test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py) test proving validation detects a credential on a literal-plus added line without echoing the credential.
- [ ] Add a [`test_orchestrate_parse.py`](../../.github/forge/tests/test_orchestrate_parse.py) test proving a changed path with leading whitespace matches a configured sensitive prefix.
- [ ] Update/add a [`PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs) sensitive-hit test proving a leading-whitespace path matches the configured sensitive prefix.
- [ ] Add a [`PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs) path-form test proving `RepoPath.FoldedForm` trims surrounding whitespace and keeps its other normalization rules.
