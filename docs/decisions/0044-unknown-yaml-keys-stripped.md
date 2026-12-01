# ADR-0044: Unknown YAML keys are stripped by the adapter

**Status:** Superseded by [ADR-0046](0046-cut-over-strategy-and-json-result-protocol.md) (the JSON result protocol replaces the YAML adapter hardening). Was: Proposed (owner-chosen option 1, 2026-12-01). Not implemented further.

**Related:** SPEC-004 (decision D2),
[AgentResult v1 schema](../../src/AgenticForge.Domain/Contracts/Schemas/agent-result.v1.schema.json),
constitution Principle X.

## Context

SPEC-004 has two positions on unknown keys, and they conflict:

- The table row for D2 (`specs/004-contracts-v1/plan.md`, line 168) says the contract refuses unknown keys, and the
  adapter rejects results with an extra key that the Python accepts.
- The final **Decisions** item 2 (`plan.md`, line 274) says unknown YAML keys are accepted and ignored, as the Python does.
  It says the schema must allow them, which supersedes the "Refused" row.

The Python readers look up named YAML keys and ignore other keys. AgentResult v1 has `additionalProperties: false`, so
the normalized JSON contract refuses fields it does not define.

The option this ADR records is the one the owner chose on 2026-12-01 in conversation: the adapter strips YAML keys that
the contract does not define, and the contract stays strict. That choice is not in any committed spec, and it does not
match the final Decisions item. The owner must choose between:

1. Follow the final Decisions item: the schema allows unknown keys, so there is no stripping and no Principle X conflict.
   This changes the v1 schema.
2. Keep the owner's choice: the contract stays strict and the adapter strips unknown keys. This needs the Principle X
   decision below.

An unknown key naming a label, approval or destination is handled the same way under either option. Whether the adapter
should refuse unknown YAML keys instead remains an open question.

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
