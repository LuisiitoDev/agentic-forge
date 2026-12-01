# ChangeSet v1: `agentic-forge/change-set/1`

The changes a writing agent left in its working copy: the changed paths (`names.txt`) and the patch (`changes.patch`).
Schema:
[`src/AgenticForge.Domain/Contracts/Schemas/change-set.v1.schema.json`](../../../src/AgenticForge.Domain/Contracts/Schemas/change-set.v1.schema.json).
Decisions: [plan.md](../plan.md).

## Fields

| Field | Required | Rule |
|---|---|---|
| `schema` | yes | `"agentic-forge/change-set/1"` |
| `contractVersion` | yes | `"1.0"`. Anything else is refused as `unsupported-version`. |
| `paths` | yes | Array of non-blank strings, as `names.txt` lists them. `[]` means no change. |
| `patch` | yes | String: the patch text, UTF-8 (invalid bytes replaced before the payload is built). `""` means no change. |

No other field is allowed. The payload carries **no** `agent`, **no** `issue` and **no** allowed scope. Those come from the
dispatch inputs and from the approved plan (ADR-0030), so an agent cannot name them. A `"allowed"` or `"agent"` key is
refused as an unexpected field.

## Example

```json
{
  "schema": "agentic-forge/change-set/1",
  "contractVersion": "1.0",
  "paths": ["src/a.cs"],
  "patch": "diff --git a/src/a.cs b/src/a.cs\nnew file mode 100644\n--- /dev/null\n+++ b/src/a.cs\n@@ -0,0 +1 @@\n+class A {}\n"
}
```

More examples are in [examples/change-set/](../examples/change-set/).

## What the contract does not decide

- **Whether the change is allowed.** `structurally-valid-but-refused.json` names a `.github` path and is **valid** here:
  refusing it is validation's job (B-VAL-007). A valid change set is not an authorisation (Principle XI).
- **Scope.** The consumer checks each path against the approved plan's paths, and the plan comes from the engine, not from this payload.
- **Size and content.** 500 paths, 5 MiB of patch, symlink and submodule modes, hidden text and credentials are validation rules.
- **Blank entries** are refused here. The Python validator ignores them (B-VAL-004). This is disagreement D10 in the plan.
