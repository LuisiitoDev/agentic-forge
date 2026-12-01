# ADR-0038: Three test projects: unit, integration and architecture

**Status:** Accepted (owner decision, 2026-12-01). Supersedes decision 2 of [ADR-0035](0035-layered-dotnet-app.md) (one test
project per layer). Tracked as ME-20. Nothing here has run on GitHub.

**Related:** [layering](../architecture/layering.md), [ADR-0037](0037-contracts-in-domain.md) (the contracts live in
Domain, so their tests are unit tests of Domain).

## Context

[ADR-0035](0035-layered-dotnet-app.md) gave each layer its own test project: `Domain.Tests`, `Application.Tests`,
`Infrastructure.Tests`, with `Architecture.Tests` separate. After [ADR-0037](0037-contracts-in-domain.md) there was no
`Contracts` project, and the per-layer split no longer matched the kinds of test that exist. Principle XIII names the
kinds: unit, contract validation, architecture and security tests, with the process-level tests that run the Cli.

The owner decided that the test projects are named by kind, not by layer.

## Decision

1. **`AgenticForge.UnitTest`** tests Domain and Application in process and deterministically: the workflow, approval and
   path rules, the contract validation (`Contracts/`, which is part of Domain), and the smoke tests that assemblies load.
   It references Domain and Application.
2. **`AgenticForge.IntegrationTest`** tests the composed Cli: in process, and by starting the built executable. It is the
   only project that starts a process. It references Infrastructure and Cli.
3. **`AgenticForge.ArchitectureTest`** enforces the rules AR-01 to AR-08 of [layering](../architecture/layering.md). It
   references every source project, so it can see all of them without creating a cycle.
4. The test projects still have no source code and may not be referenced by a source project (AR-05 and AR-07 apply).

## Consequences

- Test names follow the kind, not the layer. A Domain rule is covered by `AgenticForge.UnitTest`. The layer a test covers
  is visible from its namespace (`AgenticForge.UnitTest.<area>`) or from its file name.
- The CA1707 relaxation for test method names (underscores read as sentences) lives in the unit test project only.
- The Cli's process tests run from `IntegrationTest`, not from Infrastructure's tests.
- The architecture rules do not change. Only where the tests live changes.

## Alternatives

- **Keep one test project per layer.** It matched ADR-0035, but after the contracts move it has an empty `Contracts`
  project and two projects with one smoke test each. Rejected.
- **One test project for everything.** Simpler, but the architecture tests need every assembly and the process tests need
  a built executable. Mixing them makes failures harder to read. Rejected.

## To verify

1. That `AgenticForge.IntegrationTest` runs on a runner where the Cli build output path is the same as on a developer
   machine. The path is relative to the test output; checked locally only, not on GitHub.
