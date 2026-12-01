# Research: Behavioural Baseline

| # | Decision | Rationale | Alternatives |
|---|---|---|---|
| R1 | Reference commit is `HEAD` (470a3f9 at planning time) for `orchestrate.py`, `intake.py` and their tests; working tree for untouched files | Those Python files are deleted/edited in the working tree; HEAD is the last consistent Python state | Working tree (contains the C# port) |
| R2 | Behaviour ids `B-<COMP>-<nnn>` (COMP: ORCH, INTK, AGT, VAL, GRD, DLV, YAML, PRE, DASH, WF) | Stable references for later specs and tests | Free-text references |
| R3 | Citation form `path:startLine-endLine@HEAD` | Verifiable by `git show` | Function names only (drift) |
| R4 | Test mapping by reading each test module at HEAD; run the HEAD suite in a throwaway worktree (`git worktree add` under the scratchpad) to confirm it passes | Does not touch the owner's working tree; confirms "protected" | Run in place (would run the C#-targeted edits) |
| R5 | Divergence examples produced with one scratch probe script per implementation family, run with `python3 -I`, outputs pasted in the report | Reproducible (SC-004) | Reasoning by reading only |
| R6 | Behaviours also implemented by workflow shell/YAML (`resolve` job regexes, permissions, timeouts) get `B-WF-*` ids | Edge case in the spec | Omit as "not Python" |
| R7 | Status values: `protected`, `GAP`, `not-verified-here` (needs real GitHub) | Matches FR-008 and Principle VII | Binary |
| R8 | Work split: orchestrator files (10, 11, 40-part) by one author; agent pipeline, validation and delivery (20, 21, 50) by a second; support and legacy (30, 60, 70) by either, merged into `40-register.md` last | Parallel without file conflicts; Codex can take the second set | Single author |
| R9 | The Codex review of the architecture assessment (verifies path differences and approval-not-bound-to-SHA claim) is input to 50 and 70 | Independent check | Skip |

No NEEDS CLARIFICATION remains.
