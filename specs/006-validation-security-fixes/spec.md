# Validation Security Fix: scan added content that begins with `++`

**Status**: Draft, for owner approval ([Constitution Principle XII](../../.specify/memory/constitution.md))

## Purpose

Specify the B-VAL-002 secret-scan fix. It is a deliberate deviation from the Python reference. It needs owner approval and ADR-0040 before any code, and it is not bundled with any port. The sensitive-path whitespace deviation (SPEC-003 Q-2) is specified separately in [007](../007-sensitive-path-whitespace/spec.md).

## Finding: B-VAL-002 — in-hunk added lines that begin with `++` are dropped

**Deviation**: Yes. The proposed behavior changes the Python reference's patch-line extraction and requires approval under Principle XII and ADR-0040.

### Evidence and current behavior

- [`.github/forge/claude/validate_changes.py`](../../.github/forge/claude/validate_changes.py):29-31 defines `added_lines`. It keeps lines starting with `+` except lines starting with `+++`.
- In a unified diff, an added source line is written with one leading `+`. A source line whose content begins with `+` appears as `++...`, and that line is kept. A source line whose content begins with `++` appears as `+++...`, and that line is dropped although it is content, not a header.
- The only line that must be excluded is the file header `+++ b/<path>`. It appears outside a hunk: after the `--- ` line of a file and before the first `@@` line of that file.
- [`.github/forge/claude/validate_changes.py`](../../.github/forge/claude/validate_changes.py):70-74 passes the extracted lines to the invisible-character and credential checks. A credential on a dropped line is not scanned.
- [`.github/forge/tests/test_char_delivery.py`](../../.github/forge/tests/test_char_delivery.py):120-122 asserts that content beginning with one `+` is kept. No existing test covers content beginning with `++`.
- The .NET port has no validator (**verified by repository search**). Nothing here changes it.

### Risk

An agent can add credential-shaped content on a line whose text begins with `++` and have the patch validator omit that line from secret detection. That can allow a credential into a validated change and onward to publication.

### Proposed fix

Extract added content by diff state. A line is a file header only when it is outside a hunk: after a `--- ` line and before the first `@@` line of that file. Inside a hunk, every line that starts with `+` is added content, whatever follows the `+`. The validator then runs its invisible-character and secret checks over all of the added content.

### Acceptance tests

Each test must fail before the fix and pass after it:

1. In [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py): `added_lines` on a patch with the in-hunk line `+++token` returns the content `++token`, and it does not return the file header `+++ b/src/file`.
2. In [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py): `validate_changes.validate` on a patch whose in-hunk added line is `+++<credential-shaped value>` reports a secret finding, and the report does not echo the value.

### Python parity impact

This intentionally changes the Python validator to scan added content it currently omits. The Python implementation stays the behavioral reference until an approved change is implemented. The deviation and its rationale are recorded in ADR-0040. No .NET validator parity claim is made, because the port has no validator yet.

## Approval and implementation boundary

This document specifies behavior only. No source, workflow, or test change is part of this spec. The deviation needs owner approval and an accepted ADR-0040 before implementation.
