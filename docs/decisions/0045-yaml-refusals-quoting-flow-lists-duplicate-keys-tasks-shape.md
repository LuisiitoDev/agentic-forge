# ADR-0045: Refuse ambiguous YAML the Python reads silently (R2 to R8)

**Status:** Superseded by [ADR-0046](0046-cut-over-strategy-and-json-result-protocol.md) (the JSON result protocol replaces the YAML adapter hardening). Was: Proposed. Refusals R2 to R8 are not implemented; R1 stays in ADR-0043.

**Related:** SPEC-008 (R2 to R4),
SPEC-004 (owner decisions D7 to D9),
[ADR-0043](0043-count-not-integer-refused.md) (R1; not repeated here),
constitution Principle X.

## Context

This ADR proposes refusals R2, R3 and R4 from SPEC-008, and four more, R5 to R8, found in review of PR #90. R1,
`count-not-integer`, is recorded in [ADR-0043](0043-count-not-integer-refused.md).
The readers port the Python's behaviour on purpose (SPEC-009, acceptance 1), so R5 to R8 change behaviour and are not
fixes to the port. Each refusal rejects a baseline result the Python accepts today. Principle X says:

> Contracts in use today (the result heading and YAML, dispatch inputs) are the v1 baseline and MUST keep being accepted
> until a versioned replacement is approved. A versioned replacement is approved by an accepted ADR that names the rule
> it replaces.

The proposed refusals therefore raise the same unresolved Principle X tension as ADR-0043. This ADR records the deviations
for the owner's decision; it does not resolve that tension or authorize implementation.

## R2 — Ambiguous quoting (`quoting-ambiguous`)

SPEC-008 cites register rows **B-YAML-012** and **B-YAML-030**. Owner decision D7 in SPEC-004 states verbatim:

> The adapter must pick one normalisation and test it against the shared corpus.

The Python `yaml_field` in `.github/forge/orchestrate.py:80-87` removes one leading and one trailing double quote
independently; `result_status` calls it at lines 139-140. SPEC-008 describes the second status reader in
`.github/forge/claude/deliver.py:53-65` as stripping every quote and surrounding spaces, which can disagree with
`yaml_field`.

**Proposed refusal:** refuse a flat scalar (a value read by `yaml_field`, such as `status`, `type`, `plan_dir` or a
count) that contains quote characters which are not exactly one matched pair of double quotes. That includes a
single-quoted value such as `'complete'`. An unquoted scalar is not refused for its quotes. List items are not refused
for their quotes, because `_scalar` strips a matching pair of either kind. Also refuse a `status:` value the two readers
would read differently. All with `quoting-ambiguous`.

**Baseline impact:** results such as `status: "complete` are accepted by the Python after its leading quote is removed;
they would no longer be accepted. A single-quoted flat value such as `status: 'complete'`, which the Python reads as
`'complete'`, would no longer be accepted. A quoted status that the two readers interpret differently would also be
refused.

## R3 — Ambiguous flow lists and duplicate keys (`flow-list-ambiguous`, `duplicate-key`)

SPEC-008 cites register rows **B-YAML-023** and **B-YAML-025**. Owner decision D8 in SPEC-004 states verbatim:

> The adapter refuses a flow list with quotes containing commas, and refuses duplicates.

The Python `yaml_list` in `.github/forge/orchestrate.py:112-135` splits flow-list content on every comma at line 125,
including commas inside quotes. It considers the first matching key at lines 116-118, so a later duplicate is ignored.

**Proposed refusal:** refuse a flow list containing a quoted comma with `flow-list-ambiguous`, and refuse a repeated key
at the same level with `duplicate-key`.

**Baseline impact:** a value such as `paths: ["a,b", c]`, which the Python splits into multiple items, would no longer
be accepted. A result with duplicate `paths:` keys, for which the Python uses the first value, would no longer be accepted.

## R4 — `tasks` is not a mapping (`tasks-not-a-mapping`)

SPEC-008 cites the `ends_at_next_key` probe. Owner decision D9 in SPEC-004 states verbatim:

> The adapter rejects a list-shaped `tasks`.

The Python `yaml_nested` in `.github/forge/orchestrate.py:90-105` only looks for indented child keys beneath `tasks:`;
`result_tasks` calls it at lines 147-148, and `as_count` reads an absent child as zero at lines 151-152. A list-shaped
`tasks` block therefore reads as zero tasks in the `ends_at_next_key` probe.

**Proposed refusal:** refuse `tasks` written as a list, or with any value that is not a mapping, using
`tasks-not-a-mapping`.

**Baseline impact:** a result with a list-shaped `tasks` block, including `tasks:` followed by `- app`, would no longer be
accepted after the Python reads its task count as zero.

## R5 — A key matched at a deeper indent (`nested-key-ambiguous`)

The Python `yaml_nested` (`.github/forge/orchestrate.py:90-102`) accepts a key at any indentation below the parent. It
does not require a direct child. Register row **B-YAML-016**: any deeper indent matches, and the first match wins.
So `tasks:`, `  group:`, `    app: 3` reads `tasks.app` as 3.

**Proposed refusal:** when a matching key under the parent sits at a deeper indent than the parent's direct children,
refuse with `nested-key-ambiguous`.

**Baseline impact:** a result with a grandchild `app` or `infra` key is accepted by the Python and would no longer be
accepted.

## R6 — A comment after the parent key (`parent-comment-ambiguous`)

The Python does not recognise `tasks: # comment` as the parent, because `yaml_nested` only matches a parent line with
nothing after the colon (line 94 and following). Register row **B-YAML-014**: the nested count reads as absent, so the
Python reads zero tasks.

**Proposed refusal:** refuse a `tasks:` line that has a trailing comment and is followed by indented child keys, with
`parent-comment-ambiguous`.

**Baseline impact:** a result with `tasks: # ...` and indented counts is accepted by the Python, which reads zero tasks.

## R7 — Carriage returns in the YAML block (`crlf-line-endings`)

The Python `yaml_block` (`.github/forge/orchestrate.py:62-77`) splits on `"\n"` only, so each line keeps its `"\r"`.
Register row **B-YAML-008**. A `status` value then reads as `ready\r`, which the status check does not match, so the
request is blocked. `yaml_list` strips each item (`_scalar`), so a CRLF `paths` list is read correctly.

**Proposed refusal:** refuse a result whose YAML block contains a carriage return, with `crlf-line-endings`.

**Alternative:** normalise CRLF to LF before reading. That also changes the Python's behaviour, so it is a decision of
the same kind, and it is not preferred here because it would accept a result the Python rejects.

**Baseline impact:** the Python already blocks a CRLF result whose `status` carries a `"\r"`, because `ready\r` does not
match. The refusal changes only the reason for that block. A count with a carriage return, such as `infra: 1\r`, reads
as 0 in the Python, which is the approval risk. R1 (ADR-0043) refuses it, so R7 adds nothing for counts. The case
that changes is a CRLF `paths` list: the Python reads it correctly, and it would no longer be accepted.

## R8 — `#` inside quotes (`quoting-ambiguous`)

The Python `yaml_field` (`orchestrate.py:80-87`) strips only double quotes. `status: 'complete'` keeps its single quotes.
Its comment removal, `\s+#.*$` at line 85, runs before the quote removal and cuts a double-quoted value at a `#` inside the
quotes, so `"a # b"` reads as `a`. `_scalar` (line 105-109) strips single quotes in lists. No register row confirmed for these cases yet.

**Proposed refusal:** one case, with `quoting-ambiguous`. A `#` preceded by whitespace inside a quoted value, in a flat
scalar or in a list item, is refused, because the comment removal cuts the value. Single-quoted values are covered by R2
and are not repeated here.

**Baseline impact:** a double-quoted value with a `#` inside the quotes would be refused. A single-quoted list item such
as `['src/app.cs']` is not affected, because the Python reads it correctly.

## Principle X and open questions

The owner must decide whether these proposed refusals are approved versioned replacements for the baseline behavior
described by Principle X. This ADR does not decide that question. Until the owner accepts this ADR, the Python remains the
behavioral reference and continues to accept or interpret the results described above.

## To verify

- The `deliver.py` status reader behavior and line references above are cited by SPEC-008; this ADR has not independently
  checked that file against `origin/main`.
- Whether real agent results contain any of the R2 to R8 inputs has not been checked.
- R8: no register row was confirmed for single quotes or a `#` inside quotes. Check against the characterisation tests
  before acceptance.
- R5 to R8 line references are from `orchestrate.py` at `origin/main`. The exact line numbers have not been re-checked
  since this edit.
