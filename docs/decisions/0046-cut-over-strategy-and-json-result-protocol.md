# ADR-0046: Cut-over strategy to the layered .NET app, and the JSON result protocol first

**Status:** Proposed (owner decisions of 2026-12-01 recorded; needs owner acceptance). Supersedes
[ADR-0044](0044-unknown-yaml-keys-stripped.md) and [ADR-0045](0045-yaml-refusals-quoting-flow-lists-duplicate-keys-tasks-shape.md).
Completes the cut-over that [ADR-0035](0035-layered-dotnet-app.md) left open. Nothing here has run on GitHub.

**Related:** [layering](../architecture/layering.md), [ADR-0037](0037-contracts-in-domain.md),
[ADR-0043](0043-count-not-integer-refused.md), [AGENTS.md](../../AGENTS.md) section 4.

## Context

Three artifacts hold orchestration today:

- `orchestrate.cs` and `intake.cs` (C# file-based apps, [ADR-0034](0034-intake-and-orchestrator-in-csharp.md)) are what
  `forge-orchestrator.yml` and `forge-intake.yml` run.
- `orchestrate.py` and `intake.py` are run by no workflow. The characterisation tests drive them as the behavioural
  reference.
- The layered solution (`AgenticForge.slnx`: Domain, Application, Infrastructure, Cli) has the workflow, approval and
  scope rules in Domain, and the contracts. Application is empty, Infrastructure holds only the YAML readers, and the
  Cli answers `--version`. No workflow runs it.

The security-critical delivery code (`deliver.py`, `validate_changes.py`, `guard.py`) is still Python only.

An agent's result is a Markdown heading plus a YAML fence, read by regex readers in four places (`orchestrate.py`,
`agent_yaml.py`, `orchestrate.cs`, and the Infrastructure adapter). A reader that disagrees with another at approval
and at delivery is a scope bypass. [ADR-0044](0044-unknown-yaml-keys-stripped.md) and
[ADR-0045](0045-yaml-refusals-quoting-flow-lists-duplicate-keys-tasks-shape.md) were hardening that adapter, and both
waited on a "Principle X" decision whose constitution was deleted (6918f19).

## Decision

1. **End state.** The workflows run the layered Cli (`agentic-forge`). `orchestrate.cs`, `orchestrate.py`, `intake.cs`
   and `intake.py` are deleted after their layered replacement shows parity. Deleting each is its own pull request and
   needs owner approval ([AGENTS.md](../../AGENTS.md) section 2).
2. **Reference during the migration.** The Python originals stay the behavioural reference, and the `.cs` files stay
   what runs, until the component's cut-over. The characterisation tests are kept until the component they cover is
   deleted.
3. **One component per pull request**, in this order: JSON result protocol; Application ports and the first use case;
   `gh` adapter and Cli `orchestrate`; orchestrator workflow cut-over; intake; validation and governance (`guard`,
   `validate_changes`); delivery (`deliver`). Each keeps the tests green. Preflight and the dashboard stay Python.
4. **JSON result protocol first.** The agents' result moves to JSON validated against the contract at one place, so
   there is one reader. Its shape, its transition and its effect on the agent specs get their own ADR (M2). Approval
   is to be bound to the plan's commit, also in that ADR.
5. **YAML freeze.** No new YAML refusals and no new YAML readers. The existing Infrastructure adapter stays as the
   transition adapter from the YAML the agents emit today to the contract, and is deleted when the agents emit JSON.
   [ADR-0043](0043-count-not-integer-refused.md) (R1) stays as implemented there. ADR-0044 and ADR-0045 are superseded
   and not implemented further.
6. **Fixed by earlier decisions, restated.** The contracts stay in Domain ([ADR-0037](0037-contracts-in-domain.md)).
   GitHub is reached through the `gh` CLI behind an Application port, with no GitHub SDK. Workflows keep owning
   triggers, runners, permissions and job order. The agent job and AWF stay in GitHub Actions.
7. **Open, to decide before the orchestrator cut-over:** how the Cli reaches the runner (a prebuilt `linux-x64`
   binary, or `dotnet run` of the project). [ADR-0035](0035-layered-dotnet-app.md) leaves this as **To verify**.

## Alternatives

- **Cut over the existing `.cs` files as they are.** Rejected: it keeps the shape ADR-0035 rejected (rules, `gh` calls
  and parsing in one unit).
- **Finish the YAML adapter first (ADR-0044, ADR-0045), then move to JSON.** Rejected: most of that work would be
  deleted when the agents emit JSON.
- **Big-bang rewrite of the engine.** Rejected: unreviewable, and it breaks the one-step-per-PR rule.
- **Keep the Python as the running engine and drop the migration.** Not chosen: the owner wants the .NET migration.

## Consequences

- ADR-0044 and ADR-0045 close without implementation. Their refusals R2 to R8 are not added to the adapter.
- Until the JSON protocol lands, the four YAML readers still exist and must keep agreeing on the shared test corpus.
- Two implementations of each component exist until its cut-over. Parity tests bound the cost, as in ADR-0035.
- The agent specs and the engine's prompt change in M2, so M2 needs a sandbox run on GitHub before anything is relied on.

## To verify

1. That the Cli can be built and started on a fresh `ubuntu-latest` runner within the intake's 5-minute timeout (decision 7).
2. That moving the agents to JSON keeps the agents' results readable by the Reviewer and the human approver.
3. That every YAML reader's behaviour that the transition adapter drops is covered by the characterisation tests.
