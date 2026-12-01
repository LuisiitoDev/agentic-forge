# Feature Specification: Behavioural Baseline of the Python Engine

**Feature Branch**: `feature/csharp-intake-orchestrate` (current branch; no new branch created)

**Created**: 2026-11-30

**Status**: Draft

**Input**: User description: "SPEC-001 Behavioural baseline and inventory of the Python reference: freeze today's behaviour of the Python engine as the migration reference. Documentation only."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Know exactly what the engine does today (Priority: P1)

The project owner, who must defend every architectural decision, needs one reviewable inventory of what each
part of the Python engine accepts, produces and changes, so that the migration to the layered .NET application
can be judged against facts instead of memory or the uncommitted C# port.

**Why this priority**: Every later specification (contracts, domain rules, use cases) depends on this
baseline; without it "behavioural parity" cannot be stated or checked.

**Independent Test**: A reviewer picks any behaviour at random (for example "what happens when the sender of
`ready-for-dev` opened the request") and finds, in the baseline alone, its trigger, outcome, side effects and
the Python file and line that implement it.

**Acceptance Scenarios**:

1. **Given** the baseline, **When** a reviewer looks up a component of the Python engine, **Then** they find its
   inputs, outputs, side effects, failure modes and security boundaries, each pointing to Python source lines.
2. **Given** a label event, an agent result or a delivery input, **When** the reviewer follows the baseline,
   **Then** the resulting labels, comments, dispatches and exit code are stated unambiguously.

---

### User Story 2 - See what is protected by a test and what is not (Priority: P1)

The owner and the engineers who will implement the migration need to know, per behaviour, which existing test
protects it, and which behaviours are protected by none, so that gaps are closed before they are ported.

**Why this priority**: A behaviour with no test can be lost silently in a port. The brief forbids silent loss.

**Independent Test**: Count behaviours in the baseline; each one lists either an existing test (file and test
name) or the marker "GAP"; the GAP list is complete and stands alone as a backlog of characterisation tests.

**Acceptance Scenarios**:

1. **Given** the baseline, **When** a reviewer filters on "GAP", **Then** they get every unprotected behaviour with
   a one-line description of the test that would protect it.
2. **Given** a behaviour mapped to a test, **When** the reviewer opens that test, **Then** it exercises that
   behaviour and not a neighbour of it.

---

### User Story 3 - Decide on legacy and divergent behaviour deliberately (Priority: P2)

The owner needs every legacy path, test-only knob and internal inconsistency listed with a recommendation, so
nothing is dropped or "fixed" implicitly during the migration.

**Why this priority**: Legacy items (an older dispatch path, a fallback for callers pinned to an older engine,
test knobs) and inconsistencies (several differing path-normalisation rules) are where silent changes happen.

**Independent Test**: The legacy and divergence tables each carry a keep, drop or change recommendation with
reasoning, and an empty "owner decision" field the owner can fill in.

**Acceptance Scenarios**:

1. **Given** the legacy table, **When** the owner reads a row, **Then** they see what depends on it, the
   recommendation and the consequence of each choice.
2. **Given** the path-handling comparison, **When** the owner reads it, **Then** every difference between the
   implementations is shown with concrete example inputs and each implementation's result.

---

### Edge Cases

- Behaviour that exists only in workflow files or in the environment variables they set (not in a script) is
  inventoried with the workflow line, not omitted because no Python implements it.
- Behaviour that Python implements by shelling out to an external tool (`gh`, `jq`, `git`) is recorded together
  with the tool's contribution (for example `jq` filters), since the tests exercise them.
- Python files deleted in the working tree (the orchestrator and intake) are read from the last commit (`HEAD`);
  the baseline states the commit it was taken from.
- Where docs and code disagree, the code is the baseline and the disagreement is listed.
- Behaviour that cannot be verified without real GitHub is marked as such, not asserted.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The baseline MUST cover the orchestrator, the intake, the YAML reader, preflight, the status-page
  builder and every script in the agent workflows' directory (model router, agent configuration, request fetch,
  prompt build, change collection, change validation, security guard, delivery), plus the composite action's
  runner script.
- **FR-002**: For every component it MUST list inputs (environment variables, arguments, files, GitHub data),
  outputs (files, outputs, comments, labels, dispatches), side effects and exit codes.
- **FR-003**: For every component it MUST list invariants, failure modes and, for each decision point where data
  is missing or unreadable, whether the behaviour fails open or fails closed.
- **FR-004**: It MUST describe the workflow-level interfaces the scripts rely on: the trigger and input shape of
  each workflow, labels, result-comment format, branch and pull-request naming, run-title convention, tokens and
  their permissions, concurrency, and timeouts.
- **FR-005**: It MUST record the security boundaries (who may act, what each token may do, what an agent may
  read and write, what is validated before publication) as observed in code.
- **FR-006**: It MUST compare every implementation of path normalisation, scope and sensitive-path matching, and
  show the differences with concrete example inputs and each implementation's result.
- **FR-007**: Every recorded behaviour MUST cite the source file and line range, and the commit the Python was
  read from.
- **FR-008**: Every behaviour MUST be mapped to an existing test (file and test name) or flagged GAP with a
  description of the characterisation test that would close it.
- **FR-009**: It MUST list every legacy path, compatibility fallback and test-only knob with what depends on it
  and a keep, drop or change recommendation; the owner's decision is recorded separately and never assumed.
- **FR-010**: It MUST list every place where the documentation disagrees with the code.
- **FR-011**: It MUST NOT change any source file, workflow, test or existing document; its deliverable is new
  documentation under this specification's directory.
- **FR-012**: It MUST treat the Python scripts as the source of truth; the uncommitted C# files MAY be listed as a
  secondary reference but never override the Python.

### Key Entities

- **Component**: a script, workflow or action of the engine, with inputs, outputs, side effects and exit codes.
- **Behaviour**: one observable rule of a component (trigger, condition, outcome), with a stable identifier, a
  source citation and a test mapping.
- **Test mapping**: the link from a behaviour to an existing test, or a GAP with the missing test's description.
- **Divergence**: a place where two implementations of the same rule differ, with example inputs.
- **Legacy item**: behaviour kept only for compatibility or testing, with a recommendation and an owner decision.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of the components named in FR-001 appear in the baseline with their inputs, outputs, side
  effects and exit codes.
- **SC-002**: 100% of recorded behaviours carry a source citation, and a spot check of 20 randomly chosen
  citations by a reviewer finds none that is wrong.
- **SC-003**: 100% of behaviours carry either a named existing test or a GAP entry; the GAP list is reviewed and
  accepted by the owner before the first migration specification is approved.
- **SC-004**: Every divergence between path implementations is shown with at least one example input, and a
  reviewer can reproduce each shown result by running the cited Python.
- **SC-005**: Every legacy item has a recommendation, and zero legacy items are dropped, kept or changed without
  an owner decision recorded.
- **SC-006**: No file outside this specification's directory is modified by this work.

## Assumptions

- The reader is the project owner and engineers migrating the code; they read English technical documentation.
- The baseline is taken from the commit `HEAD` of the current branch for files deleted in the working tree, and
  from the working tree for the rest; the exact commit identifier is recorded in the deliverable.
- Behaviour exercised only on real GitHub is marked "not verified here"; no new live runs are made.
- Existing tests are run to confirm that what the baseline calls "protected" actually passes today; if the suite
  cannot run in the environment, that is stated and the mapping is by reading.
- "Existing tests" means the tests as of `HEAD` (they drive the Python scripts); the working-tree test edits that
  target the uncommitted C# apps are noted separately and are not the mapping source.
- The baseline is a living reference for the migration: later specifications cite its behaviour identifiers.
- The uncommitted C# apps and ADR-0034 are out of scope as behaviour sources; differences between them and the
  Python are noted only as an aid to the parity work.
