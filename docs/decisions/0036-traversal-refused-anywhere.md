# ADR-0036: Refuse `..` anywhere in a repository path in the orchestrator's rules

**Status:** Accepted (owner, 2026-12-01). Named difference from the Python reference (D-001 in the migration spec).

**Related:** [spec.md](../../specs/003-domain-rules/spec.md) (D-001, DR-021, DR-022, DR-023, Q-7),
[ADR-0030](0030-the-approved-plan-is-the-scope.md) (the approved plan is the scope),
[ADR-0035](0035-layered-dotnet-app.md) (layered .NET application).

## Context

The orchestrator's path rules are the scope check (`scope_violations_of`) and the sensitive-path check (`sensitive_hits`,
`unapproved_sensitive`) in `.github/forge/orchestrate.py`. Both treat `..` as unsafe only as a whole path segment: the
check tests `"/../" in f"/{n}/"` (`orchestrate.py:185`, `202-203`, `227`). A name that contains `..` but is not a segment,
such as `file..txt`, is therefore accepted by the scope check and is not a sensitive hit.

The validator, which runs before anything is published, is stricter. It refuses any path containing `..`
(`.github/forge/claude/validate_changes.py:44`). The two checks can disagree: a path the scope check accepts can still be
refused at publication.

The constitution (Principle XII) requires that any intended difference from the Python be its own specification and ADR,
approved explicitly. This ADR is that record.

## Decision

1. The Domain's path rule refuses a path that contains `..` anywhere, not only as a segment.
2. For the scope check (DR-023), such a path is a violation.
3. For sensitive matching (DR-022), such a path is a sensitive hit. The owner confirmed this extension (spec Q-7). It is
   the fail-closed side: the Python's own comment says a `..` path "could point outside the prefix it appears to be
   under" (`orchestrate.py:173-174`).
4. Every other path rule keeps the Python behaviour (parity), as DR-020 to DR-025 state.

Example: `file..txt` is accepted by `scope_violations_of` today and is refused by the Domain. Under sensitive matching it
is a hit, where the Python gives no hit.

## Consequences

- A plan that declares, or a Coder change that touches, a name containing `..` will fail the scope check. Such names are
  rare in practice, and the failure is safe: the request is blocked with the file listed.
- When sensitive paths are configured, such a name also requires an admin or maintain approver (DR-016). This is stricter
  than today.
- The orchestrator and the validator agree on `..`. Scope and publication refuse the same names.
- The Python is unchanged. The difference exists only in the .NET Domain. Until a cut-over, the two readers can disagree
  on `file..txt`. The parity tests record this as a named difference (`DeviationTests`), not as a pass.

## Alternatives

- **Keep the segment rule.** Parity, but scope and publication disagree on names such as `file..txt`, and sensitive
  matching would not require an approver for them. Rejected: it fails open on an approval control.
- **Apply the rule to scope only.** Smaller, but sensitive matching would then accept a `..` name the scope check refuses,
  which is not a consistent path rule.
- **Change the Python first.** Out of scope for this migration. The Python stays the running implementation (ADR-0035).

## To verify

1. That no existing target repository relies on a `..` name inside an approved path. Not checked; no data is available in
   this repository.
2. That the Python parity tests, when they run against the Domain's expected outcomes, list D-001 as the single named
   difference.
3. That the Python's `..` checks at `orchestrate.py:185`, `202-203` and `227` are the only segment-level traversal checks
   that must change in a later port.
