# Validation Security Fix: trim changed paths for sensitive matching (SPEC-003 Q-2)

**Status**: Draft, for owner approval ([Constitution Principle XII](../../.specify/memory/constitution.md))

## Purpose

Specify the Q-2 fix for sensitive-path matching. It is a deliberate deviation from the Python reference. It needs owner approval and ADR-0041 before any code, and it is not bundled with any port. The secret-scan deviation (B-VAL-002) is specified separately in [006](../006-validation-security-fixes/spec.md).

## Finding: Q-2 — a changed path with leading whitespace is not sensitive

**Deviation**: Yes. The proposed behavior changes Python sensitive-path matching and the .NET sensitive path form, and requires approval under Principle XII and ADR-0041.

### Evidence and current behavior

- [`specs/003-domain-rules/spec.md`](../003-domain-rules/spec.md):168-171 records Q-2: the sensitive form does not trim, so a changed path such as ` infra/x` is not a hit for the configured prefix `infra`. The spec identifies this as failing open and leaves it for a separate fix spec and ADR.
- [`.github/forge/orchestrate.py`](../../.github/forge/orchestrate.py):160-169 lowercases and removes selected path delimiters in `norm_path` without trimming. `sensitive_hits` applies it to changed paths at line 184, then compares prefixes at lines 188-189.
- [`src/AgenticForge.Domain/Paths/RepoPath.cs`](../../src/AgenticForge.Domain/Paths/RepoPath.cs):39-58 implements `FoldOf` without trimming. [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs):118-120 captures the current behavior by expecting ` infra/x` not to match `infra`.
- [`.github/forge/tests/test_orchestrate_parse.py`](../../.github/forge/tests/test_orchestrate_parse.py):76-78 tests sensitive hits but has no leading-whitespace path case.

### Risk

A changed path with leading whitespace can evade the sensitive-prefix check. Where sensitive paths need elevated human approval or trigger the post-Coder sensitive-path review gate, the path can pass without those controls.

### Proposed fix

Trim surrounding whitespace from each changed path before producing its sensitive form, in both the Python `norm_path` used by `sensitive_hits` and the .NET `RepoPath.FoldOf`. Keep the existing case folding, `./`, slash, segment-boundary and traversal behavior. The normalization of the configured sensitive prefixes already removes whitespace and is unchanged.

### Acceptance tests

Each test must fail before the fix and pass after it:

1. In [`.github/forge/tests/test_orchestrate_parse.py`](../../.github/forge/tests/test_orchestrate_parse.py): `sensitive_hits([" infra/x"], "infra")` returns the original path as a hit.
2. In [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs): change the leading-whitespace row in `HitRows` so that `" infra/x"` is expected to match `infra`.
3. In [`tests/AgenticForge.UnitTest/PathRulesTests.cs`](../../tests/AgenticForge.UnitTest/PathRulesTests.cs): add a `RepoPath.FoldedForm` case showing that surrounding whitespace is trimmed while the existing case folding and slash normalization stay intact.

### Python parity impact

This intentionally changes the Python reference outcome for paths with surrounding whitespace, including the documented Q-2 case. The .NET behavior changes with it, so both implementations agree on the approved rule. The deviation is recorded in ADR-0041 before implementation.

## Approval and implementation boundary

This document specifies behavior only. No source, workflow, or test change is part of this spec. The deviation needs owner approval and an accepted ADR-0041 before implementation.
