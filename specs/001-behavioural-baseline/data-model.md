# Data Model: Behavioural Baseline

Records of the deliverable (Markdown tables, not code).

| Record | Fields |
|---|---|
| Component | id, file(s), purpose, inputs (env, args, files, GitHub reads), outputs (files, outputs, comments, labels, dispatches), side effects, exit codes |
| Behaviour | id `B-<COMP>-<nnn>`, trigger, condition, outcome, fail mode (`open`/`closed`/`n/a`), source citation, test (`file::name` or `GAP`), status |
| Test mapping | behaviour id, test file and name at HEAD, or GAP + description of the missing characterisation test |
| Divergence | rule, implementation (file:line), input, result; one row per implementation per input |
| Legacy item | id, what, what depends on it, recommendation (`keep`/`drop`/`change`), reasoning, owner decision (blank until decided) |
| Discrepancy | doc statement (file:line), code fact (file:line), impact |

Uniqueness: behaviour ids are unique and never reused. Every Behaviour has exactly one fail mode and one status.
