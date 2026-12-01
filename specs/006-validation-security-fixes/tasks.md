# Tasks: B-VAL-002 secret-scan fix

**Status**: Draft, for owner approval

## Regression tests to add after approval

- [ ] Add a [`test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py) test: `added_lines` keeps an in-hunk `+++token` line and excludes the `+++ b/` file header.
- [ ] Add a [`test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py) test: the validator reports a credential on an in-hunk `+++` added line, without echoing the value.
