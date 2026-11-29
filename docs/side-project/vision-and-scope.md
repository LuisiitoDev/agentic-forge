# Vision and scope

## Problem and goal

Small teams and maintainers may have useful development requests but no consistent way to turn an issue into a reviewed change. Asking AI agents to make that change without clear boundaries can also give automated work too much authority or leave people unsure where they need to review it.

This side project applies a smaller version of the Agentic Forge design. A person opens an issue in a target repository and adds a label to start work. A central engine on GitHub Actions runs four agents in order: the Business Analyst (BA) clarifies the request, the Planner proposes a plan, the Coder implements the approved work, and the Reviewer checks the result.

A human approves the plan before implementation and approves the merge. The engine delivers the result as a pull request in the target repository. The goal is a bounded, understandable path from a labeled issue to a reviewed pull request, with humans making the consequential decisions.

## Principles

1. **Agents do not have write access.** Only the delivery step writes to GitHub, and it writes only results it has validated.
2. **Humans approve consequences.** A human approves the plan and the merge.
3. **Fail closed.** If delivery cannot validate a result, it does not publish that result.
4. **Stages are idempotent.** Repeated events must not create duplicate branches, pull requests, or comments.
5. **Verify third-party behavior.** CLI flags, permissions, and API limits are marked **To verify** until checked against the relevant tool. Do not state them as facts from memory.

## Agentic design (proposed)

This section is a proposal to be confirmed under ASP-10. It is not yet agreed.

The four agents run in a fixed order. No agent calls another. The orchestrator starts each agent, checks its result, and only then starts the next one.

| Stage | Input | Output | May read | May write |
| --- | --- | --- | --- | --- |
| BA | Labeled issue text | Clarified request | Issue text | Its result only |
| Planner | Clarified request | Plan, with the paths it may change | Issue, clarified request | Its result only |
| Human approval | Plan | Approval or rejection (label) | The plan | Nothing in the repository |
| Coder | Approved plan | Patch limited to the planned paths | Target repository | Its result only, not GitHub |
| Reviewer | Plan and patch | Review verdict | Plan, patch, target repository | Its result only |
| Delivery | Validated results | Branch, pull request, comments | Results only | GitHub, through the delivery step |

Handoffs:

- The orchestrator checks that each result is present, well-formed, and within its stage's limits before starting the next agent.
- For the Coder, the orchestrator checks that the patch touches only the paths in the approved plan.

Failure:

- A result that is missing, malformed, or out of scope stops the flow and nothing is delivered (fail closed).
- Whether a stopped request can be retried, and how, is an open question below.

Open questions for this section:

- Is the Planner's list of paths the only scope for the Coder? **Not decided.**
- Which result fields does the delivery step validate? **Not decided.**
- How does the agent runtime run each agent, and how is its network and file access limited? **To verify.**

## Scope

### Phase 0 — Define the project

In scope:

- Document the invariants and request lifecycle.
- Describe the threat model.
- Describe the agentic design (see above).
- Record decisions in architecture decision records (ADRs).

### Phase 1 — First end-to-end path

In scope:

- Support one target repository.
- Add a caller workflow in that target repository.
- Build a deterministic orchestrator.
- Add the first agent.
- Require a human approval label before proceeding past the plan.
- Add a delivery job that validates results before writing to GitHub.
- Check the engine logic with tests that use a fake GitHub client.

### Phase 2 — Implementation and review

In scope:

- Add the Coder with a scope gate.
- Add the Reviewer after the Coder.

### Phase 3 — Extend and bound operation

In scope:

- Add a second target repository.
- Add retries and limits.

Specific retry behavior and limits remain undecided until recorded in an ADR.

## Out of scope

- More than the two target repositories described in the phases above.
- Any agents beyond BA, Planner, Coder, and Reviewer.
- Behaviors or infrastructure not listed in the phases above, unless added through a later scope decision.

## Open questions

- What is the project name? **Not decided.**
- Which repositories will be the first and second targets? **Not decided.**
- What exact label names will start a request and approve a plan? **Not decided.**
- What retry behavior and operational limits will Phase 3 use? **Not decided.**
- Which third-party tools and permissions will be selected, and what are their relevant CLI flags, permission behavior, and API limits? **To verify against the tools before stating as fact.**
