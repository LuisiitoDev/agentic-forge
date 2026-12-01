# Implementation Plan: Domain Rules

**Branch**: `feature/csharp-intake-orchestrate` (spec folder `003-domain-rules`) | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

## Summary

Implement DR-001 to DR-025 of [spec.md](spec.md) as pure functions and small immutable types in
`src/AgenticForge.Domain`. Each rule takes facts the caller has already gathered (labels, comment authors and bodies,
permissions, PR file names, parsed YAML values) and returns a decision. The Domain performs no I/O, reads no clock, and
serializes nothing. Application (a later spec) performs the calls the decision describes.

## Technical Context

- **Language**: C# on .NET 10, the existing `Directory.Build.props` (warnings as errors, `latest-recommended` analysis, nullable enabled).
- **Dependencies**: none added. The Domain references no project and no package (AR-01). Tests use the existing `xunit` package.
- **Storage / I/O / clock**: none. Timestamps are ISO 8601 strings compared with ordinal comparison, as the Python does.
- **Tests**: xunit, table-driven, one row per rule example, the Python outcome and `file:line` in a comment.

## Constitution Check

| Principle | Status | Note |
|---|---|---|
| I Humans approve | Pass | DR-013 to DR-019 encode the approval gates; an agent cannot reach approval |
| II, III, IV | Pass | Domain takes facts; untrusted results are filtered by DR-002; refusals fail closed |
| V Deterministic | Pass | Pure functions; no model |
| VIII Dependency rule | Pass | Domain references nothing; AR-01 and AR-06 |
| IX Projects earn their place | Pass | No new project; no abstraction without a rule |
| X Contracts | N/A | No contract types |
| XI Valid is not authorized | Pass | Approval and scope use facts the engine gathered, never payload claims |
| XII Spec-driven, parity | Pass with one deviation | D-001 is named in the spec and recorded as ADR-0036 (Accepted); all else matches Python |
| XIII Deterministic tests | Pass | No network, model or GitHub in tests |

## Design

### Types (all in `AgenticForge.Domain`)

| Area | Types | Why |
|---|---|---|
| Vocabulary | `Stage` (Ba, Planner, Coder, Reviewer), `AgentStatus` (Complete, ReadyForReview, Pass, ChangesRequested, NeedsClarification, Blocked, Unknown), `StateLabel` | Typed `agent/status` pairs replace string keys; unknown text maps to `Unknown`, which fails closed |
| Transitions | `Transition`, `Outcome` (Ignored, Dispatch, Review, Hold, Blocked), `Thread` (Issue, PlanPullRequest), `StateEffect`, `Reason` | One ordered decision per event; Application runs its effects |
| Results | `ResultComment`, `ResultFacts`, `ResultTrust`, `AgentRun` | DR-001, DR-002 |
| Stage rules | `StageRules` (AfterRun, Retry, Launch, StartRequest, Resume), `HumanEventGate` | DR-003 to DR-009 |
| Approval | `ApprovalPolicy`, `ApprovalFacts`, `PlanFacts`, `ApprovalDecision`, `ApprovalRefusal`, `HumanWriter`, `WriterFacts`, `TaskCount` | DR-010 and DR-013 to DR-019 |
| Paths | `RepoPath` (two forms and the traversal rule), `PathScope` (DR-023), `SensitivePaths` (DR-022, DR-024), `ReviewGate` (DR-025) | DR-020 to DR-025 |

### Decisions

1. **Reason codes, not text.** `Reason` and `ApprovalRefusal` are enums. The Python messages are presentation and stay with Application.
2. **Ordered decisions.** Each transition lists its label changes and dispatch. The order of effects in the Python is kept where it is observable (for example refusal removes `ready-for-dev` before it comments).
3. **Dispatch thread is a decision.** `Thread` records where the result goes (the issue before a plan PR exists, the PR after). The Domain chooses it from the stage and whether a PR exists; Application supplies the number.
4. **Count parse.** The Python compares `as_count` only with zero, so `TaskCount.IsPositive` reads a digit string and is positive when a digit other than `0` appears (equivalent to `int(x) > 0` for `[0-9]+`, without overflow).
5. **Stable sort.** `ResultTrust` uses LINQ `OrderBy` (stable), because Python's `list.sort` is stable and `List.Sort` is not.
6. **Two path forms.** DR-020 keeps the Python's two forms (parity). Collapsing them is Q-2 and Q-5, not a silent change.

### Project structure

```text
specs/003-domain-rules/
  spec.md, plan.md, tasks.md
  (ADR-0036 is in docs/decisions/)
src/AgenticForge.Domain/
  Workflow/   Stage.cs, AgentStatus.cs, StateLabel.cs, StateEffect.cs, Reason.cs, Transition.cs,
              ResultComment.cs, ResultTrust.cs, AgentRun.cs, StageRules.cs, HumanEventGate.cs
  Approval/   ApprovalPolicy.cs, ApprovalFacts.cs, ApprovalDecision.cs, HumanWriter.cs, TaskCount.cs
  Paths/      RepoPath.cs, PathScope.cs, SensitivePaths.cs, ReviewGate.cs
tests/AgenticForge.Domain.Tests/
  WorkflowRulesTests.cs, ResultTrustTests.cs, ApprovalRulesTests.cs, PathRulesTests.cs, DeviationTests.cs
```

## Complexity Tracking

| Item | Why needed | Simpler alternative rejected because |
|---|---|---|
| Two path forms (DR-020) | Python lowercases only for sensitive matching and trims only for scope; one form would change outcomes | Changing either is a behaviour change, which needs its own decision (Q-2, Q-5) |
| `Thread` in the transition | Dispatch target is observable and tested in Python | Leaving it to Application would move a routing rule out of the Domain |
