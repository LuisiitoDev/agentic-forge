# ADR-0035: The .NET application is layered and replaces the single-file apps (ADR-0034)

**Status:** Accepted (2026-12-01, owner approval of the draft). Supersedes
[ADR-0034](0034-intake-and-orchestrator-in-csharp.md). The .NET code is built and tested locally; nothing here has run
on GitHub. Decision 1's separate `AgenticForge.Contracts` project is superseded by
[ADR-0037](0037-contracts-in-domain.md): the contracts live in `AgenticForge.Domain`.

**Note (2026-12-01, M0 documentation pass):** decisions 4 and 5 below, and the owner decision on the `.cs` files, say the
Python stays the running implementation. That did not match the workflows: `forge-orchestrator.yml` and
`forge-intake.yml` run `orchestrate.cs` and `intake.cs`, and no workflow runs the `.py` files. Read the Python as the
behavioural reference for parity, and the `.cs` files as what runs until the layered cut-over. No decision changed;
the cut-over strategy is a separate ADR. The solution file is `AgenticForge.slnx`, not `.sln`.

## Context

[ADR-0034](0034-intake-and-orchestrator-in-csharp.md) ported the intake and the orchestrator to
two single-file C# apps, `.github/forge/intake.cs` and `.github/forge/orchestrate.cs`, with the same inputs, outputs,
`gh` calls, labels, comments and exit codes as the Python they replace. That is a line-for-line translation. It keeps
the Python's shape and therefore its coupling: each file holds the routing rules, the `gh` process calls, the YAML
reader and the entry point in one compilation unit. Nothing can then state or check the Dependency Rule of
Principle VIII, and there is no port or contract boundary for
Principle X to apply to. The tests reach the pure functions through a
test-only compile define (`FORGE_TEST`) and drive each script as a process against a fake `gh`.

The constitution (version 1.1.0, amended 2026-11-30) sets the target instead: a layered .NET 10 application with
separate Domain, Application, Contracts, Infrastructure and Cli projects, and architecture tests that fail the build on
a forbidden reference or type leak (Principles VIII to XI). It also sets the migration rule (Principle XII): the Python
scripts at `git HEAD` are the behavioural source of truth, the single-file C# apps are reference only, and each
component moves only after its specification is approved and its parity with the Python tests is shown. ADR-0034
must not be extended, and it is pending supersession by this ADR.

## Decision

1. **The .NET code is one modular monolith of five layered projects** under `src/`, with the dependency rule of
   Principle VIII:
   - `AgenticForge.Domain`: rules and values. References nothing.
   - `AgenticForge.Contracts`: versioned contract types and their JSON Schemas (Principle X). References nothing.
   - `AgenticForge.Application`: use cases and the ports they need, in application-owned types. References Domain.
   - `AgenticForge.Infrastructure`: implements the ports (GitHub, git, process, filesystem, Claude Code). References
     Application, Domain and Contracts.
   - `AgenticForge.Cli`: the composition root. Parses arguments, wires dependencies, calls one use case and returns an
     exit code. References Infrastructure and Application, and holds no business rule.
   The allowed references are written in [docs/architecture/layering.md](../architecture/layering.md).
2. **Each layer has its own test project** (superseded by [ADR-0038](0038-three-test-projects.md): three test
   projects, `UnitTest`, `IntegrationTest`, `ArchitectureTest`). The original text was: (`Domain.Tests`, `Application.Tests`,
   `Contracts.Tests`, `Infrastructure.Tests`). A separate `Architecture.Tests` project references every source project and fails the build
   on any forbidden project reference or forbidden type use (Principle VIII). Architecture tests are not placed in a
   layer's own test project, because that would make Domain tests depend on Infrastructure and Cli. Tests need no GitHub
   and no model (Principle XIII). Each package needs a written justification in the plan or an ADR.
3. **No single-file app is extended.** `intake.cs` and `orchestrate.cs` receive no new behaviour, and no component is
   written as a new single file. A component's behaviour moves into the layered projects only after its specification is
   approved.
4. **The `.cs` single-file apps stay as a reference until cut-over.** They document the behaviour already ported. They are
   not a second source of truth, and the Python at `git HEAD` remains the reference for parity.
5. **The Python stays the running implementation until parity is shown, per component.** A component's Python script
   (`intake.py`, `orchestrate.py`, `.github/forge/claude/`, `agent_yaml.py`, preflight, dashboard) stays authoritative
   until its layered replacement has passed the Python tests' parity checks and its workflow has been switched. Each
   migration is a small pull request. Any intended difference from the Python behaviour is its own specification and ADR
   and is not bundled into a port (Principle XII).
6. **The workflows keep owning triggers, runners, permissions and job order** (Principle IX). A cut-over changes the
   workflow's command that starts the component; it does not move that ownership into C#. While two YAML readers exist,
   the shared test corpus keeps `agent_yaml.py` and any C# reader in agreement.
7. **ADR-0034's preflight rule is unchanged.** Preflight still accepts `intake.py` at a caller's older pinned ref.

## Consequences

- A component starts with a specification and a parity proof rather than a file port. That is slower to start and easier
  to review at each step.
- The Dependency Rule and the no-leak rule fail the build when broken, instead of relying on review.
- More projects, more build time and more to maintain. Each project needs its written reason (see the plan's
  Complexity Tracking).
- Until cut-over the repository holds two implementations of each migrated component. Parity tests bound the cost of
  keeping them in step; they do not remove it.
- The costs ADR-0034 recorded (the .NET install and compile on every intake run, a slower test suite) continue for
  whatever still runs the `.cs` files. This ADR does not reduce them by itself.
- Callers pinned to an older engine ref are unaffected, as ADR-0034 states.

## Owner decisions

Decided (2026-12-01, with the owner's earlier answers):

- **Distribution:** a prebuilt, self-contained `linux-x64` executable of `Cli`, the option chosen in SPEC-002's clarification. Its build and release workflow is SPEC-012 and needs its own approval.
- **Where the solution lives:** the root layout (`AgenticForge.sln`, `global.json`, `Directory.Build.props`, `Directory.Packages.props`, `src/`, `tests/`), chosen in SPEC-002's clarification.
- **The `.cs` files and the Python:** option (a). The Python originals are restored and stay authoritative (Decision 5), and the `.cs` files stay as reference.

**Still OPEN:** whether `AgenticForge.Application` may reference `AgenticForge.Contracts`. The rule is no: Infrastructure maps contract types to application models. Allowing it removes mapping code, but application types could then take contract shapes, so the Dependency Rule test and this ADR would need amending with a written reason.

## To verify

1. That the solution restores offline after one restore, on a fresh `ubuntu-latest` runner and on a developer machine.
2. That `global.json` (`10.0.401`, `rollForward: latestPatch`) and `actions/setup-dotnet` at its pinned SHA install
   compatible SDKs, and how long that takes on a fresh runner.
3. That the architecture tests fail the build on a deliberately added forbidden reference and on a forbidden type use
   (a negative test), not only pass on the clean tree.
4. That clean checkout to green build and tests stays under the 5-minute goal (SC-001) on a fresh runner.
5. If option 1 is chosen: that the `linux-x64` self-contained single-file publish runs on `ubuntu-latest`, and where its
   binary is built or fetched from.
6. That each migrated component's parity checks reproduce the Python tests' results before its workflow is switched.
