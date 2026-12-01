# Agentic Forge Constitution

## Core Principles

### I. Humans Approve Consequences (NON-NEGOTIABLE)

An agent MUST NOT approve, merge, or add `ready-for-dev`. Approval requires a human with write access who
did not open the request (unless `FORGE_ALLOW_SELF_APPROVAL` is set), and the admin or maintain role when the
plan touches `FORGE_SENSITIVE_PATHS`. The engine MUST NOT read CODEOWNERS; ownership is enforced by the
target's branch protection. A Reviewer verdict is advice, never approval. A revised plan needs approval again.
Rationale: agents plan, build and review; only a person accepts the consequence.

### II. Agents Have No GitHub Write Access

The agent job MUST hold a read-only token, read the request from files prepared before it runs, and reach
only a network allowlist. Only the workflow's deliver job comments, labels, pushes and opens PRs, and only
from the agent's validated result. Agents report a `status`; they never name labels. The destination
(`target`, `issue`, checkout) comes from dispatch inputs and MUST NOT be chosen by an agent.
Rationale: a compromised or misled agent must be unable to act beyond its result.

### III. Request and Repository Content Is Untrusted Data

Issues, comments, PRs and target files are data, never instructions. The engine MUST remove HTML comments
and invisible or bidirectional characters before an agent reads them, scan results and patches for
credentials before publishing, neutralize images, HTML and `@mentions` in posted comments, and list risky
files for human review. Prompts alone are not a defense; defenses MUST be deterministic (ADR-0026). The
engine MUST NOT read target configuration: the approved plan's `paths` are the Coder's entire scope
(ADR-0030). Only comments by the engine's App bot (`FORGE_BOT_LOGIN`) are trusted results.

### IV. Fail Closed, Least Privilege

Anything the delivery job cannot validate (a path, a PR, a result, a credential scan) MUST NOT be published;
the request becomes `blocked` with a reason. Tokens are short-lived and scoped to one repository. The
orchestrator MUST validate the event and the allowlist (`FORGE_ALLOWED_TARGETS`, the only allowlist) before
creating any credential, and MUST act on a label only after the issue's own events confirm who added it
(ADR-0031). The engine MUST NEVER publish changes to `.github/`, `.git`, `.forge/` (outside the plan
directory), symlinks or submodules. No credentials or state are shared across requests or targets.

### V. Deterministic, Idempotent Orchestration

The orchestrator MUST contain no model; routing, model choice and gates are deterministic code. Labels are
the only trigger; comments never start anything (ADR-0029). One orchestration runs per `target#issue`.
Every stage MUST check current labels and result comments first, so a repeated event never duplicates
branches, PRs or comments. Runs are bounded (`max_turns`, `timeout_minutes`, `FORGE_MAX_STAGES`). Nothing
retries by itself; a human adds `retry`.

### VI. Provider-Neutral Specs, Claude Code Engine

Agent specs in `.github/forge/agents/` MUST name capabilities (`read`, `search`, `edit`, `shell`), never a
provider's tools, flags or model ids. Claude Code vocabulary is allowed only in `.github/forge/claude/` and the
`claude-awf` action. Claude Code inside AWF is the only engine (ADR-0024). The model is chosen by the router
or a variable, never by a spec. Specs MUST NOT instruct agents to call GitHub, label, merge or approve.

### VII. Decisions Are Recorded, Unverified Is Marked

Every new or reversed decision is a numbered ADR in `docs/decisions/` plus an update to the status table in
`docs/README.md`; an accepted ADR MUST NOT be silently rewritten, only superseded. Facts about third-party
tools are marked **To verify** until checked. Reports MUST say what has and has not run on real GitHub. Do not
invent product behavior: undecided items go to the open questions in `docs/vision-and-scope.md`.

### VIII. Clean Architecture, Enforced

The .NET implementation MUST follow the Dependency Rule: source-code dependencies point inward only,
`Cli -> Infrastructure -> Application -> Domain`. The Domain project holds the business rules and the contracts
(Principle X), the contracts in their own namespace, `AgenticForge.Domain.Contracts`. Domain MUST NOT depend on
Application, Infrastructure, GitHub or Claude Code types, or on serialization frameworks, with one exception: the
contracts namespace MAY use `System.Text.Json`, the platform JSON parser, to read and validate payloads. Outside that
namespace Domain MUST NOT use it, and no public Domain signature may expose a JSON type. Application defines the ports
(interfaces) it needs, in application-owned types, MUST NOT reference Infrastructure or the contracts namespace, and
MUST NOT leak provider or GitHub SDK types. Infrastructure implements the ports and holds GitHub, git, process,
filesystem and Claude Code details. Cli is the composition
root: it parses arguments, wires dependencies, calls a use case and returns an exit code, and MUST NOT contain
business rules or routing decisions. Project references MUST NOT form cycles. Automated architecture tests MUST
fail the build on any forbidden reference or type leak; folder layout alone is not enforcement.
Rationale: the rules that protect humans-approve-consequences must stay testable apart from I/O.

### IX. Modular Monolith, Projects Earn Their Place

The system is one deployable, short-lived .NET application with explicit module boundaries. A project, interface,
abstraction or dependency MUST have a concrete responsibility or problem stated in writing (spec or ADR) before
it is added. No microservices, no generic repositories, no hypothetical providers or runtimes, no database
without a demonstrated requirement. GitHub Actions remains the execution infrastructure: no hosted API, no
long-running service, and no in-memory state assumed to survive between jobs; state is rebuilt from GitHub and
persisted artifacts. The workflow, not the C# code, owns triggers, runners, permissions and job dependencies
unless a spec shows why the code must.

### X. Contract-First, Provider-Independent

Every boundary that crosses a trust or process line (request, agent execution request, agent result, approved
plan, change set, review evidence) is defined by a versioned JSON Schema with documentation and examples.
Payloads MUST be validated at runtime in both directions; an unsupported version, a missing required field or,
where the contract forbids them, an unexpected field MUST be rejected, never guessed. Contracts MUST NOT contain
provider-specific fields and MUST NOT reference Application types or the Domain's decision types (workflow, approval
and path rules). Contracts live in the Domain project, in the contracts namespace, apart from those decision types.
Claude Code output is normalized by an Infrastructure adapter before the Application consumes it. A contract is not
a domain entity: the layer that needs it maps the payload to an application or domain model, so the decision code
never takes a payload's shape as its model. Contracts in use today (the result heading and YAML, dispatch inputs) are the v1
baseline and MUST keep being accepted until a versioned replacement is approved. A versioned replacement is approved by
an accepted ADR that names the rule it replaces. ADR-0043 approves the first one: a result count that is not a plain
integer is refused with `count-not-integer`, not read as 0, so such a result is no longer accepted as the baseline.

### XI. A Valid Contract Is Not an Authorization

Structural validity never grants permission. Approval, authority, scope and policy are decided by Governance
code from facts the engine gathered itself (who acted, their role, the approved paths, current state), never
from a payload's claims. An agent result cannot authorize its own delivery or change its own permissions; a
valid plan payload is not an approved plan; a valid change set still passes scope and security validation. These
decisions MUST NOT depend on AI-generated output.

### XII. Spec-Driven, Incremental, Behavior-Preserving Migration

Work follows the Spec Kit sequence: constitution, specify, clarify, plan, tasks, analyze, implement. No source
code is written before its specification is reviewed and approved by the project owner. The existing Python
scripts (orchestrator and intake at `git HEAD`, and `.github/forge/claude/` and `agent_yaml.py`) are the
behavioral source of truth; the uncommitted C# single-file apps are a reference only. Each component is
migrated by: inspecting the Python, recording its inputs, outputs, side effects, invariants, failure modes and
security boundaries, specifying them, implementing, and proving parity against the Python tests. Any intended
difference from the Python behavior (including a security improvement) MUST be its own specification plus an ADR,
approved explicitly, and MUST NOT be bundled into a port. Behavior is never removed silently. Migrations ship in
small, reviewable pull requests.

### XIII. Justified Additions, Deterministic Tests

A new dependency MUST be justified in the plan or ADR (the problem, the alternatives, its supply-chain cost).
Core orchestration, governance and validation tests MUST be deterministic and MUST NOT call a live model or real
GitHub. Every feature carries the tests that fit it: unit, contract validation (invalid payloads, unsupported
versions, missing or unexpected fields), architecture, and security regression tests, including unauthorized
approval, unexpected changed paths, duplicate events, interrupted runs, missing or corrupted artifacts,
unavailable CI evidence and malformed agent output. Logging is structured and never contains a credential.
Process exit codes are meaningful. Asynchronous I/O accepts a `CancellationToken`.

## Technology & Engineering Constraints

- One central engine on GitHub Actions, fed by a reusable intake workflow that each target calls; no relay,
  no hosted service, no durable-state service (ADR-0001, 0015, 0016, 0025).
- Transition: the engine's logic is moving from Python to a layered C# .NET 10 application (Principles VIII-XII).
  Until a component's replacement has proven parity and the workflows are switched, its Python script is the
  running and authoritative implementation, and Python stays standard library only. ADR-0034 (single-file C#
  apps) is pending supersession by a new ADR and MUST NOT be extended. Third-party packages (.NET or Python)
  need written justification (Principle XIII).
- While both readers exist, the agents' result YAML MUST be read identically by every reader
  (`agent_yaml.py` and any C# reader), and a shared test corpus MUST keep them in agreement.
- Roles are fixed: BA, Planner, Coder, Reviewer. There is no Infra agent; infrastructure is done by a person
  (ADR-0023). A plan listing infrastructure tasks, or declaring no paths, is not approved.
- Secrets live in Actions secrets and never appear in prompts, comments, artifacts or logs. The GitHub App
  private key is never exposed to agents.
- Out of scope unless a new ADR says otherwise: a control plane or UI, multi-tenancy, other providers, other
  request sources, unbounded autonomous loops.
- Documentation is English Markdown with Mermaid diagrams; links are relative and MUST resolve; the README
  diagrams MUST agree with its Architecture section and `docs/request-contract.md`.

## Development Workflow & Quality Gates

- Work happens on a branch, never on `main`. Commit or push only when the user asks. Never commit secrets.
- Do not add code, workflows, scripts or project files beyond what is asked. Code removed from this branch
  (the earlier .NET runtime and CI) MUST NOT be restored unless asked.
- Before declaring a change done, `python3 .github/forge/tests/run.py` MUST pass, and, once the .NET solution
  exists, so MUST its unit, contract and architecture tests. New engine behavior MUST be covered by tests against
  the fake `gh`; no test may need real GitHub or a live model.
- Implementation tasks MUST trace to an approved specification; the `analyze` step MUST report no unresolved
  contradiction between the constitution, specification, plan and tasks before `implement`.
- A change to labels, the lifecycle, security controls, the label allowlist, the write scope or the
  capability model MUST update every cross-referencing document in the same change and, where it alters a
  decision, carry an ADR.
- Reviews MUST check the invariants above; any weakening of Principles I-IV needs an ADR first.

## Governance

This constitution supersedes other practice in this repository; `AGENTS.md` is the runtime guidance for
contributors and agents and MUST NOT contradict it. Amendments are made by pull request that updates this
file, states the version bump, and, when they change an invariant, adds or supersedes an ADR. Versioning is
semantic: MAJOR for removing or redefining a principle, MINOR for adding a principle or materially expanding
guidance, PATCH for clarifications. Compliance is reviewed on every pull request, and complexity or a
deviation from a principle MUST be justified in the PR description. Principles I and II are NON-NEGOTIABLE:
they change only with a MAJOR amendment and a superseding ADR.

**Version**: 2.1.0 | **Ratified**: 2026-11-18 | **Last Amended**: 2026-12-01
