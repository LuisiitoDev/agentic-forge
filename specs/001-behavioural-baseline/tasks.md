# Tasks: Behavioural Baseline of the Python Engine

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md)
**Tests**: none requested (documentation deliverable). Verification is in the final phase.
**Owners**: `[C]` Claude agent, `[X]` Codex agent. Each [P] task writes a different file. Output folder: `specs/001-behavioural-baseline/baseline/`. Read deleted Python with `git show HEAD:<path>`. Never edit files outside the spec folder (FR-011). Record behaviours as table rows `B-<COMP>-<nnn> | trigger | condition | outcome | fail mode (open/closed/n/a) | citation path:lines@HEAD | test file::name or GAP | status (protected/GAP/not-verified-here)`.

## Phase 1: Setup

- [x] T001 Create `baseline/` and record the reference commit id (`git rev-parse HEAD`) and method in `baseline/00-index.md` (draft header only)
- [x] T002 Create a throwaway worktree of `HEAD` in the scratchpad, run `python3 .github/forge/tests/run.py` there, and save pass/fail output summary to `baseline/00-index.md` (section "Suite at HEAD"); if it cannot run, state why

## Phase 2: Foundational

- [x] T003 List every Python test module at HEAD with the behaviours it asserts (one line per test function) in `baseline/45-test-catalogue.md`, used by all mapping tasks (`git ls-tree -r HEAD --name-only .github/forge/tests`)

## Phase 3: User Story 1 - Know exactly what the engine does (P1)

**Goal**: components, inputs/outputs/side effects/exit codes, invariants, failure modes, boundaries, with citations.
**Independent test**: pick any behaviour; its trigger, outcome and citation are in one file.

- [x] T010 [P] [US1] [C] Document the orchestrator (`orchestrate.py@HEAD` all of it, plus `forge-orchestrator.yml` resolve and route jobs) in `baseline/10-orchestrator.md` with workflow behaviours as `B-WF-ORCH-nnn` and a section on authority boundaries (human, write access, self-approval, sensitive paths, label-event confirmation): inputs (all env vars), `gh` calls, labels, comments, dispatches, hand-off, exit codes, fail modes
- [x] T011 [P] [US1] [C] Document the intake (`intake.py@HEAD`, `forge-intake.yml`, `templates/forge-caller.yml`) in `baseline/11-intake.md` (workflow behaviours as `B-WF-INTK-nnn`, plus its trust boundary)
- [x] T012 [P] [US1] [X] Document the agent pipeline (`configure_agent`, `fetch_request`, `choose_model`, `build_prompt`, `collect_changes`, `actions/claude-awf/run_claude.py`, `forge-agent-claude.yml` agent job, the four wrapper workflows) in `baseline/20-agent-pipeline.md` (workflow behaviours as `B-WF-AGT-nnn`)
- [x] T013 [P] [US1] [X] Document validation and delivery (`validate_changes`, `guard`, `deliver`, deliver job of `forge-agent-claude.yml`) in `baseline/21-validation-delivery.md` (workflow behaviours as `B-WF-DLV-nnn`), including the security boundaries (tokens, what is published, what is blocked)
- [x] T014 [P] [US1] [C] Document `agent_yaml.py`, `preflight.py`, `dashboard/build_status.py`, `forge-dashboard.yml`, `forge-preflight.yml` in `baseline/30-support.md`

## Phase 4: User Story 2 - What is protected by a test (P1)

**Goal**: every behaviour mapped to a test or GAP.
**Independent test**: filter on GAP gives the full characterisation backlog.

- [x] T020 [US2] [C] Build `baseline/40-register.md` merging the behaviour rows of T010-T014 and T030-T032 into one table with unique ids, and map each to a test from `45-test-catalogue.md` or GAP (depends on T003, T010-T014, T030-T032)
- [x] T021 [US2] [C] Write the GAP list (id, one-line characterisation test to add) at the end of `baseline/40-register.md` and count protected/GAP/not-verified (depends on T020)

## Phase 5: User Story 3 - Legacy and divergent behaviour (P2)

**Goal**: divergences and legacy items with recommendations; owner decision blank.

- [x] T030 [P] [US3] [X] Compare the four path-handling implementations (`orchestrate.py` `norm_path`, `scope_violations_of`, `norm_scope`, `sensitive_hits`, `unapproved_sensitive`; `validate_changes.norm`/`validate`; `choose_model.norm`/`touches_sensitive`; `deliver.plan_paths`) in `baseline/50-path-divergences.md`: run `python3 -I` probes from the scratchpad for at least: `./a/b`, `/a/b`, `a/b/`, `A/B`, `a/../b`, `a//b`, `.hidden`, `..`, `./.github/x`, empty; paste inputs and results
- [x] T031 [P] [US3] [C] List legacy items in `baseline/60-legacy-and-decisions.md` with dependents, recommendation and empty "Owner decision" (each legacy item also gets a `B-LEG-nnn` register row): `repository_dispatch` path, `intake.py` fallback for pinned callers, `FORGE_NOW`, `AWAIT_INTERVAL`, `AWAIT_FIND_TRIES`, `AWAIT_MAX`, `FORGE_MAX_STAGES`, `FORGE_TOKEN_BUDGET`, FORGE_KIND `agent` path, `workflow_run` references, `.forge/config.yml` ignored, any other found
- [x] T032 [P] [US3] [X] List docs-versus-code discrepancies in `baseline/70-doc-code-discrepancies.md` (start with: request-contract lifecycle names, agent-spec `{A}`, safe-outputs/`write_paths`/label-allowlist wording, "build/tests not passed => blocked" not enforced, approval not bound to plan SHA)

## Phase 6: Polish

- [x] T040 [C] Finish `baseline/00-index.md`: commit id, counts, reading guide, links to every file (depends on all)
- [ ] T041 [C] Spot check 20 random register citations with `git show` and fix wrong ones (SC-002); record the sample in `00-index.md`
- [x] T042 [C] Verify FR-011: `git status --short` shows no change outside `specs/001-behavioural-baseline/` attributable to this work (SC-006)
- [ ] T043 [C] Owner review request: present the GAP list and the legacy table for decisions (SC-003, SC-005)

## Dependencies and parallelism

T001 -> T002 -> T003 -> {T010..T014, T030..T032 in parallel} -> T020 -> T021 -> T040 -> T041, T042 -> T043.
Parallel batch A (Claude agents): T010, T011, T014, T031. Parallel batch B (Codex agents): T012, T013, T030, T032.
MVP: T001-T014 and T020 (inventory plus register) deliver User Story 1 and a first mapping.
