# ADR-0047: The agents' result is a JSON block, validated once at delivery

**Status:** Proposed (owner chose option (a), a JSON block in the same comment, 2026-12-01; needs owner acceptance).
Nothing here has run on GitHub.

**Related:** [ADR-0046](0046-cut-over-strategy-and-json-result-protocol.md) (decision 4),
[ADR-0037](0037-contracts-in-domain.md), [ADR-0043](0043-count-not-integer-refused.md),
[AgentResult v1 schema](../../src/AgenticForge.Domain/Contracts/Schemas/agent-result.v1.schema.json),
[docs/agent-spec.md](../agent-spec.md), [AGENTS.md](../../AGENTS.md) section 4 (invariants 4, 5, 6).

## Context

An agent ends with `## <Agent> result: <status>` and a YAML fence. The engine reads that YAML with hand-written
regex readers in `orchestrate.py`, `agent_yaml.py`, `orchestrate.cs` and the Infrastructure adapter. The values it
reads decide the scope the Coder may touch (`paths`), whether the plan can be approved (`tasks`), and the next stage
(`status`). The text is written by the agent, so it is untrusted, and two readers that disagree on it at approval and at
delivery are a scope bypass.

The readers are also coupled to each other: [ADR-0035](0035-layered-dotnet-app.md) decision 3 forbids new behaviour in
`orchestrate.cs`, and the Python originals are the reference. Changing every reader to a new format at once is not
possible in one reviewable step.

## Decision

1. **The agent emits one JSON block.** In its final message, after the heading line, one fenced block labelled
   `json` holds the result fields of the AgentResult contract (`contractVersion`, `status`, and the fields of its
   role). The agent does not emit `schema`, `agent` or `body`: the role comes from the heading and the dispatch, the
   body is the Markdown after the fences. Agent specs and the runtime context describe this block instead of YAML.
2. **The deliver job validates it, once, with a real JSON parser.** `deliver.py` extracts the block, parses it with
   `json`, checks it against the contract, and checks the heading's status equals `status` and the heading's role is
   the dispatched agent. Anything else (no block, two blocks, invalid JSON, a duplicate key, an unknown key, an
   unsupported `contractVersion`, a value the schema refuses) publishes nothing and posts the existing blocked
   result with the reasons (invariant 6, fail closed). The contract is the same `agent-result/1` schema the Domain
   validates, so the Python check and the Domain check read one schema.
3. **The posted comment is engine-written and canonical.** After validation, `deliver.py` rebuilds the comment: the
   heading, then a ```` ```yaml ```` fence generated from the validated values, then the ```` ```json ```` fence
   (canonical, only known keys), then the agent's Markdown body. The agent's own fences are discarded. The YAML fence is
   there only so the readers that exist today (`orchestrate.cs`, `orchestrate.py`, `agent_yaml.py`, `choose_model.py`,
   the dashboard) keep working unchanged: they read engine-written YAML in one fixed shape, never agent text. They skip
   the JSON fence because they stop at the first `yaml` fence.
4. **Legacy YAML is only generated, for a safe subset.** The generator writes plain scalars, integers and block lists.
   A path or id that the legacy readers could not carry exactly (a quote, `#`, `,`, `[`, `]`, a leading `-`, a
   control or invisible character, or an empty value) is refused at delivery, the same way as an unsafe path. This is
   a new refusal, named here: it applies only to results that would have been read ambiguously by the YAML readers.
5. **The JSON fence is the source for the layered app.** Components cut over under ADR-0046 read the JSON fence with
   the Domain contract and never the YAML. When the last YAML reader is deleted, the YAML fence generator is deleted too.
6. **Old results stay readable.** A result comment posted before this change has only a YAML fence. The Infrastructure
   YAML adapter keeps reading it (ADR-0046 decision 5) until no request in flight has such a comment. On the
   sandbox target that is a decision for the owner, not an automatic date.
7. **Plan binding.** (Owner decision, 2026-12-01: the plan commit stays outside the contract.) The plan commit is not a
   field of `agent-result/1`: the v1 schema stays frozen, because adding a field a v1 reader refuses is a breaking change
   ([ADR-0039](0039-contract-validator-and-versioning.md) decision 5). For a Planner result, `deliver.py` writes one line
   directly under the heading, after its own push: `Plan commit: <40 hex characters>`, the head of the plan branch. The
   line is engine text, not part of the validated block. An agent whose body contains a line of that form is refused, and
   a reader takes only the line under the heading of a comment authored by the engine's bot. The approval and the review
   gate bind to it (the head of the plan pull request must equal the plan commit when `ready-for-dev` is honoured, and
   again before the Reviewer) in the layered use case, because the legacy orchestrator is not extended
   ([ADR-0035](0035-layered-dotnet-app.md) decision 3). Before that, `deliver.py` refuses to apply a Coder patch if the
   plan branch head is neither the plan commit nor a descendant of it by this engine's own commits. The legacy readers
   skip the line: they read the heading and the first `yaml` fence.
   *(2026-12-01: the Reviewer part is clarified by [ADR-0048](0048-reviewer-binds-to-plan-commit-by-descent.md): descent through the engine's own commits, not strict equality.)*
8. **Authority is unchanged.** The block has no field that names a label, a destination or an approval. The contract
   already refuses such keys. A valid block is a claim about the work, not permission (invariant 3).

## Implementation steps (each its own pull request, each green on the tests)

1. Contract fixtures for the JSON block and the canonical comment (no behaviour change).
2. `deliver.py`: extract, validate, canonicalise, generate the YAML fence. Python tests with the injection and
   ambiguous-YAML corpus, including the cases ADR-0045 listed.
3. Agent specs and `runtime/context.md` describe the JSON block. This changes what the agents are asked to write, so it
   needs a sandbox run on GitHub before it is relied on.
4. Domain/Infrastructure reader of the JSON fence, next to the YAML adapter.
5. Plan binding in the layered approval and review use cases (with the Application ports of ADR-0046).

## Alternatives

- **A separate `result.json` artifact (option (b)).** Rejected by the owner. The orchestrator rebuilds state from the
  bot's comments, so it would need the artifact or a copy of it.
- **JSON only, with every reader switched at once.** Rejected: it needs a change to `orchestrate.cs`, which ADR-0035
  forbids, and one unreviewable pull request.
- **Keep YAML and harden the readers (ADR-0044, ADR-0045).** Superseded by ADR-0046.
- **Let the agent write both fences.** Rejected: two fences from the same author can disagree, and the YAML would still
  be agent text read by regex.

## Consequences

- Agent-controlled text is parsed once, by a JSON parser, at delivery. The regex readers only ever see text the engine
  wrote in a fixed shape, so a reader disagreement on agent text can no longer change the scope.
- The agent's `paths` are limited to a safe character set. A plan that needs an unusual file name is refused and must
  be replanned (or the name renamed). Fixed by the owner if this is too strict.
- [ADR-0043](0043-count-not-integer-refused.md) R1 is covered by the schema (`integer`, `minimum: 0`).
- The comment is longer (two fences). The human approver still reads the Markdown body and the YAML summary.
- Existing in-flight requests keep working through the legacy path.

## To verify

1. That the agents (Claude Code on the models the router picks) reliably write one valid JSON block. This needs real
   runs, and the failure mode is a `blocked` result, not a wrong one.
2. That the legacy readers skip the JSON fence in every reader (`orchestrate.cs`, `orchestrate.py`, `agent_yaml.py`,
   `fetch_request.py`, `build_status.py`, `deliver.py`'s status reader). Checked by the parity corpus, not by reading.
3. That the plan branch head is available to `deliver.py` after its push and stable until the approval (a push by a
   person to the plan branch is the case the binding exists for).
4. The safe character set of decision 4, against the paths of the real targets.
