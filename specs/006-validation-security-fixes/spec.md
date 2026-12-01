# Validation Security Fixes

**Status**: Draft, for owner approval ([Constitution Principle XII](../../.specify/memory/constitution.md))

## Purpose

Specify two security changes identified while characterising the Python reference and the .NET domain path model. Each change is a deliberate deviation from the current Python behavior. Neither change may be bundled into an unrelated port. Approval requires the corresponding ADR.

## Finding 1: B-VAL-002 — scan added content that begins with `+`

**Deviation**: Yes. The proposed behavior changes the Python reference's patch-line extraction and requires explicit approval under Principle XII and ADR-0040.

### Evidence and current behavior

- [`.github/forge/claude/validate_changes.py`](../../.github/forge/claude/validate_changes.py):29-31 defines `added_lines`. It retains lines starting with `+` except lines starting with `+++`.
- A unified-diff file header such as `+++ b/src/file` must be excluded. An added source line whose content begins with a literal `+` is represented by `++...`; the same prefix test excludes that content too.
- [`.github/forge/claude/validate_changes.py`](../../.github/forge/claude/validate_changes.py):70-74 passes the extracted lines to invisible-character and credential checks. A credential on an excluded added line is therefore not scanned.
- Existing script tests are in [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py):62-107; they cover path rules, limits, and CLI behavior, but do not cover an added line whose content starts with `+`.
- The .NET port does not yet implement the validator. The current .NET domain has path rules, and [`specs/004-contracts-v1/`](../004-contracts-v1/) covers contracts; there is no .NET validator implementation in [`src/AgenticForge.Domain/`](../../src/AgenticForge.Domain/) or a validator test in [`tests/AgenticForge.UnitTest/`](../../tests/AgenticForge.UnitTest/) (**verified by repository search**).

### Risk

An agent can add credential-shaped content on a line beginning with `+` and have the patch validator omit that line from secret detection. That can allow a credential into a validated change and onward to publication.

### Proposed fix

Extract added patch content while excluding diff metadata headers, without dropping content merely because the added text itself starts with `+`. Keep diff headers out of the scanned content. The validator must run its existing invisible-character and secret checks over the complete extracted added content.

The future .NET validator, when specified and implemented, must follow the approved behavior; it does not exist in this slice.

### Acceptance tests

Each test below must fail before the fix and pass after it:

1. In [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py), verify `added_lines` retains a patch addition represented by `++...` and excludes the `+++` file header.
2. In [`.github/forge/tests/test_claude_scripts.py`](../../.github/forge/tests/test_claude_scripts.py), pass a patch containing a credential-shaped value on an added line whose content begins with `+` to `validate_changes.validate`; assert it reports a secret finding without echoing the value.

### Python parity impact

This is intentionally not parity with the current Python reference: it changes the Python validator's behavior to scan previously omitted added content. The Python implementation remains the behavioral reference until an approved change is implemented; the deviation and its rationale must be recorded in ADR-0040. No .NET validator parity claim is made because the port does not yet implement one.

## Finding 2: SPEC-003 Q-2 — trim leading whitespace for sensitive-path matching

**Deviation**: Yes. The proposed behavior changes Python sensitive-path matching and the .NET sensitive path form, and requires explicit approval under Principle XII and ADR-0041.

### Evidence and current behavior

- [`specs/003-domain-rules/spec.md`](../003-domain-rules/spec.md):168-171 records Q-2: the sensitive form does not trim, so a changed path such as ` infra/x` is not a hit for configured prefix `infra`; the spec identifies this as failing open and leaves it open for a separate fix spec and ADR.
- [`.github/forge/orchestrate.py`](../../.github/forge/orchestrate.py):160-169 lowercases and removes selected path delimiters in `norm_path` without trimming. `sensitive_hits` applies it to changed paths at line 184, then compares prefixes at lines 188-189.
- [`src/AgenticForge.Domain/Paths/RepoPath.cs`](../../src/AgenticForge.Domain/Paths/RepoPath.cs):39-58 implements `FoldOf` without trimming. [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs):118-120 currently captures the behavior by expecting ` infra/x` not to match `infra`.
- [`.github/forge/tests/test_orchestrate_parse.py`](../../.github/forge/tests/test_orchestrate_parse.py):76-78 tests sensitive hits but has no leading-whitespace path case.

### Risk

A changed path with leading whitespace can evade the sensitive-prefix check. Where sensitive paths require elevated human approval or trigger the post-Coder sensitive-path review gate, the path may pass without those controls.

### Proposed fix

Trim surrounding whitespace from each changed path before producing its sensitive form, in both the Python `norm_path` path used by `sensitive_hits` and the .NET `RepoPath.FoldOf`. Preserve the existing case folding, `./`, slash, segment-boundary, and traversal behavior. The configured sensitive-prefix normalization already removes whitespace and is unchanged.

### Acceptance tests

Each test below must fail before the fix and pass after it:

1. In [`.github/forge/tests/test_orchestrate_parse.py`](../../.github/forge/tests/test_orchestrate_parse.py), verify `sensitive_hits([" infra/x"], "infra")` returns the original path as a hit.
2. In [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs), change the leading-whitespace row in `HitRows` so `" infra/x"` is expected to match `infra`.
3. In [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs), add a `RepoPath.FoldedForm` case proving surrounding whitespace is trimmed while the existing case folding and slash normalization remain intact.

### Python parity impact

This intentionally changes the Python reference outcome for paths with surrounding whitespace, including the currently documented Q-2 leading-space case. The .NET behavior must change with it so both implementations agree on the approved rule. This security improvement is a deviation from current Python behavior and must be recorded in ADR-0041 before implementation.

## Approval and implementation boundary

This document specifies behavior only. No source, workflow, or test changes are part of this spec. The two deviations require explicit owner approval and their respective accepted ADRs before implementation.
