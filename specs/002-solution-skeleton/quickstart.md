# Quickstart: validate the skeleton

Prerequisites: .NET SDK 10.0.401 or a later patch; no network to GitHub or a model.

```bash
dotnet restore AgenticForge.slnx
dotnet build AgenticForge.slnx -c Release          # expect 0 warnings, 0 errors
dotnet test  AgenticForge.slnx -c Release          # expect all pass
dotnet run --project src/AgenticForge.Cli -- --version   # prints version, exit 0
dotnet run --project src/AgenticForge.Cli                # usage on stderr, exit 2
python3 .github/forge/tests/run.py                # unchanged Python suite, same result as before
```

Negative check (scratch copy only): add `<ProjectReference>` from `Domain` to `Infrastructure`, run `dotnet build`:
build fails (a reference cycle or AR-01); remove it. Add a `using Octokit;` member to an `Application` public type:
AR-06 fails.

Expected: the 7 forbidden-dependency cases of FR-003 each fail with the rule id in the message; compliant tree passes.
