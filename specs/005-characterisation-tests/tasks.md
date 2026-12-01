# Tasks: Characterisation Tests (SPEC-005)

**Input**: [spec.md](spec.md), [plan.md](plan.md). Ids are register ids in `40-register.md`. Each task writes one
new module; no existing file is edited.

## Phase 1: Snapshot

- [ ] T001 `.github/forge/tests/test_char_snapshot.py`: export `470a3f9` `.github/forge` and `.github/workflows` to a
  temporary directory; helpers `script(name)`, `workflow(name)`, `snapshot_text(path)`; sanity test.

## Phase 2: Components (each task is one module, one file, independent)

- [ ] T002 Orchestrator, `test_char_orchestrator.py` (24): B-ORCH-001, 004, 007, 008, 009, 010, 014, 019, 024, 041,
  042, 044, 052, 054, 064, 065, 072, 073, 074, 102, 107, 121, 123, 124.
- [ ] T003 Intake, `test_char_intake.py` (12): B-INTK-005, 016, 017, 018, 020, 025, 031, 032, 034, 035, 036, 037.
- [ ] T004 Workflows, `test_char_workflows.py` (20): B-WF-ORCH-002 to 013 and 016 (13); B-WF-INTK-004, 006, 009,
  010, 017 (5); B-WF-DLV-003, 004 (2).
- [ ] T005 YAML reader, `test_char_yaml.py` (13): B-YAML-003, 004, 005, 006, 008, 010, 014, 016, 017, 021, 025,
  030, 031.
- [ ] T006 Preflight, `test_char_preflight.py` (9): B-PRE-002, 011, 015, 018, 021, 029, 030, 033, 036.
- [ ] T007 Dashboard, `test_char_dashboard.py` (15): B-DASH-001 to 011, 013, 014, 017, 018.
- [ ] T008 Delivery and validation, `test_char_delivery.py` (10): B-DLV-001, 002, 004, 018, 020; B-VAL-002, 004,
  006, 017; B-GRD-001.
- [ ] T009 Agents, `test_char_agents.py` (8): B-AGT-007, 014, 018, 029, 030, 031, 032, 033.
- [ ] T010 Legacy, `test_char_legacy.py` (5): B-LEG-001, 007, 017, 019, 020.

## Phase 3: Verify

- [ ] T011 `python3 .github/forge/tests/run.py` passes; report exact counts (existing plus new).
- [ ] T012 Report: covered ids, uncovered ids and reason, behaviours that differ from the register text.

## Not covered (six rows)

Test cell marked `not-verified-here` in the register, so skipped per the SPEC-005 instruction:
B-INTK-019 (partial), B-INTK-030, B-INTK-033, B-WF-INTK-002, B-WF-INTK-008 (runner image), B-WF-INTK-012
(needs a real failing run). Total covered: 122 - 6 = 116.
