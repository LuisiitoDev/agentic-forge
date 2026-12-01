# AgentResult v1: `agentic-forge/agent-result/1`

The normalised form of one agent's result (BA, Planner, Coder, Reviewer). The Infrastructure adapter builds it from the
agent's Markdown heading and YAML fence; the contract sees only JSON. Schema:
[`src/AgenticForge.Domain/Contracts/Schemas/agent-result.v1.schema.json`](../../../src/AgenticForge.Domain/Contracts/Schemas/agent-result.v1.schema.json).
Decisions and the disagreements with the Python reader: [plan.md](../plan.md).

## Envelope (every role)

| Field | Required | Rule |
|---|---|---|
| `schema` | yes | `"agentic-forge/agent-result/1"` |
| `contractVersion` | yes | `"1.0"`. Anything else is refused as `unsupported-version`. |
| `agent` | yes | `ba`, `planner`, `coder` or `reviewer`. The consumer checks it against the dispatch. |
| `status` | yes | Narrowed per role (below). |
| `body` | yes | The Markdown after the YAML fence. Untrusted text; the delivery path cleans it. |

No other top-level field is allowed.

## Per role

| Role | Statuses | Also required |
|---|---|---|
| `ba` | `complete`, `needs-clarification`, `blocked` | none. `type` (`feature` or `bug`) is optional and checked when present |
| `planner` | `ready-for-review`, `needs-clarification`, `blocked` | `tasks` (`app` integer >= 0; `infra` optional), `paths`. Optional: `type` (checked when present), `plan_dir` (`.forge/requests/<n>/`, a claim the consumer checks) |
| `coder` | `ready-for-review`, `blocked` | none. `tasks_done`, `tasks_not_done` (arrays), `build`, `tests` (`passed`, `failed`, `not-run`) are optional and checked when present |
| `reviewer` | `pass`, `changes-requested`, `blocked` | none. `verdict` (same as status), `build`, `tests`, `blocking`, `advisory` (integers >= 0) are optional and checked when present |

A planner with `status: ready-for-review` must list at least one path. Paths are non-blank strings.

The required set follows decision D1 in [specs/004-contracts-v1/plan.md](../plan.md): the envelope, `status`, and a planner's `paths` and `tasks.app`. Other fields may be absent and are read as empty, as the Python reader does.

## Example

```json
{
  "schema": "agentic-forge/agent-result/1",
  "contractVersion": "1.0",
  "agent": "planner",
  "status": "ready-for-review",
  "body": "### Summary\nAdd a greeting endpoint.\n",
  "type": "feature",
  "plan_dir": ".forge/requests/12/",
  "tasks": {"app": 2},
  "paths": ["src/Greeting.cs", "tests/GreetingTests.cs"]
}
```

More examples, valid and invalid, are in [examples/agent-result/](../examples/agent-result/). The golden cases they come from are
listed in [plan.md](../plan.md).

## What the contract does not decide

- **Authority.** A valid result grants nothing. Approval, scope and delivery are decided by the engine from facts it gathered.
- **Consistency across fields.** `verdict` equal to `status`, a Coder `ready-for-review` with `build` failed, and a Reviewer
  `pass` with blocking findings are **not** checked here (disagreement D4 in the plan). The readers do not check them either.
- **Path safety, size limits, hidden text and credentials.** Those are validation rules, applied later.

## Refusals

Every refusal names a JSON Pointer and a code: `invalid-json`, `unsupported-version`, `required`, `type`, `enum`, `const`,
`pattern`, `minLength`, `minItems`, `minimum`, `additionalProperties` (an unexpected field), `duplicate` (a key written twice).
