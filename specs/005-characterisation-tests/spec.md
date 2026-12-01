# Feature Specification: Characterisation Tests for the Python Engine (SPEC-005)

**Feature**: `005-characterisation-tests` | **Date**: 2026-12-01 | **Reference**: commit `470a3f9`
**Input**: Owner decision 2026-12-01: write characterisation tests for all GAP and partial rows of
`specs/001-behavioural-baseline/baseline/40-register.md` (SPEC-001 output).

## Goal

Pin what the Python engine does at commit `470a3f9` with tests that run it, so that the planned C# port
(Principle XII) can be proven against the same behaviour. A characterisation test records observed behaviour,
not intended behaviour. Where the observed behaviour looks like a defect, the test still records it and its
docstring says `BUG?`.

## Scope

- The 122 register rows with status `GAP` (106) or `partial` (16), listed by id in [tasks.md](tasks.md).
- Each test name carries its register id in lower case (for example `test_b_orch_041_...`).
- Rows whose register test cell is marked `not-verified-here` are not covered (six rows; see tasks.md, section
  "Not covered"). This is the only exclusion.

## Non-goals

- No code change: no edit to any engine script, workflow, test helper or existing test module.
- No register change: `40-register.md` and the component files stay as they are.
- No test of the uncommitted C# apps, and no test that needs GitHub, a network or a model (Principle XIII).
- No fix of any behaviour the tests expose.

## Acceptance

- The new modules pass with `python3 .github/forge/tests/run.py`, alongside the existing tests.
- Every covered id appears in the name or docstring of at least one new test.
- Each behaviour a test asserts is observed by running the reference Python, not read from the register.

## Owner decisions on findings (2026-12-01)

- **Secret scan bypass, B-VAL-002 ([validate_changes.py:31](../../.github/forge/claude/validate_changes.py#L31)).** An added
  line whose content starts with `++` is dropped before the credential scan. **Decision: parity** for now. The fix is a
  deliberate security change and needs its own fix spec and ADR. That spec is not yet written. This is an open security
  finding until then.
