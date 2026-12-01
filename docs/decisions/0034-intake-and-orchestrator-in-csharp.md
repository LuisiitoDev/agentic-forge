# ADR-0034: The intake and the orchestrator are C# file-based apps

**Status:** Superseded by [ADR-0035](0035-layered-dotnet-app.md). Was: Accepted. Amends the "all engine logic is Python" convention of [AGENTS.md](../../AGENTS.md). Implemented
and tested with a fake `gh`; not run against GitHub.

## Context

All the engine's logic was Python, standard library only. The two deterministic components with the most routing
logic, the intake (`intake.py`) and the orchestrator (`orchestrate.py`), are wanted in C#. .NET 10 runs a single `.cs`
file directly with `dotnet run file.cs` (a "file-based app"): there is no project file and no solution, so a C# script
can stand in for a Python one.

## Decision

1. **`.github/forge/intake.cs` and `.github/forge/orchestrate.cs`** replace `intake.py` and `orchestrate.py`, with the
   same behaviour: the same inputs, outputs, `gh` calls, labels, comments and exit codes. Base class library only, no
   NuGet package. Each sets `PublishAot=false`, so nothing is downloaded to build it.
2. **The workflows run them with `dotnet run`** after `actions/setup-dotnet`, pinned to a commit SHA, with
   `dotnet-version: 10.0.x`. Nothing else in the workflows changes.
3. **The rest of the engine stays Python**: preflight, the dashboard and the agents' scripts in `.github/forge/claude/`.
4. **The agents' result YAML has two readers.** `deliver.py` and `choose_model.py` read it with
   `.github/forge/agent_yaml.py` (the Python reader that was inside `orchestrate.py`); the orchestrator reads it in C#.
   `test_orchestrate_parse.py` runs the same cases through both, so a plan's paths and task counts are read alike at
   approval, delivery and model choice. A change to one reader is a change to both.
5. **The tests stay in Python.** They build each script once (`dotnet build`, cached by the source's hash outside the
   repository) and drive it as a process against the fake `gh`, as before. The pure functions are reached through a
   test hook compiled in only with `-p:DefineConstants=FORGE_TEST`; the production build has no hook.
6. **Preflight** checks that the intake exists at the caller's pinned ref as `intake.cs`, or as `intake.py` for a
   caller pinned to an older engine.

## Consequences

- Contributors need the .NET 10 SDK, besides Python, `jq` and `yq`, to run the tests.
- Every intake run (in every target) and every orchestrator run installs .NET and compiles the script before it runs.
  That adds time per run that Python did not have.
- The test suite is slower: each orchestrator scenario starts a .NET process. Measured once on a developer machine:
  146 s before, about 190 s after.
- The duplicated YAML reader is a cost the parity test keeps in check, not removes.
- Callers pinned to an engine ref before this change keep running `intake.py` from that ref; nothing breaks for them.

## To verify

1. That `actions/setup-dotnet` at the pinned SHA installs a .NET 10 SDK on `ubuntu-latest`, and how long it takes.
2. How long `dotnet run` takes to build and start each script on a fresh runner, in particular in the intake, which
   runs on every labeled issue in every target.
3. That `dotnet run` needs no network beyond the SDK download (no NuGet restore) in the intake job, whose token
   permissions are `{}`.
4. That a target's intake run at a pinned ref before and after this change both work (the `intake.py` fallback).
