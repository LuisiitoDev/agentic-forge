# CLI contract (skeleton)

| Invocation | Output (stdout) | Exit code |
|---|---|---|
| `agentic-forge --version` | informational version, one line | 0 |
| `agentic-forge` (no arguments) | usage text on stderr | 2 |
| `agentic-forge <unknown>` | `unknown command` and usage on stderr | 2 |
| unexpected exception | one-line error on stderr, no stack trace with environment values | 1 |

Commands (`intake`, `orchestrate`, `deliver`) are added by later specifications; each keeps the environment-variable
interface of the Python script it replaces (SPEC-001 baseline).
