# ADR-0037: The contracts live in the Domain project

**Status:** Accepted (owner decision, 2026-12-01). Supersedes the placement of `AgenticForge.Contracts` as a separate
project in [ADR-0035](0035-layered-dotnet-app.md), decision 1. Amends Principles VIII and X of the
[constitution](../../.specify/memory/constitution.md) (version 2.0.0). Nothing here has run on GitHub.

**Related:** [layering](../architecture/layering.md), [ADR-0036](0036-traversal-refused-anywhere.md),
[SPEC-004](../../specs/004-contracts-v1/plan.md) (contracts v1).

## Context

[ADR-0035](0035-layered-dotnet-app.md) gave the contracts their own project, `AgenticForge.Contracts`, which references
nothing. The architecture test AR-03 enforced that, and Principle X said contracts are "not domain entities".

The owner decided that the contracts are business rules and belong in `AgenticForge.Domain`. The move has one
technical consequence. The contract validator reads JSON with `System.Text.Json`, the platform parser. Principle VIII
forbade Domain from using serialization frameworks, and rule AR-06 enforced it. The move therefore needs an explicit
exception, written here and in the constitution, not a silent weakening of AR-06.

## Decision

1. The contract types, their embedded JSON Schemas and the schema validator move into `AgenticForge.Domain`, in the
   namespace `AgenticForge.Domain.Contracts` (folder `src/AgenticForge.Domain/Contracts/`). `AgenticForge.Contracts` is
   removed as a project.
2. Domain may use `System.Text.Json` only inside `AgenticForge.Domain.Contracts`, to read and validate payloads. Outside
   that namespace Domain uses no JSON type, and no public Domain signature exposes one.
3. Contracts still reference no Application or Infrastructure type, and no Domain decision type (`Workflow`, `Approval`,
   `Paths`). Architecture test AR-03 is rewritten to check this from inside Domain.
4. Application does not reference the contracts namespace. Infrastructure maps payloads to application and domain models
   (Principle X). This rule was previously enforced by the project graph; it is now enforced by a namespace test.
5. The tests of the contracts move to `tests/AgenticForge.Domain.Tests/Contracts/`. The project
   `AgenticForge.Contracts.Tests` is removed.
6. The rule for `System.Text.Json` is narrow: one namespace, one package from the platform, no other serialization
   framework. The architecture test `AR-06` lists the namespace exception by name, so a second exception needs an edit
   to that test and to this ADR.

## Consequences

- The project graph shrinks to four source projects: Domain, Application, Infrastructure and Cli. AR-07 checks the
  four.
- The Domain now contains a JSON parser dependency. That is the cost of the decision. It is limited to one namespace and
  is tested.
- The contract types are no longer protected by project boundaries alone. A reviewer must check that a change in
  `AgenticForge.Domain.Contracts` does not reference the decision namespaces. AR-03 checks it.
- SPEC-003 and SPEC-004 documents now refer to the folder, not the project. The contract behaviour and its tests are
  unchanged.

## Alternatives

- **Keep the separate project.** Keeps the strongest boundary, and the owner rejected it.
- **Move the contracts to Domain and keep the JSON parser out of Domain** (for example, by injecting parsed documents).
  Rejected for now: the validator needs the parser, and a parsed-document abstraction would be more code than the
  exception. It can be revisited if the exception grows.
- **Move only the business rules that sat next to the contracts.** Not the decision of this ADR. The owner asked for the
  contracts themselves.

## To verify

1. That no contract type in the Domain is used as a decision model. Checked by review and by AR-03 for the namespaces
   only, not for every type.
2. That the exception to AR-06 is not used for any other JSON work. Checked by the namespace test, not by runtime.
