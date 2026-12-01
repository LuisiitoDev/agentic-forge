# Agent-result YAML adapter: from a result comment to AgentResult v1

**Status**: Approved by the owner on 2026-12-01 ([Constitution Principle XII](../../.specify/memory/constitution.md)).
O1 to O3 are answered with the proposed defaults below. R2 to R4 are still undecided. No plan, tasks or code yet.

**Related**: [SPEC-004](../004-contracts-v1/plan.md) (the contract and decisions D1 to D9),
[SPEC-008](../008-yaml-adapter-refusals/spec.md) (refusals R1 to R4), [ADR-0043](../../docs/decisions/0043-count-not-integer-refused.md)
(R1 accepted), [ADR-0042](../../docs/decisions/0042-agent-result-required-fields.md) (required fields, D1).

## Purpose

Specify the Infrastructure adapter that reads one trusted agent result comment and returns an AgentResult v1 value
([contract](../004-contracts-v1/contracts/agent-result.v1.md)), or a refusal. The Application consumes only that value.
The adapter is the only place where the agents' Markdown and YAML are read.

## Scope

In scope:

- Finding the result's YAML block and its Markdown body.
- Reading the envelope, the role's fields and its lists and counts, as the Python reader does for every input it accepts.
- Returning a refusal, with the reason, for every input the Python reads ambiguously. These are the refusals of SPEC-008.
- Unknown keys. The owner chose to strip them rather than refuse them (SPEC-004 D2, option 1, 2026-12-01). No ADR
  records that yet, and Principle X says an unexpected field MUST be rejected where the contract forbids it. The rule
  is not implemented until an ADR records the choice and settles that conflict (see acceptance 3).

Out of scope:

- Deciding whether a comment is trusted (the engine's bot author and the result heading). That check stays with the
  caller, which passes only trusted comments. See open question O1.
- Approval, scope, delivery and model choice. They use the AgentResult value and are decided elsewhere (Principles I, XI).
- The cross-field rules of the agent specs (for example, a Coder with a failed build). They are advice, not checks
  (SPEC-004 D4).
- Changing the Python. It stays the reference until a change is approved and implemented.

## Inputs and outputs

| | Value |
|---|---|
| Input | The text of one trusted result comment (`body`), its role, and nothing else. No I/O, no clock, no network. |
| Output | Either an AgentResult v1 value (JSON), or a refusal with one code. |
| Side effects | None. |

The adapter is a pure function of its input. The same text always gives the same output (Principle XIII).

## Current Python reading (the reference)

All line numbers are in `.github/forge/orchestrate.py` at `origin/main`.

- `yaml_block`, line 62: the lines of the first fence that starts with ```` ```yaml ````. A fence that does not start at column
  0 opens no block (B-YAML-003). A fence that is never closed runs to the end of the text (B-YAML-006).
- `yaml_field`, line 80: a flat scalar. Removes one leading and one trailing `"` independently.
- `yaml_nested`, line 90: a scalar under a parent key. Keeps quotes and trailing spaces (B-YAML-017).
- `yaml_list`, line 112: a block list (`  - a`) or a flow list (`[a, b]`). The first `key:` line wins (B-YAML-025). A list
  ends at the next top-level key. A value that is neither a list nor `[...]` is unreadable (`None`), not empty.
- `as_count`, line 151: the integer for `[0-9]+`, and 0 for anything else (SPEC-008 cites this as B-YAML-028).
- `result_status`, line 139, and `result_tasks`, line 147: the status and the counts, from the first YAML block.
- `trusted_results`, line 327: the heading `## <Role> result:` (BA, Planner, Coder, Reviewer) of a trusted comment.
- The counts `tasks.app` and `tasks.infra` are read where the decisions use them (lines 524 and 526).

## Mapping

| AgentResult field | Source in the comment | Rule |
|---|---|---|
| `schema` | fixed | `"agentic-forge/agent-result/1"` |
| `contractVersion` | fixed | `"1.0"` |
| `agent` | the heading's role | `ba`, `planner`, `coder`, `reviewer` |
| `status` | `status:` in the YAML block | Required. Narrowed per role by the contract. Quoting is R2. |
| `body` | the Markdown after the YAML fence | Required. Text is untrusted and is not interpreted. |
| `type` | `type:` | Optional. Checked when present. |
| `plan_dir` | `plan_dir:` | Optional (planner). Checked when present. |
| `tasks.app`, `tasks.infra` | `tasks:` nested keys | `app` is required for a planner. Counts are R1 and R4. |
| `paths` | `paths:` list | Required for a planner. Read with `yaml_list`: block or flow form. Flow form with a quoted comma is R3. |
| `tasks_done`, `tasks_not_done` | coder lists | Optional. Checked when present. |
| `build`, `tests` | `build:`, `tests:` | Optional. Checked when present. |
| `verdict`, `blocking`, `advisory` | reviewer keys | Optional. Counts are R1. |
| Any other key | | Pending the D2 ADR (see Scope). |

A field that is absent is absent in the output. The adapter does not invent a default (ADR-0042, consequences).

## Refusals

The adapter raises each refusal of [SPEC-008](../008-yaml-adapter-refusals/spec.md#refusals) before it returns a value.
A refused result is unreadable: the caller blocks the request with the reason and publishes nothing (Principle IV).

| Code | Refusal | Status |
|---|---|---|
| `count-not-integer` | R1: a count that is not `[0-9]+` | Accepted, [ADR-0043](../../docs/decisions/0043-count-not-integer-refused.md). Its Principle X question is recorded in the constitution (2.1.0). |
| `quoting-ambiguous` | R2: a scalar whose quotes are not one matched pair, or a status the two Python readers read differently | Not decided. ADR needed. |
| `flow-list-ambiguous`, `duplicate-key` | R3: a quoted comma in a flow list, or a repeated key | Not decided. ADR needed. |
| `tasks-not-a-mapping` | R4: `tasks:` written as a list, or a non-mapping under `tasks` | Not decided. ADR needed. |

## Acceptance

1. **Parity on accepted inputs.** For every input the Python reads without ambiguity, the adapter's value equals the value
   that the tracked readers give: `orchestrate.py` (`result_status`, `result_tasks`, `yaml_list`, `as_count`) and
   `.github/forge/claude/deliver.py` (`yaml_status`). The cases are the golden cases of SPEC-004 and the characterisation
   rows B-YAML-*. They are checked against the Python, not against memory. `agent_yaml.py` is not tracked on `origin/main`
   and is not a reference.
2. **One refusal, one test.** Each refusal has one payload that the Python accepts or reads as 0, and a test that expects
   the refusal code. R1: `tasks: {app: "3"}` gives `count-not-integer` at `app`; `app: 3` is accepted.
3. **Unknown keys.** Pending the D2 ADR. Once it is accepted, a result with an extra top-level key is accepted and the key
   is absent from the value. Until then, no implementation of this rule.
4. **Determinism.** The same text gives the same value and refusal on every run.
5. **Architecture.** The adapter lives in `AgenticForge.Infrastructure`. The architecture tests (AR-01 to AR-08) stay green.

Tests live in the adapter's test project, which does not exist yet. None of them runs against GitHub or a model.

## Parity impact

The adapter is new code. Its parity with the Python is claimed only for accepted inputs (acceptance 1). Each refusal is a
deviation: the Python reads the same input as 0 or accepts it. Each deviation is listed in its ADR before it is
implemented (SPEC-008, ADR-0043).

## Open questions (answered)

- **O1. Where is the trust check?** Answered: the caller checks the bot author and heading, then passes the body.
  The adapter stays pure (option A).
- **O2. Which role does the heading decide?** Answered: the adapter reads the heading's role, and the caller compares it
  with the dispatch.
- **O3. How much of the body is kept?** Answered: the adapter does not trim the body. The delivery path cleans it.

## Approval and implementation boundary

This document specifies behaviour only. No source, workflow, Python or test change is part of it. The owner approved
this spec and answered O1 to O3 on 2026-12-01. Before the R1 code, a plan and tasks are needed (Spec Kit order). R2 to R4
need their own ADRs before they are built, or they wait.
