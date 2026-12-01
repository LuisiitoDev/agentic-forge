# Negative proofs (T024, SC-002)

Method: copy the tree (without `bin/obj`) to a scratch directory, introduce one violation, run
`dotnet test tests/AgenticForge.Architecture.Tests -c Release`. Date 2026-11-30. Harness: scratchpad `neg/run.sh`.

| Case | Violation | Result |
|---|---|---|
| baseline | none | 13 passed |
| c1 | Domain -> Application (project reference) | MSBuild rejects the build: circular dependency (MSB4006), before any test |
| c2 | Domain -> Infrastructure | same: circular dependency |
| c3 | Application -> Infrastructure | same: circular dependency |
| c6 | Infrastructure -> Cli | same: circular dependency |
| c10 | Domain -> Contracts (not a cycle) | AR-01 fails (see below) |
| c11 | Application -> Contracts (not a cycle) | AR-02 fails (see below) |
| c4 | Contracts -> Domain | AR-03 fails |
| c5 | Cli -> Contracts | AR-07 fails |
| c7 | Domain code uses `System.Text.Json` | AR-06 (Domain) fails |
| c8 | Application public property of type `JsonDocument` | AR-06 (Application, two tests) fails |
| c9 | package without justification in `Directory.Packages.props` | AR-08 fails |

Note: a first run of c1-c6 used a mangled project path and was discarded; the results above are from the corrected
run. Cases that form a cycle are stopped by MSBuild itself, which is also "the build fails"; AR-05 is the explicit rule
and is proven on a synthetic graph by `AR05DetectorFindsATransitiveCycle`. AR-04 (Infrastructure -> Cli) is always
cyclic here because Cli references Infrastructure.
