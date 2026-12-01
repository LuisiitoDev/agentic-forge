# ADR-0043: A count that is not a plain integer is refused, not read as 0

**Status:** Accepted for refusal R1 of [SPEC-008](../../specs/008-yaml-adapter-refusals/spec.md) (owner decision, 2026-12-01).
The owner resolved the Principle X question as a versioned change (see Consequences). R2 to R4 of SPEC-008 are not decided
here and are added to this ADR before their implementation. Nothing here has run on GitHub.

**Related:** [SPEC-008](../../specs/008-yaml-adapter-refusals/spec.md) (refusal R1, owner decision D6),
[ADR-0042](0042-agent-result-required-fields.md) (the contract's required fields),
[ADR-0036](0036-traversal-refused-anywhere.md) (the same form of named deviation from the Python),
constitution Principles IV, X and XII.

## Context

The Python reader turns any count it cannot read into `0`. `as_count` returns the integer only for `[0-9]+` and `0` for
everything else, including `"3"`, `3 `, `x1`, `-1` and an empty value (`orchestrate.py:151`, B-YAML-028). `yaml_nested`
keeps the quotes and the trailing spaces (`orchestrate.py:90`, B-YAML-017).

The counts that matter are `tasks.app` and `tasks.infra`, read at `orchestrate.py:524` and `:526`. A plan whose
`infra` count reads as 0 is not refused by the infrastructure rule (DR-018, `orchestrate.py:524-530`), so it can be
approved and its Coder dispatched. The same reading keeps the model tier at its lowest. The Domain has the same reading today:
`TaskCount.IsPositive` (`src/AgenticForge.Domain/Approval/TaskCount.cs`) accepts only digit strings, so `infra: 1   `
is not positive and `InfrastructureTasksRule` does not refuse it.

Invariant 6 (fail closed) and Principle IV require that a result the engine cannot read is not published. A count read
as 0 is a result the engine has misread, not one it could not read.

## Decision

R1. A count read from an agent result (`tasks.app`, `tasks.infra`, and the reviewer's `blocking` and `advisory`) that is
not matched by `[0-9]+` is refused with `count-not-integer`. The refusal is raised before the Application sees the
result. The request is then treated as unreadable: it is blocked with the reason, and nothing is published.

The accepted set is exactly the set the Python already reads as a number, `[0-9]+`. Leading zeros stay accepted, and
`0` stays accepted. The refusal therefore covers only the inputs that the Python reads as 0 today: quoted, spaced,
signed, non-digit and empty counts.

The refusal is made in the Infrastructure adapter. This ADR does not change the Domain: `TaskCount` still reads non-digit
text as zero, and it is safe only because the adapter refuses such text before the Domain receives it.

## Consequences

- A result with `tasks: {infra: "1"}`, `infra: 1 ` or `infra: x` is refused. The Python approves the same plan with
  `infra` read as 0. The change is a deliberate deviation and is listed for parity, as SPEC-008 requires.
- The approval path fails closed on an infrastructure count it cannot read. Nothing is dispatched on the unreadable count.
- Results whose counts are plain integers behave as before. The change is observable only on the refused inputs.
- **Principle X, resolved as a versioned change.** Principle X says contracts in use today are the v1 baseline and MUST
  keep being accepted until a versioned replacement is approved. R1 refuses baseline results that the Python accepts.
  The owner chose to record R1 as that versioned change for the count fields. The constitution is not amended by this
  ADR. A follow-up must record the change in Principle X or in a new result version before R1 is implemented.

## Alternatives

- **Trim the whitespace only.** Smaller, and it fixes `3 `. It leaves `"3"`, `-1`, `x1` and empty counts read as 0, so
  the fail-open remains. Rejected.
- **Keep reading 0, and guard only `infra` in the Domain.** Fixes the approval path. The model tier still reads an
  unreadable `app` count as 0. Rejected.
- **Keep the Python behaviour.** Approval can dispatch the Coder on an `infra` count that cannot be read. Rejected.

## To verify

1. That no agent template, golden case in `specs/004-contracts-v1/plan.md` or real agent result writes a count with
   quotes, trailing spaces or a sign. Checked against the templates in `.github/forge/agents/` (`planner.md:76`,
   `reviewer.md:68-69`) only; not against the GitHub run history.
2. That the model-tier effect of an unreadable count is as SPEC-008 describes. Checked against the Python source, not
   against a run.
