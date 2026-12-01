# Feature Specification: Solution Skeleton with Architecture Tests

**Feature Branch**: `feature/csharp-intake-orchestrate` (current branch; no new branch created)

**Created**: 2026-11-30

**Status**: Draft

**Input**: User description: "SPEC-002 Solution skeleton + architecture tests: create the layered .NET solution (Domain, Application, Contracts, Infrastructure, Cli and their test projects, plus an architecture-test project) so that a forbidden dependency fails the build. Contains no business logic."

## Clarifications

### Session 2026-11-30

- Q: Where should the new .NET solution live in this repository? → A: At the repository root, with `src/` and `tests/` folders and the solution file at the root.
- Q: How will the finished app be run by workflows later? → A: As a prebuilt, pinned executable published by a build workflow in this repository (chosen and specified in SPEC-012; SPEC-002 adds no workflow).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A forbidden dependency fails the build (Priority: P1)

A contributor, human or agent, who adds a reference or a type usage that breaks the layering (for example the
domain using a GitHub type, or the application referencing infrastructure) is stopped by an automated failure
before the change can be merged.

**Why this priority**: The constitution (Principle VIII) makes the layering enforceable, not conventional.
Everything built afterwards relies on it.

**Independent Test**: Add each forbidden dependency to a scratch copy; the architecture tests fail naming the
rule broken; remove it; they pass.

**Acceptance Scenarios**:

1. **Given** the skeleton, **When** the domain project gains a reference to the application or infrastructure
   project, **Then** the architecture tests fail and name the violated rule.
2. **Given** the skeleton, **When** an application type exposes a GitHub or Claude Code specific type, **Then**
   the architecture tests fail.
3. **Given** the skeleton, **When** two projects reference each other directly or indirectly, **Then** the tests
   fail.
4. **Given** a compliant change, **When** the tests run, **Then** they pass.

---

### User Story 2 - A buildable, empty, correctly layered solution exists (Priority: P1)

An engineer starting the next specification (domain rules, contracts, ports) finds a solution that builds and
tests cleanly, with one project per responsibility, so work starts on logic and not on setup.

**Why this priority**: Every later specification adds code into these projects.

**Independent Test**: From a clean checkout, build and run all tests with one command each; both succeed with no
warnings treated as errors, and no business logic exists in any project.

**Acceptance Scenarios**:

1. **Given** a clean checkout, **When** the solution is built, **Then** it succeeds.
2. **Given** a clean checkout, **When** all tests run, **Then** they pass without a network connection to
   GitHub or any model.
3. **Given** the command-line project, **When** it is run, **Then** it starts, reports its version and exits
   with a defined exit code, and contains no business rule.

---

### User Story 3 - The layering rules are written down and reviewable (Priority: P2)

The owner can read, in one place, what each project is for, what it may reference, and which tests enforce it, so
that adding a project or dependency requires an explicit, justified decision.

**Why this priority**: Principle IX requires a written justification for every project and dependency.

**Independent Test**: For every project and every third-party dependency in the solution, the documentation names
its responsibility or justification.

**Acceptance Scenarios**:

1. **Given** the documentation, **When** the owner reads a project's entry, **Then** they see its
   responsibility, allowed references and the architecture tests that guard it.
2. **Given** a new project or dependency proposed in a later change, **When** it has no written justification,
   **Then** review rejects it.

---

### Edge Cases

- A forbidden dependency introduced indirectly (through a transitive reference or a shared helper) is still
  detected.
- A third-party library type leaking through a public member signature of the application is detected, not only
  a project reference.
- The contracts project referencing domain or application types is detected.
- The command-line project containing a business rule cannot be detected mechanically; it is covered by a
  documented review rule plus a test that the project only references what the composition root needs.
- The build must still pass when a test project is empty at first.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The solution MUST contain projects for Domain, Application, Contracts, Infrastructure and the
  command line, a test project for each of the first four, and a separate architecture-test project; no further
  project MAY be added without a written justification.
- **FR-002**: Project references MUST follow: command line -> infrastructure -> application -> domain; contracts
  references no other project; only the layers that need the contracts reference them, and the application and
  domain MUST NOT use contract types as their internal models.
- **FR-003**: Architecture tests MUST fail the build for: domain referencing application, infrastructure or
  contracts; application referencing infrastructure; any cycle; GitHub or Claude Code specific types in the
  domain or application public surface; serialisation-framework types in the domain; contracts referencing
  domain or application; and the command-line project referencing more than the composition root requires.
- **FR-004**: The skeleton MUST contain no business rules, GitHub calls, process execution or contract
  definitions; only project structure, shared build settings, the command-line entry point and tests.
- **FR-005**: The command-line entry point MUST start, report its version and exit with a defined exit code for
  success and for invalid usage.
- **FR-006**: The solution MUST build and all tests MUST pass from a clean checkout, without access to GitHub or
  to a live model.
- **FR-007**: Shared build settings MUST apply the same language version, nullable checking and warnings policy
  to every project and MUST pin the SDK version.
- **FR-008**: Each project and each third-party dependency MUST have a written responsibility or justification
  in the documentation, and the architecture tests MUST fail if a dependency with no entry is added.
- **FR-009**: The existing Python engine, workflows and tests MUST remain untouched and passing; the skeleton MUST
  NOT be wired into any workflow by this specification.
- **FR-010**: The projects MUST be placed at the repository root (`src/` for the five source projects, `tests/`
  for the test projects and the architecture-test project, the solution file at the root). The solution MUST
  build as a self-contained publishable executable so a later specification can distribute it prebuilt; this
  specification MUST NOT add the build or release workflow.

### Key Entities

- **Project**: a unit of the solution with one responsibility and a list of permitted references.
- **Dependency rule**: a statement of an allowed or forbidden reference or type usage, tied to the test that
  enforces it.
- **Justification**: the written reason a project or third-party dependency exists.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A contributor reproduces a successful build and test run from a clean checkout in under 5 minutes
  on a developer machine, with no network access to GitHub or a model.
- **SC-002**: Each of the 7 forbidden-dependency cases in FR-003 is demonstrated to fail the tests with a
  message naming the rule (7 of 7), and the compliant baseline passes.
- **SC-003**: 100% of projects and third-party dependencies have a written justification.
- **SC-004**: 0 changes to existing Python scripts, workflows or their tests, and the existing test suite result
  is identical before and after.
- **SC-005**: A reviewer new to the repository can state each project's responsibility and permitted references
  after reading the documentation once, with no error on a 7-question check.

## Assumptions

- The constitution (v1.1.0), Principles VIII to XIII, governs this work; the solution targets the current
  long-term .NET SDK already present in the environment.
- Third-party packages are limited to a test framework and an architecture-testing helper unless the plan
  justifies others; the exact packages are chosen in the plan, not here.
- No GitHub Actions workflow is added or changed by this specification; a build-and-test workflow is a later,
  separately approved step (SPEC-012), for a prebuilt pinned executable.
- The previous C# single-file apps are untouched and remain a reference only.
- Documentation of the layering lives with the specification and is later promoted to the repository docs and an
  ADR superseding the single-file decision.
