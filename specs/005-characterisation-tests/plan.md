# Implementation Plan: Characterisation Tests (SPEC-005)

**Spec**: [spec.md](spec.md) | **Tasks**: [tasks.md](tasks.md)

## Approach

- Each test runs the reference Python, not the working tree. The working tree differs from `470a3f9` in
  `claude/choose_model.py`, `claude/deliver.py`, `preflight.py` and two workflows, so `test_char_snapshot.py`
  exports the `.github/forge` and `.github/workflows` trees of `470a3f9` with `git archive` into a temporary
  directory once per run. Tests execute scripts from that snapshot and read workflow text from it.
- The fake `gh` in `.github/forge/tests/bin/` is used unchanged; its path comes from `harness.py`.
- Tests are `unittest` classes, one module per area, named `test_char_<area>.py`.
- Modules import helpers from `harness.py` (`FakeHub`, `cm`, `result`, `planp`, `ORCH_ENV`, `BOT`) and do not
  edit it. The owner's uncommitted edits to `harness.py`, `run.py` and the existing test modules are left alone:
  `run.py` discovers `test_*.py`, so the new modules run without a change to it.
- `OrchestratorHub` in the working-tree `harness.py` runs `orchestrate.cs`; the new modules do not use it. They
  call `FakeHub.script` with the snapshot path of `orchestrate.py`.
- Rows that need a fake `gh` route the fake does not have (for example `run list` for the dashboard) get a
  temporary `gh` shim written inside the test's own temporary directory, placed first on `PATH`.

## Files

| File | Change |
|---|---|
| `.github/forge/tests/test_char_snapshot.py` | new: `470a3f9` snapshot helper and its own sanity test |
| `.github/forge/tests/test_char_orchestrator.py` | new: ORCH rows |
| `.github/forge/tests/test_char_intake.py` | new: INTK rows |
| `.github/forge/tests/test_char_workflows.py` | new: WF-ORCH, WF-INTK, WF-DLV rows |
| `.github/forge/tests/test_char_yaml.py` | new: YAML rows |
| `.github/forge/tests/test_char_preflight.py` | new: PRE rows |
| `.github/forge/tests/test_char_dashboard.py` | new: DASH rows |
| `.github/forge/tests/test_char_delivery.py` | new: DLV, VAL, GRD rows |
| `.github/forge/tests/test_char_agents.py` | new: AGT rows |
| `.github/forge/tests/test_char_legacy.py` | new: LEG rows |
| `specs/005-characterisation-tests/*` | this folder |

No other file is written. Nothing is committed.

## Constitution check

- XII: the Python at `470a3f9` is the behavioural source of truth; the tests pin it before any port.
- XIII: tests are deterministic, use the fake `gh` and no live model or GitHub; exit codes are asserted where the
  register names them.
