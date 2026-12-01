# Plan: SPEC-004 Contracts v1

**Branch**: `feature/csharp-intake-orchestrate` | **Status**: draft for owner review | **Tracking**: Jira ME-18
**Input**: the owner's SPEC-004 brief (contracts v1 in `src/AgenticForge.Domain/Contracts`), constitution Principles VIII to XIII,
[ADR-0035](../../docs/decisions/0035-layered-dotnet-app.md), [layering](../../docs/architecture/layering.md),
the behavioural baseline at `470a3f9` ([20-agent-pipeline](../001-behavioural-baseline/baseline/20-agent-pipeline.md),
[21-validation-delivery](../001-behavioural-baseline/baseline/21-validation-delivery.md),
[30-support](../001-behavioural-baseline/baseline/30-support.md) B-YAML rows) and the agent specs in `.github/forge/agents/`.

> **Amended by [ADR-0037](../../docs/decisions/0037-contracts-in-domain.md):** the contracts are a namespace of
> `AgenticForge.Domain` (folder `src/AgenticForge.Domain/Contracts/`), not a separate project. Paths below reflect that.

## Summary

`AgenticForge.Domain.Contracts` gets two versioned payload contracts, **AgentResult v1** and **ChangeSet v1**, each a JSON Schema
embedded in the assembly and checked by a small validator that this project owns. Each contract carries a schema id with its
major version and a `contractVersion`; a version this reader does not support is refused, never guessed. The contracts
take the normalised JSON form. The adapter that turns the agents' Markdown YAML into that JSON is Infrastructure and is not
part of this spec. Nothing here reads Domain or Application, grants any permission, or calls GitHub or a model.

Principle X asks for a versioned JSON Schema per boundary; Principle XII asks that the Python stay authoritative until parity
is shown. Where the agent specs, the Python reader and the orchestrator disagree, this plan lists the difference
(the disagreement table below) and does not pick silently.

## Decision (a): which contracts are in v1

| Contract | v1 | Why |
|---|---|---|
| **AgentResult** (`agentic-forge/agent-result/1`) | yes | Crosses the agent-to-engine boundary on every run (Principle X). The four agent specs define its fields exactly. |
| **ChangeSet** (`agentic-forge/change-set/1`) | yes | Crosses the agent-to-deliver boundary (`names.txt` and `changes.patch`, B-DLV-025). The validator's input is fully specified. |
| WorkflowRequest | no, deferred | Today a request is `target` and `issue` plus `thread`, `pr` and `ref`, all dispatch inputs (B-WF-AGT-001). They are already typed by the workflows, and Principle X says dispatch inputs stay accepted as they are. A versioned request type adds nothing until an Application use case needs one. Revisit with the intake port. |
| ApprovedPlan | no, deferred | Approval is a Governance decision from facts the engine gathers (Principle XI, ADR-0012). A plan's `paths` are already carried by the Planner AgentResult. A separate ApprovedPlan contract would invite "a valid plan payload is an approved plan", the mistake Principle XI forbids. Specify it with the Governance port. |
| ReviewEvidence | no, deferred | The Reviewer's verdict is in AgentResult. Evidence (CI runs, code-scanning alerts) comes from GitHub through an adapter that is not specified yet (B-AGT-032 and the Reviewer spec). Its shape depends on that adapter. |

## Decision (b): how schemas are validated

**Chosen: a small validator for the subset the contracts use, owned by this project, with its own tests. No new package.**

Keywords supported (anything else is refused when the schema is read, never ignored):

| Group | Keywords |
|---|---|
| Structure | `type`, `properties`, `required`, `additionalProperties` (only `false` or `true`), `items`, `allOf` |
| Values | `const`, `enum`, `pattern`, `minLength`, `minItems`, `minimum` |
| Conditions | `if`, `then` (no `else`, no `not`) |
| Annotations (no effect) | `$schema`, `$id`, `title`, `description`, `$comment` |

Why this is safe enough:
- The subset is 15 keywords and two annotation keys. Every keyword has a test that proves it constrains, and tests that
  prove the constraints the contracts depend on (`$` not matching before a trailing newline, code-point `minLength`,
  duplicate keys refused, unexpected fields reported at their JSON Pointer, pattern compile errors refused).
- Fail closed: a schema with `$ref`, `oneOf`, `anyOf`, `not`, `format` or `unevaluatedProperties` is refused when read
  (`SchemaSubsetTests`). A constraint can never be silently dropped.
- The output is fully determined by the schema and the payload: no network, no clock, no reflection.

Alternatives considered:

| Alternative | Cost | Why not chosen now |
|---|---|---|
| A maintained JSON Schema package (for example JsonSchema.Net, draft 2020-12) | A runtime dependency in `src/` (Principle XIII requires a written justification and a `layering.md` row). It brings the whole draft, `$ref` resolution and format handling, and its transitive packages must be reviewed. A copy of `jsonschema.net` is in this machine's NuGet cache, but it was not added: the cache is not a reason to depend on it. Its exact dependency closure is **To verify**. | The subset is small and fully tested, and the package would add surface the contracts do not use. |
| NJsonSchema or a Newtonsoft-based validator | Code generation or an extra JSON stack (`src/` uses System.Text.Json). | Wrong direction for a validator. |
| Hand-written validation in C# code only | Rules move out of the schema and into code, so the schema stops being the contract. | Principle X calls for a versioned JSON Schema. |

**Revisit if** a contract needs `$ref`/`$defs` reuse, `oneOf`, or `unevaluatedProperties`. The first change to the subset
is then an amendment to this plan, and a package decision goes to `layering.md`.

No package was added, so `docs/architecture/layering.md` is unchanged. Principle VII asks for an ADR when a decision is
made; the validator choice and the versioning rule in (c) are decisions and need one. An ADR is outside this scope and is
flagged in the report.

## Decision (c): versioning

- **Schema id** is the contract name and major version: `agentic-forge/agent-result/1`, `agentic-forge/change-set/1`.
  Each payload carries `"schema"` (a `const` of its id) and `"contractVersion"` (a `const` of `"1.0"`).
- **Supported version** is exactly `1.0`. A payload with any other `contractVersion` (`2.0`, `1.1`, `0.9`, or a number) is refused
  with one error, `unsupported-version` at `/contractVersion`, before the schema is consulted. No other rule is judged, so
  nothing is read under another version's rules.
- **Minor versions** are refused until the reader lists them. A `1.1` reader may add optional fields, but the validator's
  `additionalProperties: false` would refuse them anyway, so accepting `1.1` silently would be a guess. Adding a minor
  version means a new schema file and a new `SupportedVersion` entry, reviewed like any contract change.
- **Major change** means a new id (`/2`) and a new schema file. Version 1 is kept while it is still read (Principle X: baseline
  contracts stay accepted until a versioned replacement is approved).

## Decision (d): where the schemas live and how they are checked

- Schemas: `src/AgenticForge.Domain/Contracts/Schemas/*.schema.json`, embedded resources (`LogicalName` is the file name). They
  are read by `Contracts.AgentResultV1` and `Contracts.ChangeSetV1`. Reading a schema checks that it is inside the subset
  and that its `$id` matches the contract id.
- Documentation: [contracts/agent-result.v1.md](contracts/agent-result.v1.md) and [contracts/change-set.v1.md](contracts/change-set.v1.md).
- Examples: `examples/` in this folder. They are the **single source** of the test fixtures: `tests/AgenticForge.UnitTest/Contracts`
  links them into its output (`Content Include="..\..\specs\004-contracts-v1\examples\**\*.json"`), so the documented
  examples and the tested examples cannot drift.
- Both directions: the same `Validate` call is for reading a payload in and for checking one before it is written out.
  Application or Infrastructure calls it at each boundary (Principle X).

## Design rules applied to both contracts

1. **No provider field.** Nothing names a Claude model, a tool, a CLI flag or an AWF setting. `build` and `tests` are the
   agent's own statement of an outcome, not a tool name.
2. **No Domain or Application type.** Contracts reference no project (AR-03). Mapping to models is Infrastructure's job.
3. **A payload claim is not a fact.** `agent`, `plan_dir`, the `build` and `tests` values and the reviewer counts are
   what the agent says. The consumer checks them against dispatch facts and its own gathered evidence (Principles II and XI).
   The ChangeSet carries **no** agent, issue or scope at all: those come from the dispatch inputs and the approved plan
   (ADR-0030), so an agent cannot smuggle a scope in (`smuggled-allowed-scope.json` is refused).
4. **A valid contract is not an authorisation.** The ChangeSet `structurally-valid-but-refused.json` example names a
   `.github` path and is **valid** here. Refusing it is validation's job (B-VAL-007), not the contract's. No code in this
   project decides whether an operation is allowed.
5. **Labels and approval are unrepresentable.** No `labels`, `approved`, `target` or `issue` is allowed in an AgentResult
   (Principles I and II). A status that means approval (`approved`) is not in any role's enum.
6. **Unexpected fields are refused**, at every object (`additionalProperties: false`). Principle X allows that where a contract forbids them,
   and it stops a field being smuggled through a field the reader ignores.

## Field decisions (AgentResult v1)

**Superseded by decision D1** (owner, 2026-12-01, [ADR-0042](../../docs/decisions/0042-agent-result-required-fields.md)): the
required set is the envelope, `status`, and a planner's `paths` and `tasks.app`. The table below is the strict proposal that
D1 replaced; the "Required" column shows the D1 position where it changed. Conditional rules come from the body-by-status rules.

| Field | Roles | Required | Type and rule | Source |
|---|---|---|---|---|
| `schema`, `contractVersion`, `agent`, `status`, `body` | all | yes | consts; agent enum; status string narrowed per role; body string | all specs; `body` is the Markdown after the fence |
| `type` | BA, Planner | no (D1) | `feature` or `bug` when present | ba.md and planner.md templates |
| `plan_dir` | Planner | no (D1) | `^\.forge/requests/[0-9]+/$` when present | planner.md template; a claim the consumer checks against the issue |
| `tasks.app` | Planner | yes | integer >= 0 | planner.md template |
| `tasks.infra` | Planner | no | integer >= 0 | **not in the spec template**: see D3 |
| `paths` | Planner | yes | array of non-blank strings; **at least one when `ready-for-review`** | planner.md step 5 ("A plan without paths is not approved") |
| `tasks_done`, `tasks_not_done` | Coder | no (D1) | arrays of non-blank strings when present | coder.md template |
| `build`, `tests` | Coder, Reviewer | no (D1) | `passed`, `failed`, `not-run` when present | coder.md, reviewer.md templates |
| `verdict` | Reviewer | no (D1) | `pass`, `changes-requested`, `blocked` when present | reviewer.md template (same value as status) |
| `blocking`, `advisory` | Reviewer | no (D1) | integer >= 0 when present | reviewer.md template |

Status per role (narrowed by `if`/`then`): BA `complete | needs-clarification | blocked`; Planner
`ready-for-review | needs-clarification | blocked`; Coder `ready-for-review | blocked`; Reviewer
`pass | changes-requested | blocked`. These match the orchestrator's mapping (`ba/complete`, `planner/ready-for-review`,
`coder/ready-for-review`, `reviewer/pass`, `reviewer/changes-requested`, `blocked`, `needs-clarification`), and the Coder
never reports `needs-clarification`, which the orchestrator does not map for Coder.

Not in v1, on purpose: per-role forbidding of other roles' fields (a BA payload can carry `paths` and still be valid). The
readers ignore it for BA, so it has no effect; it costs an extra `not`/`anyOf` the subset does not have.

## Field decisions (ChangeSet v1)

| Field | Required | Type and rule | Source |
|---|---|---|---|
| `schema`, `contractVersion` | yes | consts | as above |
| `paths` | yes | array of non-blank strings; an empty array means no change | `names.txt` (B-DLV-025, B-AGT-020) |
| `patch` | yes | string; an empty string means no change | `changes.patch`; bytes decoded as UTF-8 with replacement (B-VAL-018) |

Size limits (500 paths, 5 MiB patch, 60,000-byte result) and path safety (`..`, `.git`, `.github`, `.forge`, symlink and
submodule modes, invisible characters, credentials) are **validation rules** (B-VAL-001 to B-VAL-016, B-DLV-020), not
contract rules, so they can change without a contract version change.

## Versioning and error shape

`ContractError(Location, Code, Message)`: `Location` is a JSON Pointer (RFC 6901) into the payload, empty for the whole
payload. Codes: `invalid-json`, `unsupported-version`, `required`, `type`, `enum`, `const`, `pattern`, `minLength`,
`minItems`, `minimum`, `additionalProperties`, `duplicate`. Identical reasons reached through `allOf` and `if`/`then` are
reported once.

## 6. Where the readers and the specs disagree

Nothing below was resolved silently. The contract takes the position shown; each item needs the owner's decision before the
adapter is written, because each changes which results the pipeline accepts.

| # | Difference | Evidence | Contract v1 position | Owner decision needed |
|---|---|---|---|---|
| **D1** | **Required fields.** The Python reader treats an absent field as empty (`""`, `[]`, `0`), so a result without `blocking`, `build` or `type` is accepted today. The agent specs say "use exactly this shape". Principle X also says baseline results **MUST keep being accepted** until a versioned replacement is approved. | B-YAML-013, B-YAML-019; `as_count` returns 0 | Strict: the template fields are required in every status. This is the versioned replacement, so it needs approval. | **Decided 2026-12-01: lenient** (only fields a consumer reads are required: `status`, and for Planner `paths` and `tasks.app`), see [ADR-0042](../../docs/decisions/0042-agent-result-required-fields.md). The adapter's behaviour follows from this choice. |
| **D2** | **Unknown keys.** The readers ignore unknown YAML keys; the contract refuses them. | `yaml_field` and `yaml_nested` look up named keys only | Refused (Principles I, II, X). | Confirm. The adapter will reject a result with an extra key that the Python accepts. |
| **D3** | **`tasks.infra`.** The Planner template has no `infra` key and says infrastructure is not planned. The Python reader reads it, and the orchestrator refuses a plan with `infra > 0` (orchestrate.py 524-528 at `470a3f9`). The golden case uses `infra: 1`. | planner.md; orchestrate.py | Accepted as an optional count, so the golden case stays valid. The refusal is Application's decision. | Confirm the key stays in v1, or remove it and reject the golden case's shape. |
| **D4** | **Cross-field rules in the specs that no reader enforces.** Coder `build` or `tests` not `passed` must mean `blocked`. Reviewer `pass` needs `blocking: 0` and passing build and tests. `verdict` equals `status`. The heading's status equals the YAML status (`deliver` checks only the heading's shape). | coder.md, reviewer.md; B-DLV-019; the orchestrator maps `reviewer/pass` without checking counts | Not encoded. The Python does not enforce them either, and encoding them would pick the spec over the reader. | Yes: enforce in the contract, in Application, or leave as advice. |
| **D5** | **Blank paths and empty lists.** The orchestrator refuses a plan whose paths are all blank (`if p.strip()`), so it treats whitespace as empty. `validate_changes.py` skips only truly empty entries (B-VAL-004), so it ignores blanks rather than refusing. The contract refuses blank entries, and refuses `paths: []` for `ready-for-review`. A plan with `app: 0` is accepted by the contract; the orchestrator fails the stage. | B-VAL-004; orchestrate.py "declares no paths"; B-YAML-024 | Refused in both places, at the contract layer. The pipeline's outcome is the same (not approved), but the refusal happens earlier. | Confirm that a contract-level refusal of blank and empty paths is acceptable. |
| **D6** | **Counts given as text.** `app: "3"` reads as **0** (verified: `as_count('"3"') == 0`), and `app: x1` reads as 0. An unreadable count never raises a tier (B-YAML-017, B-YAML-028). | probe (see below) | The contract requires an integer, so the adapter must refuse these, not convert them to 0. | Confirm the adapter refuses; the Python's 0 is an unsafe default that the new code must not copy. |
| **D7** | **Quote stripping differs between the Python readers.** `yaml_field` strips one leading and one trailing `"`; `deliver.yaml_status` strips every `"` and surrounding spaces (B-YAML-030); `_scalar` strips a matching pair; `yaml_nested` keeps quotes. | B-YAML-012, B-YAML-017, B-YAML-030 | Not applicable: the contract takes JSON strings. The golden `status: "complete"` reads as `complete` in both readers, so that case agrees. | The adapter must pick one normalisation and test it against the shared corpus. |
| **D8** | **Flow lists and duplicate keys.** A flow list splits on every comma, including inside quotes (`["a,b", c]`). The first duplicate key wins. | B-YAML-023, B-YAML-025 | Duplicate keys in JSON are refused. A quoted comma cannot be represented faithfully. | The adapter refuses a flow list with quotes containing commas, and refuses duplicates. |
| **D9** | **Shape of `tasks`.** `tasks:` written as a list reads as 0 tasks (the `ends at next key` golden source has a sibling `tasks:` list). | probe: `ends_at_next_key` | `tasks` must be an object. | The adapter rejects a list-shaped `tasks`. |
| **D10** | **Blank changed-path entries.** `names.txt` blank lines are ignored by the validator (B-VAL-004). The ChangeSet refuses them (`empty-path-entry.json`). | B-VAL-004 | Refused. | Confirm (this is the same point as D5, for the ChangeSet). |
| **D11** | **Who supplies `agent` and `issue`.** The validator takes them as arguments and rejects a bad issue with `bad issue` (B-VAL-003). The ChangeSet carries neither. | B-VAL-003 | Not in the payload. The consumer passes the dispatch values and checks the issue format there. | None; recorded so the validation reason text is not mistaken for a contract error. |

Probe output (the working-tree `agent_yaml.py` on the golden bodies, run with `python3 -I`):

```text
planner_fields   | status='ready-for-review' app='3' infra='1' paths=['src/a.cs']
quoted_status    | status='complete'        app=''  infra=''  paths=[]
no_block         | status=''                app=''  infra=''  paths=[]
no_tasks         | status='ready-for-review' app='' infra=''  paths=[]
scoped_parent    | status='x'               app=''  infra='2' paths=[]
ends_at_next_key | status=''                app=''  infra=''  paths=['a']
absent           | status='x'               app=''  infra=''  paths=[]
flow_list        | status=''                app=''  infra=''  paths=['a','b c']
empty_flow       | status=''                app=''  infra=''  paths=[]
scalar           | status=''                app=''  infra=''  paths=None
nested_map       | status=''                app=''  infra=''  paths=None
count_x1         | status=''                app='x1' infra=''  paths=[]
count_quoted     | status=''                app='"3"' infra=''  paths=[]   as_count(app)=0
```

## Golden cases used

Source: `git show 470a3f9:.github/forge/tests/test_orchestrate_parse.py` (`Parse` class), unless marked *synthetic*
(written from the agent spec's output template, for statuses the golden cases do not cover) or *B-row* (from the baseline
row, not a golden test). Each fixture is in `examples/`.

| Fixture | Source case (test, YAML case) | Expected | Note |
|---|---|---|---|
| `agent-result/valid/golden-planner-ready.json` | `test_planner_fields`, PLANNER body | valid | `infra: 1` accepted (D3) |
| `agent-result/valid/golden-ba-quoted-status.json` | `test_quoted_status_and_later_text` | valid | `"complete"` reads as `complete` in both readers |
| `agent-result/valid/golden-planner-paths-basic.json` | `test_lists` "basic" | valid | |
| `agent-result/valid/golden-planner-paths-quotes.json` | `test_lists` "quotes" | valid | |
| `agent-result/valid/golden-planner-paths-comment.json` | `test_lists` "comment" | valid | |
| `agent-result/valid/golden-planner-paths-ends-at-next-key.json` | `test_lists` "ends at next key" | valid | the sibling `tasks:` list is not represented (D9) |
| `agent-result/valid/golden-planner-paths-flow-list.json` | `test_lists` "flow list" | valid | |
| `agent-result/invalid/golden-no-block-no-status.json` | `test_no_block` | invalid, `required` | |
| `agent-result/invalid/golden-no-tasks.json` | `test_no_tasks` | invalid, `required` | |
| `agent-result/invalid/golden-scoped-parent-no-app.json` | `test_scoped_parent` | invalid, `required` at `/tasks` | |
| `agent-result/invalid/golden-paths-absent.json` | `test_lists` "absent" (Python `[]`) | invalid, `required` | |
| `agent-result/invalid/golden-paths-empty-flow.json` | `test_lists` "empty flow list" (Python `[]`) | invalid, `minItems` | D5 |
| `agent-result/invalid/golden-paths-scalar.json` | `test_lists` "scalar is unreadable" (Python `None`) | invalid, `type` | |
| `agent-result/invalid/golden-paths-nested-map.json` | `test_lists` "nested map is unreadable" (Python `None`) | invalid, `type` | |
| `agent-result/invalid/golden-count-not-integer.json` | `test_counts` `x1` (Python 0) | invalid, `type` | D6 |
| `agent-result/invalid/golden-count-quoted.json` | B-YAML-017, `app: "3"` (Python 0) | invalid, `type` | D6, a *B-row* case |

Synthetic valid (from the spec templates): `ba-needs-clarification`, `ba-blocked`, `planner-needs-clarification`,
`planner-blocked`, `coder-ready-for-review`, `coder-blocked`, `reviewer-pass`, `reviewer-changes-requested`,
`reviewer-blocked`. Synthetic valid (ChangeSet, from `validate_changes.py` and B-DLV-024): `planner-first-pass`,
`coder-app-change`, `no-change`, `structurally-valid-but-refused`.

Synthetic invalid: each rule in the field decisions above has at least one, and the `invalid/` folders list them. Examples: `labels-named`
and `approval-claimed` (Principles I and II), `destination-chosen` (II), `unsupported-major-version` and
`unsupported-minor-version`, `wrong-schema-id`, `unknown-agent-infra` (ADR-0023), `status-of-another-role`,
`duplicate-status`, `smuggled-allowed-scope` (ADR-0030), `empty-path-entry`, `plan-dir-escape`.

## Test plan and result

Project: `tests/AgenticForge.UnitTest/Contracts` (xunit, deterministic, no network, no clock, no model). Fixtures are read from
the linked `examples/` folder. Test-only relaxation: `CA1707` (underscored test names) in that project only.

- **Examples**: every valid fixture passes; every invalid fixture is refused; each example folder is non-empty (so a broken link fails loudly).
- **Agent results**: every role accepts each of its own statuses and refuses another role's status; an unknown role; missing
  `status`, `tasks`, `body`; an empty and a blank path; a scalar paths value; a count as text; a `plan_dir` escape; unexpected
  `labels`, `approved`, `target` and keys inside `tasks`; negative counts; a duplicate key reported once; unsupported
  versions (`2.0`, `1.1`, `0.9`, numeric) refused with only the version error; text that is not JSON.
- **Change sets**: a workflow path is structurally valid; no-change is valid; `agent`, `issue` and `allowed` are unexpected
  fields; `patch` null; `paths` as one string; a mismatched schema id.
- **Subset validator**: a schema with any keyword outside the subset is refused when read (14 cases, nested cases
  included); annotations are inert; `$` does not match before a trailing newline; `$` in a class is literal; integers
  reject `3.0` and `"3"`; `minLength` counts code points; unexpected fields and duplicates are reported at the right
  JSON Pointer (with `/` and `~` escaped); `if`/`then` and `allOf` behave; `items` report the index; `const`, `enum`, `minimum`.

Result: `dotnet build tests/AgenticForge.UnitTest -c Release` gives **0 warnings, 0 errors**.
`dotnet test tests/AgenticForge.UnitTest -c Release` gives **151 passed, 0 failed**.
Nothing here has run on GitHub, and no workflow or Python file changed.

## Constitution check

| Principle | How this plan meets it |
|---|---|
| VIII Dependency rule | Contracts references no project (AR-03); no Domain or Application type is named. |
| IX Projects earn their place | No new project; the validator is one subset with a stated responsibility. |
| X Contract-first | Versioned JSON Schemas with documentation and examples; both directions; unsupported version refused; unexpected fields refused; no provider field. |
| XI Valid is not authorised | No authorisation logic; a valid `.github` path is valid here; scope and agent come from outside the payload. |
| I and II Approval and no write access | No `approved`, `labels` or destination in any payload; an agent's status is advice. |
| XII Migration | The Python stays authoritative; the disagreements are listed, not resolved. |
| XIII Justified additions, deterministic tests | No package added; the validator's subset is justified above and tested; the tests need no network. |
| VII Decisions recorded | The validator and versioning decisions need an ADR. Not created here (outside this scope). |

## Decisions (owner, 2026-12-01)

The owner accepted the recommendations below. Items marked **follow-up** change code or docs outside this pass and are not
done yet.

1. **D1, lenient required fields (parity).** Required in every status: `status`. For Planner also `paths` and `tasks.app`.
   Other template fields may be absent and are read as empty, as the Python reads them. This **supersedes** the strict
   field decisions above for those fields. **Done:** the schema, tests and contract doc follow D1 (ME-24, ADR-0042).
2. **D2, unknown keys (parity).** Unknown YAML keys are accepted and ignored, as the Python does. **Follow-up:** the
   schema must allow them, which changes the "Refused" position above.
3. **D3, `tasks.infra` (parity).** It stays in v1 as an optional count. The refusal of infrastructure tasks stays in
   Application.
4. **D4, cross-field rules (advice, parity).** The contract does not enforce them. Application may enforce them later in
   its own spec.
5. **D5 and D10, blank paths and empty lists.** The contract refuses them, as drafted. Accepted.
6. **D6, counts given as text.** The adapter refuses a quoted or non-integer count. It must not read it as 0. **Follow-up:**
   adapter spec (Infrastructure).
7. **D7 to D9, quotes, flow lists, duplicate keys, list-shaped `tasks`.** The adapter refuses each of them. **Follow-up:**
   adapter spec (Infrastructure).
8. **Validator ADR and versioning ADR (Principle VII).** Still to be written. This was not part of the owner's answer and is
   the next open item.
