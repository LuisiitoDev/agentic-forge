# Adapter Refusals: read agent result YAML unambiguously (SPEC-004 D6 to D9)

**Status**: Draft, for owner approval ([Constitution Principle XII](../../.specify/memory/constitution.md))

## Purpose

Specify the four refusals that the Infrastructure adapter must make when it turns an agent's Markdown YAML into the
AgentResult JSON that [SPEC-004](../004-contracts-v1/plan.md) defines. The owner decided these on 2026-12-01 (D6 to D9).
Each refusal changes what the Python reference does today, so each is a deliberate deviation. It needs owner approval and
its own ADR before any code (Principle XII): ADR-0043 for R1, and ADR-0045 for R2 to R4. R5 to R8 are proposed in ADR-0045
and are not in this spec yet. This spec does not change the Python, the workflows or the contract.

## Current Python behavior (the reference)

All four readers are in `.github/forge/orchestrate.py` at `main`, and one more in `.github/forge/claude/deliver.py`:

- `yaml_field`, line 80: removes one leading and one trailing `"` independently (B-YAML-012).
- `yaml_nested`, line 90: keeps quotes; `as_count` then reads a quoted count as 0 (B-YAML-017).
- `yaml_list`, line 112: splits a flow list on every comma, quoted or not (line 125; B-YAML-023). The first `key:` line
  wins (B-YAML-025).
- `as_count`, line 151: returns the integer for `[0-9]+` and **0 for anything else**, including `"3"`, `x1`, `-1` and
  `3 ` (B-YAML-028).
- Counts are read at lines 524 and 526 (`tasks.app` and `tasks.infra`).
- `yaml_status` in `deliver.py`, line 53: removes **every** `"` and surrounding spaces from `status:` (line 64; B-YAML-030).
  It is a second reader of the same `status:` line.

An unreadable count never raises a model tier, and a tasks block written as a list reads as 0 tasks (probe `ends_at_next_key`
and D9 in the SPEC-004 plan).

## Refusals

Each refusal is raised before the Application sees the result. The result is then treated as unreadable: the request is
blocked with a reason, and nothing is published (Principle IV, fail closed). No refusal reads the value as 0, as empty, or
as the Python reader does.

| # | Owner decision | Input the adapter refuses | Python today | Refusal reason |
|---|---|---|---|---|
| R1 | D6 | A count (`tasks.app`, `tasks.infra`, `blocking`, `advisory`) that is not a plain non-negative integer: quoted (`"3"`), with spaces (`3 `), signed (`-1`), non-digit (`x1`), or empty | 0 (`as_count`, B-YAML-028) | `count-not-integer` |
| R2 | D7 | A scalar whose quotes are not one matched pair of double quotes (for example `"x`, `x"`, `'x'`), or a `status:` value that the two readers would read differently | `yaml_field` and `yaml_status` disagree (B-YAML-012, B-YAML-030) | `quoting-ambiguous` |
| R3 | D8 | A flow list containing a quoted comma (`["a,b", c]`), or a `key:` that appears twice at the same level | comma split inside quotes (B-YAML-023); first key wins (B-YAML-025) | `flow-list-ambiguous` or `duplicate-key` |
| R4 | D9 | `tasks:` written as a list, or any value under `tasks` that is not a mapping | 0 tasks (`ends_at_next_key` probe) | `tasks-not-a-mapping` |

## Acceptance tests

Each test must fail on a payload the Python accepts or reads as 0, and pass with the refusal. Each test has one payload, and
each refusal is a separate test.

1. R1: a result with `tasks: {app: "3"}` is refused with `count-not-integer` at the `app` count. The same result with `app: 3`
   is accepted.
2. R2: a `status: "complete` (one quote) is refused with `quoting-ambiguous`. `status: "complete"` (matched pair) is read
   as `complete`.
3. R3: a flow list `paths: ["a,b", c]` is refused with `flow-list-ambiguous`. A duplicate `paths:` line is refused with
   `duplicate-key`.
4. R4: `tasks:` followed by a `- app` list is refused with `tasks-not-a-mapping`, not read as 0 tasks.

Tests live in the adapter's test project, which does not exist yet. None of them runs against GitHub or a model.

## Parity impact

Each refusal is a deliberate deviation. The Python keeps its current behavior until an approved change is implemented, and
this spec does not change it. The deviation for each refusal is recorded in ADR-0043 (R1) or ADR-0045 (R2 to R4) before implementation. The .NET adapter
has no parity claim for R1 to R4, because it is not written yet.

## Approval and implementation boundary

This document specifies behavior only. No source, workflow, Python or test change is part of this spec. The four refusals
need owner approval and their accepted ADRs (ADR-0043 for R1, ADR-0045 for R2 to R4) before implementation.
