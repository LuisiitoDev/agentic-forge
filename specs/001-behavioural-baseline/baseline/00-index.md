# Behavioural baseline of the Python engine

- Reference commit: `470a3f90a31069c698661f8a50d3624e93115a3a` (HEAD of branch `feature/csharp-intake-orchestrate`, 2026-11-30). Deleted or edited files were read with `git show 470a3f9:<path>`. The uncommitted `.cs` files are not a source.
- Citation form `path:start-end@470a3f9`. Some authors wrote a bare file name (`orchestrate.py`, `preflight.py`, `build_status.py`); they resolve under `.github/forge/` (or `.github/workflows/` for `*.yml`). `agent_yaml.py` does not exist at the reference commit: the same reader is `orchestrate.py:62-152`.
- Statuses: protected, partial, GAP, not-verified-here (see [40-register.md](40-register.md)).
- Suite at the reference commit: 159 tests pass ([46-suite-at-head.md](46-suite-at-head.md)). The working tree suite (160 tests, drives the uncommitted C# apps) also passes, run 2026-11-30.

## Files

| File | Content |
|---|---|
| [10-orchestrator.md](10-orchestrator.md) | orchestrator and its workflow |
| [11-intake.md](11-intake.md) | intake, its workflow, the caller template |
| [20-agent-pipeline.md](20-agent-pipeline.md) | model router, configuration, fetch, prompt, collect, runner, agent job |
| [21-validation-delivery.md](21-validation-delivery.md) | validation, guard, delivery, security boundaries |
| [30-support.md](30-support.md) | YAML reader, preflight, status page |
| [40-register.md](40-register.md) | 429 behaviours, totals, GAP list |
| [45-test-catalogue.md](45-test-catalogue.md), [46-suite-at-head.md](46-suite-at-head.md) | tests and their result |
| [50-path-divergences.md](50-path-divergences.md) | path implementations compared with probe outputs |
| [60-legacy-and-decisions.md](60-legacy-and-decisions.md) | legacy items; **owner decision column is empty** |
| [70-doc-code-discrepancies.md](70-doc-code-discrepancies.md) | documentation versus code |

## Counts

429 behaviours: 297 protected, 16 partial, 106 GAP, 10 not-verified-here. The counts were corrected after the spot check (see below).

## Verification done (T041, T042)

- Every citation range that resolves (362) lies within the file length at the reference commit.
- SC-002 spot check: 20 rows sampled (seed 2026): 17 matched, 3 were wrong and have been corrected (B-WF-DLV-003, B-PRE-033 and B-WF-INTK-012). Details in [48-spot-check.md](48-spot-check.md). Discrepancy check: 10 of 10 confirmed.
- Reclassification: 20 rows whose test column said `none` were marked partial; they have no test and are now GAP.
- Behaviour claims were written by parallel authors (Claude and Codex agents) from the code and tests, not run against GitHub. Tests were mapped by reading, not by mutation.
- No file outside this specification's folder was changed by this specification.

## Owner decisions (2026-12-01)

1. Legacy items L-01 to L-20: **keep** all (filled in `60-legacy-and-decisions.md`).
2. Characterisation tests: write tests for **all** GAP and partial rows. Needs its own spec (SPEC-005).
3. The four open behaviour points (approval not bound to a plan SHA; `retry` of a blocked Coder; resume without a human-authority check; two statuses with no plan PR): **parity**. The current behaviour stays, and none is recorded as a deviation. The owner's words were "The same is working now"; read as parity.
4. Path rule for SPEC-003: the orchestrator's rule, with `..` rejected anywhere in a path (recommendation accepted).

## Open for the owner (T043, now superseded by the list above)

1. Review the GAP list (end of the register) and say which characterisation tests to add before porting.
2. Fill the owner-decision column of [60-legacy-and-decisions.md](60-legacy-and-decisions.md).
3. Read the open points the authors flagged: approval not bound to a plan SHA; `retry` of the Coder trusts an existing `ready-for-dev`; the resume path has no human-authority check; `reviewer/changes-requested` and `coder/ready-for-review` with no plan PR have no guard.
