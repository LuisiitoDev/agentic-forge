# ADR-0039: Contract validator subset and versioning

**Status:** Proposed (owner acceptance needed).

**Related:** [ADR-0037](0037-contracts-in-domain.md), [SPEC-004 plan, Decision (b)](../../specs/004-contracts-v1/plan.md#decision-b-how-schemas-are-validated), [SPEC-004 plan, Decision (c)](../../specs/004-contracts-v1/plan.md#decision-c-versioning), [SchemaSubset.cs](../../src/AgenticForge.Domain/Contracts/SchemaSubset.cs), [AgentResult v1 schema](../../src/AgenticForge.Domain/Contracts/Schemas/agent-result.v1.schema.json).

## Context

The contract validator is owned by `AgenticForge.Domain.Contracts`. It implements the subset of JSON Schema draft 2020-12 used by the contracts, in `src/AgenticForge.Domain/Contracts/SchemaSubset.cs`. The supported assertion keywords are `type`, `const`, `enum`, `pattern`, `minLength`, `minItems`, `minimum`, `required`, `properties`, `additionalProperties`, `items`, `allOf`, `if`, and `then`. The validator also allows `$schema`, `$id`, `title`, `description`, and `$comment` as annotations with no effect. `additionalProperties` accepts only a boolean, not a schema.

The validator refuses an unsupported keyword or schema form when it reads the schema; it never ignores it. Ignoring an unknown constraint could silently accept a payload, contrary to Principle X's fail-closed contract rule.

The schemas identify contracts by major version, while each payload carries a major.minor `contractVersion`. The current schemas use `1.0`, and readers reject unsupported versions before evaluating the schema.

## Decision

1. Keep the validator in-house as the small JSON Schema subset implemented by `SchemaSubset.cs`. The refusal of keywords outside the subset is intentional and required for fail-closed behavior (Principle X).
2. Do not add a NuGet JSON Schema validator package now. The subset is small, and adopting a package would add a third-party runtime dependency that needs written justification under Principle XIII. The dependency closure and behavior of any candidate package are **To verify** before reconsideration.
3. The contract version is major.minor. Only `1.0` is supported. A different value is refused as `unsupported-version` by the [contract reader](../../src/AgenticForge.Domain/Contracts/Contract.cs); the [AgentResult v1 schema](../../src/AgenticForge.Domain/Contracts/Schemas/agent-result.v1.schema.json) declares the `1.0` constant.
4. A schema id has the form `agentic-forge/<name>/<major>`; current ids include `agentic-forge/agent-result/1` and `agentic-forge/change-set/1`.
5. A change is breaking if it changes which payloads a version accepts or refuses, changes the meaning or shape of an existing field, or adds a field that a v1 reader refuses under `additionalProperties: false`. A breaking change gets a new schema file and major id (for example, v2). Never edit a v1 schema to introduce that change; keep v1 available while it is still read.

## Consequences

- Schema authors must keep each schema within the explicit supported subset. A new keyword requires a deliberate validator change; an unsupported keyword fails schema reading.
- The contract schema remains the source of payload shape and validation rules; the validator implements those rules without accepting constraints it does not understand.
- A payload version other than `1.0` is not interpreted using v1 rules. A new major contract can coexist as a separate schema file while consumers continue to read v1.

## Alternatives

- **Use a NuGet JSON Schema library**, such as the JsonSchema.Net example considered in SPEC-004 Decision (b). Not chosen: this subset is small, unknown keywords must be refused, and a package would add a third-party dependency requiring Principle XIII justification. Its current draft support and dependency closure are **To verify** before adoption.
- **Use the Python validator.** Not chosen for this .NET contract boundary: the contract types, schemas, and validator live in Domain, and the plan records behavioral differences between the Python validator and the contract rules (for example, Python ignores blank ChangeSet path entries while the contract refuses them). This would not replace the Domain schema validator without preserving those differences.

## To verify

1. Before adopting any third-party NuGet validator, verify its current draft 2020-12 behavior, maintenance status, and transitive dependencies against its official documentation and package metadata.
2. The Python validator's behavior is described by the repository's SPEC-004 plan and contract docs; verify any future parity claim against the implementation and shared examples.
