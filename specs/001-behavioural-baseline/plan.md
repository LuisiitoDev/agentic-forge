# Implementation Plan: Behavioural Baseline of the Python Engine

**Branch**: `feature/csharp-intake-orchestrate` (spec folder `001-behavioural-baseline`) | **Date**: 2026-11-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-behavioural-baseline/spec.md`

## Summary

Produce a citation-backed inventory of the Python engine as Markdown under `specs/001-behavioural-baseline/baseline/`:
one file per component group, a behaviour register with stable ids, a test-mapping table with GAP list, a divergence
report for path handling, a legacy-item decision table and a docs-versus-code discrepancy list. The work is reading,
running existing tests and small throwaway probe commands for divergence examples; no repository source is changed.

## Technical Context

**Language/Version**: Markdown deliverable; subject is Python 3 (stdlib) at commit `HEAD` plus working-tree files
**Primary Dependencies**: git (to read deleted files), `rg`/`grep`, `python3 -I` for divergence probes, existing test suite runner
**Storage**: files in the spec folder
**Testing**: the existing suite `python3 .github/forge/tests/run.py` (note: its working-tree edits target the C# apps; the baseline maps to the `HEAD` version of each test, read with `git show HEAD:<path>`)
**Target Platform**: any developer machine
**Project Type**: documentation
**Performance Goals**: n/a
**Constraints**: FR-011: no file outside the spec directory changes; probes run from the scratchpad, not the repo
**Scale/Scope**: about 4,000 lines of Python and workflow YAML, 13 test modules, 9 workflows

## Constitution Check

| Principle | Status |
|---|---|
| XII Spec-driven, Python is source of truth | Pass: this feature creates the reference |
| VII Mark the unverified | Pass: behaviours seen only on real GitHub are tagged `not-verified-here` |
| I-VI | Pass: read-only |
| IX, XIII | Pass: no code, no dependency |

Gate: pass; re-check after design: pass.

## Project Structure

### Documentation (this feature)

```text
specs/001-behavioural-baseline/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md (later)
└── baseline/                      # the deliverable, created by implement
    ├── 00-index.md                # commit id, method, how to read, counts
    ├── 10-orchestrator.md         # orchestrate.py (HEAD) + workflow forge-orchestrator.yml
    ├── 11-intake.md               # intake.py (HEAD) + forge-intake.yml + caller template
    ├── 20-agent-pipeline.md       # configure, fetch_request, choose_model, build_prompt, collect_changes, run_claude, forge-agent-claude.yml
    ├── 21-validation-delivery.md  # validate_changes, guard, deliver
    ├── 30-support.md              # agent_yaml, preflight, dashboard
    ├── 40-register.md             # all behaviours: id, statement, source, test, status
    ├── 45-test-catalogue.md       # tests at HEAD and what each asserts
    ├── 50-path-divergences.md     # the four path implementations, examples, results
    ├── 60-legacy-and-decisions.md # legacy items, knobs, recommendation, owner decision (blank)
    └── 70-doc-code-discrepancies.md
```

### Source Code

None. No repository source is created or changed.

**Structure Decision**: documentation only, one folder, one file per concern so each can be reviewed independently and split between authors without file conflicts.

## Complexity Tracking

No violations.
