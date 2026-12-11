# Agentic Forge — Documentation

Agentic Forge is a **central engine**. In any of your repositories you open an issue and label
it `forge`. The engine analyses, plans, asks for human approval, implements and reviews, then delivers a pull
request in that repository. The agents run on Claude Code, inside a firewall.

Phase 1 is built and ran end to end on a sandbox repository; see the [roadmap](roadmap.md). The state of every
request is visible on the [status page](https://luisiitodev.github.io/agentic-forge/) (how it works: root README,
[Status page](../README.md#status-page)).

## Reading order

| # | Document | Answers |
|---|---|---|
| 1 | [Vision and scope](vision-and-scope.md) | What is this, what is it not, who is it for? |
| 2 | [Request contract](request-contract.md) | What is a request and what is its lifecycle? |
| 3 | [Target repositories](target-repositories.md) | How does the engine access and adapt to a repo? |
| 4 | [Agent spec](agent-spec.md) | How is an agent defined, independent of provider? |
| 5 | [Security and governance](security-and-governance.md) | What can an agent never do? |
| 6 | [Roadmap](roadmap.md) | In what order is this built? |
| 7 | [Decisions (ADRs)](decisions/) | Why was each choice made? |
| 8 | [GitHub App and engine setup](github-app-setup.md) | How are the App, the engine and a target configured? |
| 9 | [First-run checklist](first-run-checklist.md) | How is the first real run done and recorded? |
| 10 | [First run from a browser](first-run-mobile.md) | What is the shortest path to a first run, without a terminal? |
| 11 | [Intake spec](intake-spec.md) | What exactly does the intake workflow accept and forward? |
| 12 | [Layering of the .NET solution](architecture/layering.md) | Which project may reference which, and why? |
| 13 | [Skill spec](skill-spec.md) | What is a skill the engine may load, and what is refused? |

The diagrams and the architecture (components, roles, labels, workflows, models, defenses, result protocol, status
page) are in the [root README](../README.md).

## Status

### Current decisions

What the engine does today. Read these first.

| Item | Status |
|---|---|
| Central repo on GitHub Actions as engine | Accepted ([ADR-0001](decisions/0001-actions-as-engine.md)) |
| The .NET application is layered (Domain, Application, Contracts, Infrastructure, Cli) and replaces the single-file C# apps | Accepted ([ADR-0035](decisions/0035-layered-dotnet-app.md)). Supersedes [ADR-0034](decisions/0034-intake-and-orchestrator-in-csharp.md) |
| The contracts (payload types, JSON Schemas, validator) live in the Domain project; Domain may use `System.Text.Json` only in the contracts namespace | Accepted ([ADR-0037](decisions/0037-contracts-in-domain.md)). Amends [ADR-0035](decisions/0035-layered-dotnet-app.md) and the layering and contract rules that the deleted constitution held |
| The .NET tests are three projects: `AgenticForge.UnitTest`, `AgenticForge.IntegrationTest`, `AgenticForge.ArchitectureTest` | Accepted ([ADR-0038](decisions/0038-three-test-projects.md)). Supersedes the per-layer test projects in [ADR-0035](decisions/0035-layered-dotnet-app.md) (decision 2) |
| AgentResult v1 requires only the envelope, `status`, and a planner's `paths` and `tasks.app`; other fields are checked when present | Accepted ([ADR-0042](decisions/0042-agent-result-required-fields.md)). Owner decision D1 of the contracts v1 plan |
| The contract validator refuses keywords outside its JSON Schema subset; contract versions use major.minor with only `1.0` supported, and breaking changes get a new major schema | Proposed ([ADR-0039](decisions/0039-contract-validator-and-versioning.md)); needs owner acceptance |
| Refuse `..` anywhere in a repository path in the orchestrator's rules (named difference from the Python) | Accepted ([ADR-0036](decisions/0036-traversal-refused-anywhere.md)) |
| The adapter refuses an agent-result count that is not a plain integer (refusal R1) instead of reading it as 0 (named difference from the Python) | Accepted ([ADR-0043](decisions/0043-count-not-integer-refused.md)) for R1 |
| Cut-over to the layered .NET app one component per PR; the JSON result protocol comes first; ADR-0044 and ADR-0045 are dropped | Proposed ([ADR-0046](decisions/0046-cut-over-strategy-and-json-result-protocol.md)); needs owner acceptance. Supersedes ADR-0044 and ADR-0045 |
| The agents' result is a JSON block, validated once at delivery; the comment is rebuilt with an engine-written YAML fence for the legacy readers and the JSON fence for the layered app; the plan commit is bound to the approval | Proposed ([ADR-0047](decisions/0047-json-result-protocol.md)); needs owner acceptance. Implements ADR-0046 decision 4 |
| The Reviewer is bound to the plan commit by descent through the engine's own commits (approval keeps strict equality); fail closed | Proposed ([ADR-0048](decisions/0048-reviewer-binds-to-plan-commit-by-descent.md)); needs owner acceptance. Clarifies ADR-0047 decision 7 |
| The engine proposes its own skills: a Skillsmith agent drafts them from trusted results, the deliver job opens a draft pull request in the engine, and a human merge is the approval; skills never change an agent's tools, network or paths | Proposed ([ADR-0050](decisions/0050-self-generated-skills.md)); needs owner acceptance. Nothing built |
| Provider-neutral agent spec | Accepted ([ADR-0003](decisions/0003-neutral-agent-spec.md)) |
| Target access via GitHub App, untrusted config | Proposed ([ADR-0006](decisions/0006-target-access-and-config.md)) |
| Approval = human with write access | Accepted ([ADR-0011](decisions/0011-approval-by-write-access.md)). Supersedes ADR-0008 (CODEOWNERS) |
| One shared plan PR is the working surface | Accepted ([ADR-0010](decisions/0010-shared-plan-pr.md)) |
| Approval policy: no self-approval, sensitive paths | Accepted ([ADR-0012](decisions/0012-approval-policy.md)). Refines ADR-0011 |
| Intake through a reusable workflow called by targets | Accepted ([ADR-0015](decisions/0015-reusable-workflow-intake.md)). Supersedes the intake part of ADR-0005 and ADR-0007 |
| The Reviewer reads CI results and security alerts (read-only) | Accepted ([ADR-0019](decisions/0019-reviewer-ci-and-security-tools.md)) |
| Orchestrator awaits the agent runs it starts (no `workflow_run`) | Accepted ([ADR-0018](decisions/0018-orchestrator-awaits-agent-runs.md)). Supersedes the `workflow_run` trigger of ADR-0009 |
| Every agent runs on Claude Code inside AWF with the subscription token | Accepted ([ADR-0022](decisions/0022-all-agents-on-claude-in-awf.md)). The fallback to Copilot was removed by ADR-0024 |
| The engine has no Infra agent: infrastructure is done by a person; the flow is BA, Planner, Coder, Reviewer | Accepted ([ADR-0023](decisions/0023-no-infra-agent.md)). Amends the ADRs that name the Infra agent |
| No relay, no hosted service for intake | Accepted ([ADR-0016](decisions/0016-no-relay.md)). Withdraws the relay evolution of ADR-0015 |
| Claude Code inside AWF is the only engine; `gh aw` and the Copilot fallback are removed | Accepted ([ADR-0024](decisions/0024-claude-code-only.md)) |
| Multi-provider runners, the Azure runtime, MCP servers and other request sources are dropped | Accepted ([ADR-0025](decisions/0025-scope-claude-only.md)) |
| Deterministic defenses against prompt injection: clean input, scan output, narrow tools | Accepted ([ADR-0026](decisions/0026-prompt-injection-defenses.md)) |
| A deterministic model router per agent (Haiku, Sonnet, Opus), inspired by Copilot Fusion but without a model in the decision | Accepted ([ADR-0027](decisions/0027-model-router.md)) |
| The orchestrator hands off a long wait to a new run with a fresh token | Accepted ([ADR-0028](decisions/0028-orchestrator-hands-off-long-waits.md)). Amends ADR-0018 |
| Labels are the only trigger; `clarified` resumes a request waiting for answers | Accepted ([ADR-0029](decisions/0029-labels-are-the-only-trigger.md)). Amends ADR-0015 |
| The approved plan is the Coder's scope; targets have no configuration | Accepted ([ADR-0030](decisions/0030-the-approved-plan-is-the-scope.md)). Replaces the target config of ADR-0006 |
| Least-privilege dispatch token (Actions: write); label events checked on the issue | Accepted ([ADR-0031](decisions/0031-least-privilege-dispatch.md)). Amends ADR-0015 |
| One allowlist, in the orchestrator; `targets.txt` removed | Accepted ([ADR-0032](decisions/0032-one-allowlist.md)). Amends ADR-0015 |
| `retry` continues a blocked request from the stage that stopped | Accepted ([ADR-0033](decisions/0033-retry-label.md)). Amends ADR-0018 and ADR-0029 |

### History

Superseded, withdrawn or never adopted. Kept for the reasoning; each record says what replaced it.

| Item | Status |
|---|---|
| The intake and orchestrator as C# single-file apps (`dotnet run`) | Superseded by [ADR-0035](decisions/0035-layered-dotnet-app.md) ([ADR-0034](decisions/0034-intake-and-orchestrator-in-csharp.md)) |
| Model-agnostic runners: Claude, Codex, Copilot | Accepted, then dropped: Claude Code is the only engine ([ADR-0002](decisions/0002-model-agnostic-runners.md), [ADR-0025](decisions/0025-scope-claude-only.md)) |
| .NET runtime on Azure as a future engine | Withdrawn ([ADR-0004](decisions/0004-runtime-as-future-engine.md), [ADR-0025](decisions/0025-scope-claude-only.md)) |
| Requests enter through GitHub App webhooks | Superseded in part by ADR-0015 ([ADR-0005](decisions/0005-request-intake.md)) |
| Stateless relay: webhook to dispatch | Superseded by ADR-0015 and withdrawn by ADR-0016 ([ADR-0007](decisions/0007-webhook-relay.md)) |
| Agents run as `gh aw` workflows; orchestrator is plain Actions | Superseded: the agents are Claude Code workflows ([ADR-0009](decisions/0009-github-agentic-workflows.md), [ADR-0024](decisions/0024-claude-code-only.md)) |
| Read-only MCP servers for agents, write-back by the workflow (GitHub, Atlassian, Azure DevOps) | Withdrawn ([ADR-0013](decisions/0013-agent-mcp-servers.md), [ADR-0025](decisions/0025-scope-claude-only.md)) |
| Request sources beyond GitHub issues (Jira, Azure DevOps) | Withdrawn ([ADR-0014](decisions/0014-external-request-sources.md), [ADR-0025](decisions/0025-scope-claude-only.md)) |
| GitHub Copilot is the engine for the first real run | Superseded by ADR-0022 and removed by ADR-0024 ([ADR-0017](decisions/0017-copilot-engine-for-phase-1.md)) |
| The engine configuration chooses how the BA runs: Copilot or Claude Code, no automatic fallback | Superseded ([ADR-0020](decisions/0020-ba-engine-choice.md), [ADR-0024](decisions/0024-claude-code-only.md)) |
| The BA runs on Claude by default, with one retry on Copilot when it fails without a result | Superseded by ADR-0024: there is no fallback ([ADR-0021](decisions/0021-claude-default-copilot-fallback.md)) |
| The Infrastructure adapter strips unknown YAML keys before strict AgentResult contract validation | Superseded by [ADR-0046](decisions/0046-cut-over-strategy-and-json-result-protocol.md) ([ADR-0044](decisions/0044-unknown-yaml-keys-stripped.md)) |
| The adapter refuses ambiguous YAML: quoting, flow lists, duplicate keys, non-mapping `tasks` (R2 to R4) and nested keys, comments after a parent, CRLF and `#` in quotes (R5 to R8) | Superseded by [ADR-0046](decisions/0046-cut-over-strategy-and-json-result-protocol.md) ([ADR-0045](decisions/0045-yaml-refusals-quoting-flow-lists-duplicate-keys-tasks-shape.md)) |

## Conventions

- Language: English. Format: Markdown, versioned in this repository.
- Statements about third-party tools (CLI flags, permission modes, API limits) are marked **To verify** until
  checked against the tool itself. Do not rely on them before then.
- **Deleted references.** ADR-0035 to ADR-0045 cite a constitution ("Principle X") and specs ("SPEC-004", `specs/`).
  Commit 6918f19 deleted both; they remain in the history at 29f95e1 (`.specify/memory/constitution.md`, `specs/`).
  Read those citations as history. The live rules are the invariants in [AGENTS.md](../AGENTS.md) section 4 and the
  rules in [layering](architecture/layering.md). ADR-0044 and ADR-0045 depended on a "Principle X decision" and are superseded by
  [ADR-0046](decisions/0046-cut-over-strategy-and-json-result-protocol.md).
