# Plan: B-VAL-002 secret-scan fix

**Status**: Draft, for owner approval

## Order

1. Add the two regression tests in [spec 006](spec.md), Acceptance tests 1 and 2. Both must fail on the current code.
2. Change `added_lines` in [`validate_changes.py`](../../.github/forge/claude/validate_changes.py) to extract added content by diff state: a `+++` line is a file header only outside a hunk. Then both tests pass.

This is a single deviation. Do not combine it with the sensitive-path change in [spec 007](../007-sensitive-path-whitespace/plan.md), a port, or any other behavior change.

## Tests to add

- [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py): `added_lines` keeps an in-hunk `+++token` line and excludes the `+++ b/` file header.
- [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py): the validator reports a credential on an in-hunk `+++` added line, without echoing the value.

## Required ADR

- **ADR-0040 — Scan all in-hunk added content in validation.** Status: Proposed. Authorizes the B-VAL-002 deviation and defines the header rule: a `+++` line is a header only outside a hunk.

Do not create the ADR in this spec-only work. Implementation waits for owner approval of this spec and an accepted ADR-0040.
