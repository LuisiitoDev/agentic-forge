# Research: Solution Skeleton

No `NEEDS CLARIFICATION` remains. Decisions:

| # | Decision | Rationale | Alternatives |
|---|---|---|---|
| R1 | SDK pinned in `global.json` to 10.0.401 with `rollForward: latestPatch` | Same compiler everywhere; SC-001 reproducibility (FR-007) | `latestMajor` (unpinned, rejected: breaks reproducibility) |
| R2 | `Directory.Build.props`: `Nullable=enable`, `ImplicitUsings=disable`, `TreatWarningsAsErrors=true`, `Deterministic=true`, `AnalysisLevel=latest-recommended` | One policy for all projects (FR-007) | per-project settings (drift) |
| R3 | Test framework xunit 2.9.3 (+ Microsoft.NET.Test.Sdk 17.14.2, xunit.runner.visualstudio 3.1.5) | Most common .NET framework; versions already in the local package cache, so restore works offline | NUnit/MSTest (no advantage here); xunit v3 (newer, less proven with the runner) |
| R4 | Architecture helper NetArchTest.eNhancedEdition 1.4.5 | Maintained fork of NetArchTest; type-usage rules (`ShouldNot().HaveDependencyOn`), already cached locally | NetArchTest.Rules (unmaintained), ArchUnitNET (heavier), custom IL scan |
| R5 | Reference rules check BOTH the `ProjectReference`s declared in each `src` csproj (XML) and the assembly references the compiled code uses (`GetReferencedAssemblies()`) | The compiler drops a reference no code uses, so reflection alone misses a declared-but-unused forbidden reference; csproj alone misses nothing declared but is blind to type use. Together they cover both (changed during implementation) | reflection only (original plan, insufficient) |
| R6 | Public-surface leak check by reflection over exported types of `Domain` and `Application`: no member signature type from `Octokit`, `System.Text.Json`, `Claude*` namespaces or `AgenticForge.Contracts`/`Infrastructure` | FR-003 leak cases; forbidden namespace list is data in one test class | Roslyn analyzer (new dependency) |
| R7 | "Dependency with no entry fails" (FR-008): a test parses `Directory.Packages.props` and `docs/architecture/layering.md`; every package id must appear in the doc | Cheap, deterministic, no extra package | CI-only check (not local) |
| R8 | `Cli` is `OutputType=Exe`, `PublishSingleFile`, `SelfContained`, `RuntimeIdentifier=linux-x64` set only on publish via properties file, not default build | Allows later prebuilt distribution (clarification) without slowing dev builds | Always self-contained (slow tests) |
| R9 | Exit codes: 0 success, 2 invalid usage, 1 unexpected error; `--version` prints assembly informational version | Defined by FR-005; matches Unix convention | Throwing on usage error |
| R10 | The skeleton registers no DI container yet | Principle IX: no dependency without a need; the first use-case spec adds `Microsoft.Extensions.*` with justification | Adding DI now (unused dependency) |

Known limitation: "no business rule in `Cli`" cannot be proven mechanically; the test checks that `Cli` references only
`Infrastructure` and `Application`, and a review rule in `layering.md` covers the rest (spec Edge Cases).
