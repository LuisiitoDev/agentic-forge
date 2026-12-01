# Implementation Plan: Solution Skeleton with Architecture Tests

**Branch**: `feature/csharp-intake-orchestrate` (spec folder `002-solution-skeleton`) | **Date**: 2026-11-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-solution-skeleton/spec.md`

## Summary

Create an empty, layered .NET solution at the repository root (`src/`, `tests/`, solution file) with five source
projects, four matching test projects and one architecture-test project. Shared build settings and a pinned SDK
apply to all. Architecture tests make the dependency rule of Constitution Principle VIII fail the build when
broken. No business logic, no workflow change, no change to Python.

## Technical Context

**Language/Version**: C# on .NET 10 (SDK 10.0.401 present locally), pinned by `global.json` with `rollForward: latestPatch`

**Primary Dependencies**: none in `src/` (base class library only). Tests only: xunit 2.9.3, Microsoft.NET.Test.Sdk 17.14.2, xunit.runner.visualstudio 3.1.5, NetArchTest.eNhancedEdition 1.4.5 (see [research.md](research.md))

**Storage**: N/A

**Testing**: xunit; architecture tests combine NetArchTest rules with reflection over assembly references

**Target Platform**: developer machines (macOS, Linux) and the `ubuntu-latest` runner; `Cli` publishable self-contained for `linux-x64`

**Project Type**: modular monolith, one executable (`Cli`) plus class libraries

**Performance Goals**: clean checkout to green build and tests in under 5 minutes (SC-001)

**Constraints**: no network to GitHub or a model in tests; offline restore after first restore; warnings as errors; no workflow added

**Scale/Scope**: 10 projects, about 10 test classes, no production logic

## Constitution Check

| Principle | Status | Note |
|---|---|---|
| I-VII (humans approve, no agent write access, untrusted data, fail closed, deterministic, neutral specs, ADRs) | Pass | Nothing here touches them; no logic exists |
| VIII Clean Architecture, enforced | Pass | This feature is the enforcement mechanism |
| IX Projects earn their place | Pass, with listed justifications | Each project and package justified in [research.md](research.md); no extra projects |
| X Contract-first | Pass | `Contracts` exists empty and references nothing; schemas come in a later spec |
| XI Valid is not authorized | N/A | no logic |
| XII Spec-driven, parity | Pass | Python untouched (FR-009); no code before approved spec: spec approved 2026-11-30 |
| XIII Justified additions, deterministic tests | Pass | Four test packages justified; tests need no network or model |

Gate result: pass. Re-check after design: pass (see Complexity Tracking).

## Project Structure

### Documentation (this feature)

```text
specs/002-solution-skeleton/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/cli.md
└── tasks.md          # created by /speckit-tasks
```

### Source Code (repository root)

```text
AgenticForge.sln
global.json                      # SDK pin
Directory.Build.props            # LangVersion, Nullable, TreatWarningsAsErrors, deterministic build
Directory.Packages.props         # central package versions (tests only)
src/
├── AgenticForge.Domain/         # no references
├── AgenticForge.Contracts/      # no references
├── AgenticForge.Application/    # -> Domain
├── AgenticForge.Infrastructure/ # -> Application, Domain, Contracts
└── AgenticForge.Cli/            # -> Infrastructure, Application (composition root)
tests/
├── AgenticForge.Domain.Tests/
├── AgenticForge.Application.Tests/
├── AgenticForge.Contracts.Tests/
├── AgenticForge.Infrastructure.Tests/
└── AgenticForge.Architecture.Tests/   # references every src project
docs/architecture/layering.md          # project responsibilities, allowed references, justifications (FR-008)
```

**Structure Decision**: root-level `src/` and `tests/` per the owner's clarification. `Integration.Tests` is deferred
(first integration tests live in `Infrastructure.Tests`). `Cli` references `Application` only to compose use cases,
not to apply rules. `Application` does not reference `Contracts` (Infrastructure maps contract types to application
models); the owner's "or every layer which requires it" allows adding that reference later by amending the rule and its
test, with a written reason.

## Complexity Tracking

| Item | Why needed | Simpler alternative rejected because |
|---|---|---|
| Separate `Architecture.Tests` project | It must reference every assembly, including `Cli`, without creating a cycle with a layer's own tests | Putting rules in `Domain.Tests` would make Domain tests depend on Infrastructure and Cli |
| NetArchTest.eNhancedEdition | Detects forbidden type usage (not only project references) | Hand-written IL scanning is more code to maintain than one test-only package |
| Central package management | One place to pin and review the four test packages (supply chain) | Per-project versions drift |
