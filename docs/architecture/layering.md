# Layering of the .NET solution

Status: skeleton, amended by
[ADR-0037](../decisions/0037-contracts-in-domain.md) (the contracts live in Domain). Governed by the invariants in
[AGENTS.md](../../AGENTS.md) section 4 and the rules below. Every project and every third-party
package needs an entry here; rule AR-08 fails the build if a package has none.

## Projects

| Project | Responsibility | May reference | Enforced by |
|---|---|---|---|
| `AgenticForge.Domain` | Workflow, approval and scope rules with no I/O. Also the contracts, in the namespace `AgenticForge.Domain.Contracts` (folder `Contracts/`): versioned payload types, embedded JSON Schemas and their validator (ADR-0037). No provider, GitHub or serialization type outside the contracts namespace | nothing of ours | AR-01, AR-03, AR-06 |
| `AgenticForge.Application` | Use cases and the ports (interfaces) they need, in application-owned types. Does not use the contracts namespace | Domain | AR-02, AR-06 |
| `AgenticForge.Infrastructure` | GitHub, git, process, filesystem and Claude Code details; maps contracts to application models | Application, Domain | AR-04 |
| `AgenticForge.Cli` | Composition root: arguments, wiring, calling a use case, exit code. No business rule | Infrastructure, Application | AR-07 |
| `AgenticForge.UnitTest` | Unit tests of Domain and Application, including the contract validation tests (`Contracts/`) and the smoke tests that assemblies load. In-process and deterministic (Principle XIII) | Domain, Application | - |
| `AgenticForge.IntegrationTest` | Tests that run the Cli: in process, and as a built executable. The only project that starts a process | Infrastructure, Cli | - |
| `AgenticForge.ArchitectureTest` | The rules AR-01 to AR-08. Separate so it can reference every assembly without a cycle | all source projects | - |

Deferred (no responsibility yet): domain events, behaviors/pipeline, dependency-injection container.

## What exists today

Facts from `src/` and `tests/` at the head of `main`. **Nothing in the layered app has run on GitHub.** No workflow
calls it; the workflows still run `orchestrate.cs` and `intake.cs`
([ADR-0046](../decisions/0046-cut-over-strategy-and-json-result-protocol.md) is the cut-over plan, still Proposed).

- **Domain** (no I/O). Rules in folders: `Workflow` (stages, labels, transitions, human-event gate, result trust,
  retry), `Approval` (approval policy as a list of rules: plan status, plan pull request, self-approval, sensitive
  paths, declared paths, infrastructure tasks, task count), `Paths` (path scope, sensitive paths, review gate),
  `Changes` (`ChangeValidator`, the port of `validate_changes.py`), `Guard` (secret scanner, invisible text, risky
  files, result neutralizer), `Results` (result fences, the YAML facts reader, the `Plan commit:` line, the canonical
  layout) and `Intake` (the intake rules and decision, the port of `intake.py`). The contracts are in `Contracts/`
  (AgentResult and ChangeSet v1 schemas and the validator, [ADR-0037](../decisions/0037-contracts-in-domain.md)).
- **Application**. Ports in `Ports/`: `IGitHubReader`, `IGitHubWriter`, `IIssueEvents`, `IWorkflowRuns`,
  `IAgentDispatcher`, `IAgentResultReader`, `IPlanBranchHistory`. Use cases: in `Requests/`, `ConfirmLabelSender`,
  `DecideHumanEvent`, `DecideApproval`, `DecideAfterAgentRun`, `DecideReviewStart`, `DetermineNextStep` and
  `ApplyTransition` (the first use case that writes); in `Intake/`, `DecideIntake`.
- **Infrastructure**. `AgentResults/`: the JSON result reader (the adapter of `IAgentResultReader`), the YAML readers
  kept as the transition adapter ([ADR-0046](../decisions/0046-cut-over-strategy-and-json-result-protocol.md)
  decision 5) and the canonical result comment writer. `GitHub/`: adapters over the `gh` CLI behind an `IGhRunner`
  (`GhGitHubReader`, `GhGitHubWriter`, `GhIssueEvents`, `GhWorkflowRuns`, `GhAgentDispatcher`, `GhProcessRunner`).
- **Cli**. `agentic-forge --version` and `agentic-forge intake decide` (reads its input from environment variables
  and prints the intake's one-line decision). There is no `orchestrate` command yet; `ApplyTransition` is exercised
  by unit tests only.
- **Tests**. `dotnet test AgenticForge.slnx` passes in Debug and Release (checked on 2026-12-01: 804 unit, 408
  integration, 15 architecture tests). Parity corpora compare the C# results with the Python originals.
- **Dependency rules as they are.** The reference matrix and AR-01 to AR-08 below are enforced by
  `AgenticForge.ArchitectureTest` and hold today. Application does not use the contracts namespace; Infrastructure
  maps contracts to application models; the Cli holds no business rule.

Still open before any cut-over: the runner decision (a prebuilt `linux-x64` binary or `dotnet run` of the project,
ADR-0046 decision 7, **To verify**), a sandbox run on GitHub, and owner acceptance of
[ADR-0046](../decisions/0046-cut-over-strategy-and-json-result-protocol.md),
[ADR-0047](../decisions/0047-json-result-protocol.md) and
[ADR-0048](../decisions/0048-reviewer-binds-to-plan-commit-by-descent.md), all Proposed.

## Reference matrix (row references column)

| | Domain | Application | Infrastructure | Cli |
|---|---|---|---|---|
| Domain | - | no | no | no |
| Application | yes | - | no | no |
| Infrastructure | yes | yes | - | no |
| Cli | no | yes | yes | - |

Application does not use the contracts namespace (AR-06): Infrastructure maps contract types to application models.
The contracts are a namespace of Domain, so the project graph cannot separate them; AR-03 and AR-06 do.

## Rules

| Id | Rule |
|---|---|
| AR-01 | Domain references no project of ours |
| AR-02 | Application references only Domain |
| AR-03 | The contracts (`AgenticForge.Domain.Contracts`) depend on no Application, Infrastructure or Cli type, no Domain decision type (`Workflow`, `Approval`, `Paths`), and no provider type |
| AR-04 | Infrastructure does not reference Cli (only Application and Domain) |
| AR-05 | The project graph has no cycle, direct or transitive |
| AR-06 | Domain outside the contracts namespace depends on no provider, GitHub, Claude, serialization or JSON type, and no Application or outer layer. The contracts namespace may use `System.Text.Json` and nothing else from that list. Domain and Application expose no provider or JSON type in public signatures; Application uses no contracts type |
| AR-07 | Cli references only Infrastructure and Application; the set of source projects is the known four |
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
| `NetArchTest.eNhancedEdition` | Type-dependency rules for AR-03 and AR-06 (maintained fork of NetArchTest) | Hand-written IL scanning: more code to maintain |

`System.Text.Json` is part of the .NET shared framework, not a NuGet package. The contract validator uses it to read
JSON; AR-06 allows it only in the contracts namespace (ADR-0037).
