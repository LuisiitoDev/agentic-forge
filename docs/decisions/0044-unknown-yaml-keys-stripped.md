# ADR-0044: Unknown YAML keys are stripped by the adapter

**Status:** Proposed (owner-chosen option 1, 2026-12-01). Needs owner decision on Principle X before acceptance.

**Related:** [SPEC-004](../../specs/004-contracts-v1/plan.md) (decision D2),
[AgentResult v1 schema](../../src/AgenticForge.Domain/Contracts/Schemas/agent-result.v1.schema.json),
[constitution Principle X](../../.specify/memory/constitution.md).

## Context

SPEC-004 decision D2 states:

> **Unknown keys.** The readers ignore unknown YAML keys; the contract refuses them.
> Refused (Principles I, II, X). The adapter will reject a result with an extra key that the Python accepts.

The Python readers look up named YAML keys and ignore other keys. AgentResult v1 has `additionalProperties: false`, so
the normalized JSON contract refuses fields it does not define.

The proposed adapter behavior is to strip YAML keys that the contract does not define. The contract remains strict: its
input is the adapter's normalized JSON, which contains only defined fields. An unknown key naming a label, approval or
destination is stripped in the same way as any other unknown key. Whether the adapter should refuse unknown YAML keys
instead remains an open question.

This raises a Principle X question. Principle X says:

> Payloads MUST be validated at runtime in both directions; an unsupported version, a missing required field or, where
> the contract forbids them, an unexpected field MUST be rejected, never guessed.

It also says:

> Contracts in use today (the result heading and YAML, dispatch inputs) are the v1 baseline and MUST keep being accepted
> until a versioned replacement is approved. A versioned replacement is approved by an accepted ADR that names the rule
> it replaces.

Stripping is not guessing if the adapter's output is the only input the contract ever sees, but Principle X does not say
that this mapping is the boundary. That tension is unresolved. The owner must choose between:

1. Recording explicitly that the adapter's YAML-to-JSON mapping is the boundary, so an unknown YAML key never becomes a
   contract field.
2. Amending the constitution to say that the adapter mapping is the boundary.

The proposal in this ADR is option 1 from SPEC-004 D2, as the owner chose on 2026-12-01: the adapter strips unknown
keys. Only its acceptance is pending the Principle X decision. This ADR does not choose between the two Principle X
options above. The owner makes that choice when accepting it.

## Decision (proposed)

The Infrastructure adapter strips YAML keys that the contract does not define. The contract stays strict. This is the
owner-chosen option 1 proposal from 2026-12-01, pending the Principle X decision above.

The alternative of refusing unknown YAML keys is rejected in this proposal because the Python accepts results with extra
keys today, and Principle X says baseline results MUST keep being accepted until a versioned replacement is approved.
Refusing those keys would break that baseline behavior.

## Consequences

- Unknown YAML keys do not enter the normalized JSON; contract validation still rejects unexpected JSON fields.
- The handling of unknown YAML keys remains subject to the owner's Principle X decision.

## To verify

- Whether any golden case or real agent result in `specs/004-contracts-v1/` carries an unknown key. The relevant golden
  cases and real results have not been checked for this question.
