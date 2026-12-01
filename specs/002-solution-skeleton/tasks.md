# Tasks: Solution Skeleton with Architecture Tests

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md)
**Tests**: required (architecture tests are the feature).
**Owners**: `[C]` Claude, `[X]` Codex. Constraints: no change to Python, workflows or `.github/`; no business logic; warnings are errors; each [P] task touches different files. Branch rule: work stays on the current branch; commit only when the owner asks.

## Phase 1: Setup

- [x] T001 [C] Create `global.json` (SDK 10.0.401, rollForward latestPatch), `Directory.Build.props` (Nullable enable, ImplicitUsings disable, TreatWarningsAsErrors true, Deterministic true, AnalysisLevel latest-recommended, LangVersion latest) and `Directory.Packages.props` (central versions: xunit 2.9.3, Microsoft.NET.Test.Sdk 17.14.2, xunit.runner.visualstudio 3.1.5, NetArchTest.eNhancedEdition 1.4.5) at the repo root
- [x] T002 [C] Create `AgenticForge.sln` and the ten projects under `src/` and `tests/` per plan.md with the allowed project references of the matrix in data-model.md and no others

## Phase 2: Foundational (blocks all stories)

- [x] T003 [C] Add one empty public marker class per library project (Domain, Application, Contracts, Infrastructure) in `AssemblyMarker.cs`, so architecture tests can load each assembly; no logic
- [x] T004 [C] Confirm `dotnet restore` works offline from the local package cache and `dotnet build -c Release` is green with zero warnings (all projects empty)

## Phase 3: User Story 2 - Buildable, empty, layered solution (P1)

**Independent test**: clean checkout builds and tests pass; Cli prints version and exits as per contracts/cli.md.

- [x] T010 [P] [US2] [X] Implement `src/AgenticForge.Cli/Program.cs` per `contracts/cli.md` (`--version` exit 0; no args or unknown command exit 2 with usage on stderr; unexpected exception exit 1 with a one-line message, no stack trace); no business logic, no new package
- [x] T011 [P] [US2] [X] Add `tests/AgenticForge.Infrastructure.Tests/CliExitCodeTests.cs` running the built Cli as a child process (no project reference to Cli) for the four rows of `contracts/cli.md` (offline, no GitHub, no model)
- [x] T012 [P] [US2] [C] Add one smoke test each in `Domain.Tests`, `Application.Tests`, `Contracts.Tests` asserting the assembly loads (so each test project runs at least one test)
- [x] T013 [US2] [X] Add publish properties for `Cli` (single-file, self-contained, `linux-x64`) in `src/AgenticForge.Cli/Publish.props`, imported only when `-p:PublishProfile=prebuilt`; do not add a workflow

## Phase 4: User Story 1 - Forbidden dependency fails the build (P1)

**Independent test**: each of AR-01..AR-08 fails on a violating scratch change and passes on the tree.

- [x] T020 [P] [US1] [C] `tests/AgenticForge.Architecture.Tests/ReferenceRulesTests.cs`: AR-01, AR-02, AR-03, AR-04, AR-07 by reflection over `GetReferencedAssemblies()` of the five `AgenticForge.*` assemblies; messages name the rule id
- [x] T021 [P] [US1] [C] `.../CycleTests.cs`: AR-05 detects direct and transitive cycles over the same graph
- [x] T022 [P] [US1] [C] `.../PublicSurfaceTests.cs`: AR-06 with NetArchTest and reflection: also assert the whole Domain assembly has no dependency on `System.Text.Json` or other serialisation frameworks (FR-003); no exported type in Domain or Application has a member signature using Octokit, System.Text.Json, `Claude*`, `AgenticForge.Contracts` or `AgenticForge.Infrastructure` types; forbidden list as data in one place
- [x] T023 [P] [US1] [C] `.../PackageJustificationTests.cs`: AR-08 parses `Directory.Packages.props`; every package id must appear in `docs/architecture/layering.md` (depends on T030)
- [x] T024 [US1] [C] Negative proofs: in a scratch copy under the scratchpad, add each violation (7 cases of FR-003) and record in `specs/002-solution-skeleton/negative-proofs.md` that the matching rule id fails (SC-002)

## Phase 5: User Story 3 - Layering written down (P2)

- [x] T030 [P] [US3] [C] Write `docs/architecture/layering.md`: table of the ten projects (responsibility, allowed references, enforcing rule ids), the reference matrix, the justification list for every test package, and the review rule for "no business logic in Cli"; link from `docs/README.md` index only if the owner approves editing it (otherwise leave unlinked and note it)

## Phase 6: Polish

- [x] T040 [C] Run `dotnet build AgenticForge.sln -c Release` and `dotnet test` (zero warnings, all green) and time it (SC-001)
- [x] T041 [C] Run `python3 .github/forge/tests/run.py`; result must equal the result before this work (SC-004) and `git status` shows no change under `.github/` from this work
- [ ] T042 [C] Update `quickstart.md` with measured commands and results; ask the owner to do the 7-question reviewer check (SC-005); note the self-contained publish needs the linux-x64 runtime pack (network once); ask owner to approve T030 docs link and the ADR superseding ADR-0034 (not written here)

## Dependencies and parallelism

T001 -> T002 -> T003 -> T004 -> {T010, T011, T012}, {T020, T021, T022} and T030 in parallel; T023 after T030 -> T013 (after T010) -> T024 -> T040 -> T041 -> T042.
Batch A (Claude): T001-T004, T012, T020-T024, T030, T040-T042. Batch B (Codex, parallel after T004): T010, T011, T013.
MVP: through T004 plus T020-T024 (User Story 1) delivers the enforcement.
