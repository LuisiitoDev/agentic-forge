# ADR-0049: The engine is a Python package; the .NET migration is abandoned

**Status:** Proposed (owner decision of 2026-12-03 in chat; needs owner acceptance of this text). When accepted it
supersedes [ADR-0035](0035-layered-dotnet-app.md), [ADR-0037](0037-contracts-in-domain.md),
[ADR-0038](0038-three-test-projects.md) and decisions 1, 3, 6 and 7 of
[ADR-0046](0046-cut-over-strategy-and-json-result-protocol.md), and it ends what is left of
[ADR-0034](0034-intake-and-orchestrator-in-csharp.md) (the `.cs` apps still run). Nothing here has run on GitHub.

**Related:** [ADR-0036](0036-traversal-refused-anywhere.md), [ADR-0043](0043-count-not-integer-refused.md),
[ADR-0047](0047-json-result-protocol.md), [ADR-0048](0048-reviewer-binds-to-plan-commit-by-descent.md),
[layering](../architecture/layering.md), [AGENTS.md](../../AGENTS.md) section 4.

## Context

The engine is split over three implementations:

- **What runs.** `forge-intake.yml` and `forge-orchestrator.yml` run `intake.cs` and `orchestrate.cs` with `dotnet run`
  ([ADR-0034](0034-intake-and-orchestrator-in-csharp.md)).
- **The target that never ran.** The layered .NET solution (`AgenticForge.slnx`, [ADR-0035](0035-layered-dotnet-app.md))
  holds the approval, workflow, path and count rules, the JSON result reader, the plan-commit use cases and `gh`
  adapters. No workflow runs it.
- **The rest.** Every other piece is loose Python scripts: delivery, guard, contract validator, preflight, dashboard,
  the agents' scripts. They import each other through `sys.path` edits and file-path loading, and there is no package.
  `contract.py` reads its schemas from the .NET Domain project.

`orchestrate.py` and `intake.py` are stale: they lack the behaviour added in C# since 2026-11-25, which includes
ADR-0036, ADR-0043 and the orchestrator side of ADR-0047 and ADR-0048.

The owner has decided not to finish the .NET migration. The engine is to become one Python project instead.

## Decision

1. **One Python package at the repository root.**
   - `pyproject.toml`, with the code in `src/agentic_forge/` and the tests in `tests/`.
   - The layers are the ones [layering](../architecture/layering.md) already names:
     - `domain`: rules, values and the contracts with their JSON Schemas as package data;
     - `application`: use cases, and ports as `typing.Protocol`;
     - `infrastructure`: result readers, and the `gh` adapter through `subprocess`;
     - `entrypoints`: intake, orchestrate, preflight, dashboard and the agents' scripts.
   - A test with `ast`, needing no package, fails on a forbidden import, such as `domain` importing `infrastructure`.
2. **The runtime uses the standard library only.**
   - The workflows run the code with `PYTHONPATH=<engine>/src python3 -m agentic_forge <command>`. There is no
     `pip install` and no network for packages, so the intake job keeps its `permissions: {}`.
   - pytest, ruff and mypy are development dependencies only.
3. **The behaviour to port is the C# behaviour, not the old Python.**
   - What runs today, `intake.cs` and `orchestrate.cs`, is the reference, together with the rules in
     `src/AgenticForge.*`.
   - ADR-0036 and ADR-0043 stay in force: they are rules, not .NET choices.
   - The old `.py` files are a starting point and are not authoritative.
4. **Parity gate.**
   - `.github/forge/tests/harness.py` gets a second backend (`FORGE_IMPL=py|cs`).
   - A workflow is switched from `dotnet run` to Python only when the black-box suite (fake `gh`) passes on both
     backends.
   - The C# unit tests are translated alongside the rule they cover.
5. **One step per pull request.**
   - Skeleton, harness, one rule area per PR, intake entry point, intake workflow switch, orchestrator entry point,
     orchestrator workflow switch, moves of the existing scripts into the package, schemas, removal of the .NET code,
     and the docs.
   - Moves are kept apart from edits.
6. **Removal.**
   - The removal PR deletes the `.cs` files, the solution and its projects, `setup-dotnet` and the C# backend of the
     harness. Before it can merge, both workflows must have been switched and a sandbox run must have passed.
   - The characterisation tests pinned to commit `470a3f9` are retired or repointed in their own PR.

## Alternatives

- **Finish the layered .NET migration (ADR-0046).** The owner rejected it. Two languages stay in the engine, and every
  run installs .NET.
- **Port the stale `orchestrate.py`.** Rejected: it would silently drop ADR-0036, ADR-0043 and the plan-commit rules.
- **Allow runtime dependencies (PyYAML, pydantic).** Rejected: the workflows would need `setup-python` and package
  downloads, and the intake job would need network for them.

## Consequences

- The engine has one language. The .NET 10 SDK is no longer needed to run the tests once the removal PR merges.
- Until then, two implementations exist for the intake and the orchestrator, and the parity gate carries the cost.
- [ADR-0039](0039-contract-validator-and-versioning.md)'s validator rules apply to `contract.py`, which becomes the only
  validator.
- `docs/architecture/layering.md` is rewritten for Python in the docs PR.
- The work is tracked in Jira as epic ME-89, tasks ME-90 to ME-102.

## To verify

1. The `python3` version on `ubuntu-latest` and in AWF, which sets `requires-python`. The local `python3` on the
   owner's machine is 3.9.6, so development uses an interpreter from `uv`.
2. That `python3 -m` with `PYTHONPATH` works in the intake job of a target, which checks the engine out under
   `engine/`.
3. A full sandbox run (BA, Planner, approval, Coder, Reviewer) after each workflow switch.
