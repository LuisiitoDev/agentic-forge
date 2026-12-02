# ADR-0048: The Reviewer is bound to the plan commit by descent, not by equality

**Status:** Proposed (owner decision of 2026-12-01 recorded; needs owner acceptance). Nothing here has run on GitHub.

**Related:** [ADR-0047](0047-json-result-protocol.md) (decision 7), [ADR-0046](0046-cut-over-strategy-and-json-result-protocol.md),
[ADR-0030](0030-the-approved-plan-is-the-scope.md), [ADR-0011](0011-approval-by-write-access.md),
[ADR-0012](0012-approval-policy.md), [ADR-0035](0035-layered-dotnet-app.md),
[AGENTS.md](../../AGENTS.md) section 4 (invariants 3, 4, 6).

## Context

[ADR-0047](0047-json-result-protocol.md) decision 7 binds approval to the plan commit: the engine writes
`Plan commit: <40 hex characters>` under the heading of the Planner result, and the head of the plan pull request must
equal that commit when `ready-for-dev` is honoured, "and again before the Reviewer".

The second half cannot work as written. The Coder's delivery pushes its commits to the plan branch, so by the time the
Reviewer starts, the head has moved past the plan commit. Strict equality would refuse every real review. Dropping the
check would leave a gap: the approved plan (the scope, [ADR-0030](0030-the-approved-plan-is-the-scope.md)) could be
swapped between approval and review.

## Decision

1. **The Reviewer is bound to the plan commit, like the Coder.** Before the Reviewer starts, the head of the plan pull
   request must be the plan commit named by the `Plan commit:` line of the approved Planner result (read only from a
   comment authored by the engine's bot, as in ADR-0047 decision 7), or a descendant of it reached only through
   commits made by the engine's own identity: author and committer `forge-agent@users.noreply.github.com`, the identity
   `deliver.py` commits as.
2. **Fail closed.** The review is blocked, and nothing is reviewed, when any of these holds: a commit after the plan
   commit has another author or committer; the head does not contain the plan commit; the relation cannot be read
   (API error, missing commit, truncated or unreadable history). Invariant 6.
3. **Approval keeps strict equality.** `ready-for-dev` is honoured only when the head equals the plan commit, because
   approval happens before any Coder commit.
4. **Older plans.** A Planner result posted before the `Plan commit:` line existed has no line and is read as before
   (no binding).
5. **Scope of the change.** This clarifies the Reviewer half of ADR-0047 decision 7. It applies in the layered use case,
   not in the legacy orchestrator ([ADR-0035](0035-layered-dotnet-app.md) decision 3).

## Consequences

- A new Application port, `IPlanBranchHistory`, answers the descent relation (is the head the plan commit, or a
  descendant of it through engine-identity commits only). Application defines the port; Infrastructure holds the
  adapter.
- A `gh` adapter implements it through the compare API between the plan commit and the head, reading each commit's
  author and committer emails. The endpoint, its limit on the number of commits and the shape of the answer are
  **To verify**.
- **The identity check narrows the gap, it does not close it.** Author and committer emails are text in a commit, and
  anyone who can push to the plan branch can forge `forge-agent@users.noreply.github.com`. The check catches a person
  pushing under their own identity, not a person impersonating the engine. The real closure is that only the engine's
  token can push to the plan branch (for example branch protection or a ruleset on it). That this is configurable and
  holds is **To verify**; this ADR does not claim it.
- A person who legitimately pushes to the plan branch after the plan commit blocks the review. That is handled by a
  re-plan, as for any change to the approved plan.

## Alternatives

- **Strict equality before the Reviewer** (ADR-0047 as written). Rejected: it refuses every real review, because the
  Coder's commits move the head.
- **No binding before the Reviewer.** Rejected: the approved plan can be swapped between approval and review, and the
  review would run on content nobody approved.
- **Bind to a tree hash.** Rejected: the tree changes with the Coder's own work, so it cannot name what was approved
  without also naming which changes are expected. Descent over a commit identity answers the question that matters
  (did anyone other than the engine add commits).

## To verify

1. That the compare API returns every commit between the plan commit and the head, with author and committer emails,
   and how it behaves past its commit limit (the adapter must fail closed there).
2. That `deliver.py` sets both author and committer to `forge-agent@users.noreply.github.com` in every commit it makes,
   and that GitHub does not rewrite either on push.
3. That only the engine's token can push to the plan branch on the targets (branch protection or a ruleset).
