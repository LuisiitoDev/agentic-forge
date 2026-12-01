# Tasks: Domain Rules

**Input**: [spec.md](spec.md), [plan.md](plan.md), [ADR-0036](../../docs/decisions/0036-traversal-refused-anywhere.md)
**Tests**: required (table-driven, one row per rule example). Jira: ME-17.
**Constraints**: Domain references nothing; no System.Text.Json, GitHub, Claude or provider type; no I/O, clock or serialization; warnings are errors. Do not touch Contracts, Application, Infrastructure, Cli, Python, workflows or `docs/`. Commit only when the owner asks.

## Phase 1: Specification

- [x] T001 Write `spec.md` (DR-001 to DR-025, D-001, Q-1 to Q-9), `plan.md`, this file
- [x] T002 Write ADR-0036 (D-001), accepted 2026-12-01 and moved to `docs/decisions/`

## Phase 2: Vocabulary and transitions (DR-001 to DR-012)

- [x] T010 `Stage`, `AgentStatus` (exact-match parse; unknown text becomes `Unknown`), `StateLabel`, `StateEffect`, `Reason`, `Outcome`, `Thread`, `Transition`
- [x] T011 `ResultComment`, `ResultTrust` (bot author, heading, stable sort by `created_at`, freshness), `AgentRun`, `ResultFacts` (DR-001, DR-002)
- [x] T012 `StageRules.AfterRun` (DR-003, DR-006 for the planner and changes-requested paths)
- [x] T013 `StageRules.Retry` with the next-stage table (DR-004) and `StageRules.Launch` (DR-005, DR-006)
- [x] T014 `HumanEventGate` (DR-007), `StageRules.StartRequest` (DR-008), `StageRules.Resume` (DR-009)
- [x] T015 `StateLabel` exclusivity through `StateEffect` (DR-011); `Blocked` implies `Set(blocked)` (DR-012)

## Phase 3: Approval (DR-010, DR-013 to DR-019)

- [x] T020 `HumanWriter` (DR-013) and `TaskCount.IsPositive` (DR-018)
- [x] T021 `ApprovalPolicy` and `ApprovalFacts`, `PlanFacts`, `ApprovalDecision`, `ApprovalRefusal`: refusal ordering DR-014, DR-015, DR-016, DR-017, DR-018; accepted path DR-019; refusal effect DR-010

## Phase 4: Paths and review gate (DR-020 to DR-025)

- [x] T030 `RepoPath` with the scope and sensitive forms (DR-020) and the traversal rule (DR-021, D-001)
- [x] T031 `SensitivePaths` parse and hits (DR-022), unapproved check (DR-024)
- [x] T032 `PathScope` (DR-023)
- [x] T033 `ReviewGate` order (DR-025)

## Phase 5: Tests

- [x] T040 `WorkflowRulesTests.cs`: transition tables for DR-001 to DR-012 (one row per Python outcome, `file:line` in a comment)
- [x] T041 `ResultTrustTests.cs`: DR-002 rows, including a null author and the stable order
- [x] T042 `ApprovalRulesTests.cs`: DR-010, DR-013 to DR-019, including the exact-`true` flag and the unreadable-paths case
- [x] T043 `PathRulesTests.cs`: DR-020 to DR-025 rows, scope, sensitive and review gate
- [x] T044 `DeviationTests.cs`: D-001 as a named test (`file..txt` refused by scope, and a sensitive hit), plus rows that must stay unchanged (`file.txt` and `.hidden` are still accepted; `a..b/x` under an approved `a..b` is refused under D-001, where Python accepts it)

## Phase 6: Verify

- [x] T050 `dotnet build tests/AgenticForge.Domain.Tests -c Release` with 0 warnings
- [x] T051 `dotnet test tests/AgenticForge.Domain.Tests -c Release` passes
- [x] T052 `dotnet build AgenticForge.sln -c Release` once, at the end: succeeded, 0 warnings, 0 errors
