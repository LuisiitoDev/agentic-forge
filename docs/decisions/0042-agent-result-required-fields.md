# ADR-0042: AgentResult v1 requires only the fields the decision names

**Status:** Accepted (owner decision D1, 2026-12-01). Changes the strict field set proposed in
[SPEC-004](../../specs/004-contracts-v1/plan.md). Tracked as ME-24. Nothing here has run on GitHub.

**Related:** [SPEC-004 plan](../../specs/004-contracts-v1/plan.md) (decisions D1 to D4),
[ADR-0037](0037-contracts-in-domain.md) (contracts in Domain), constitution Principle X.

## Context

The Python reader treats an absent field as empty (`""`, `[]`, `0`). A result without `blocking`, `build` or `type` is
accepted today. The agent specs say "use exactly this shape", so the first contract draft required every template field
in every status. Principle X says baseline results **must keep being accepted** until a versioned replacement is approved.
A strict contract would refuse results the Python accepts, so it would be a breaking change for the running engine.

## Decision

1. AgentResult v1 requires the envelope (`schema`, `contractVersion`, `agent`, `status`, `body`).
2. `status` is required in every status. A planner also requires `paths` (non-empty when `ready-for-review`, decision D5)
   and `tasks` with `tasks.app`.
3. Every other template field (`type`, `plan_dir`, the coder's `tasks_done`, `tasks_not_done`, `build`, `tests`, and the
   reviewer's `verdict`, `build`, `tests`, `blocking`, `advisory`) may be absent. When present, its type and value are checked.
4. Cross-field rules from the agent specs (for example, a coder with a failed build must be `blocked`) are not enforced
   by the contract. They stay advice, decision D4.

## Consequences

- A result the Python accepts is accepted by the contract, as Principle X requires.
- A consumer that needs a field the contract no longer requires must check it itself. The adapter, and the Application
  that reads the result, own that check.
- Unknown keys (D2) are not changed by this ADR. They need their own decision, because the contract currently refuses
  keys that would name labels or destinations (Principle II).

## Alternatives

- **Strict: every template field required in every status.** Refuses results the Python accepts, so it breaks baseline
  acceptance. Rejected.
- **Lenient only on the coder and reviewer counts.** Smaller change, but it leaves the planner's `type` and `plan_dir`
  inconsistent with the other roles. Not chosen.

## To verify

1. That no agent result in the baseline depends on the contract refusing a missing field. Checked against the golden
   cases in `specs/004-contracts-v1/plan.md`, not against the GitHub run history.
