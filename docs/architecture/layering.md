# Layering of the .NET solution

Status: skeleton ([specs/002-solution-skeleton](../../specs/002-solution-skeleton/spec.md)). Governed by the
[constitution](../../.specify/memory/constitution.md), Principles VIII to XIII. Every project and every third-party
package needs an entry here; rule AR-08 fails the build if a package has none.

## Projects

| Project | Responsibility | May reference | Enforced by |
|---|---|---|---|
| `AgenticForge.Domain` | Workflow, approval and scope rules with no I/O; no provider, GitHub or serialization types | nothing of ours | AR-01, AR-06 |
| `AgenticForge.Application` | Use cases and the ports (interfaces) they need, in application-owned types | Domain | AR-02, AR-06 |
| `AgenticForge.Contracts` | Versioned, provider-independent payload definitions and JSON Schemas; no domain or application types | nothing of ours | AR-03 |
| `AgenticForge.Infrastructure` | GitHub, git, process, filesystem and Claude Code details; maps contracts to application models | Application, Domain, Contracts | AR-04 |
| `AgenticForge.Cli` | Composition root: arguments, wiring, calling a use case, exit code. No business rule | Infrastructure, Application | AR-07 |
| `AgenticForge.Domain.Tests`, `.Application.Tests`, `.Contracts.Tests`, `.Infrastructure.Tests` | Tests of their layer | their layer (the Infrastructure tests also exercise the Cli entry logic, in process and as a process) | - |
| `AgenticForge.Architecture.Tests` | The rules AR-01 to AR-08. Separate so it can reference every assembly without a cycle | all source projects | - |

Deferred (no responsibility yet): `Integration.Tests`, domain events, behaviors/pipeline, dependency-injection container.

## Reference matrix (row references column)

| | Domain | Application | Contracts | Infrastructure | Cli |
|---|---|---|---|---|---|
| Domain | - | no | no | no | no |
| Application | yes | - | no | no | no |
| Contracts | no | no | - | no | no |
| Infrastructure | yes | yes | yes | - | no |
| Cli | no | yes | no | yes | - |

Application does not reference Contracts: Infrastructure maps contract types to application models. A layer that
needs the contracts may be allowed later by amending this table and its test, with a written reason.

## Rules

| Id | Rule |
|---|---|
| AR-01 | Domain references no project of ours |
| AR-02 | Application references only Domain |
| AR-03 | Contracts references no project of ours |
| AR-04 | Infrastructure does not reference Cli (only Application, Domain, Contracts) |
| AR-05 | The project graph has no cycle, direct or transitive |
| AR-06 | Domain and Application depend on no provider, GitHub, Claude or serialization type, and expose none in public signatures |
| AR-07 | Cli references only Infrastructure and Application; the set of source projects is the known five |
| AR-08 | Every package in `Directory.Packages.props` is justified in this document |

Both the declared `ProjectReference`s (what MSBuild sees) and the assembly references the compiled code uses are
checked, because the compiler drops a reference that no code uses.

Not mechanical: "no business rule in Cli". Review rule: a pull request that adds a branch on workflow state, approval
or scope to `AgenticForge.Cli` is rejected; it belongs in Domain or Application.

## Third-party packages (all test-only; `src/` has none)

| Package | Why | Alternative rejected |
|---|---|---|
| `xunit` | Test framework | NUnit and MSTest give no advantage here |
| `Microsoft.NET.Test.Sdk` | Required by `dotnet test` to host the tests | none |
| `xunit.runner.visualstudio` | Lets `dotnet test` discover xunit tests | none |
| `NetArchTest.eNhancedEdition` | Type-dependency rules for AR-06 (maintained fork of NetArchTest) | Hand-written IL scanning: more code to maintain |
