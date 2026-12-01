# Open behaviour points verified

Reference: source and tests at `470a3f90a31069c698661f8a50d3624e93115a3a` (`470a3f9`). The observations below describe code paths and results only; they do not decide whether those behaviors are bugs or deviations.

## A. Approval and plan paths

`approve()` reads the latest Planner result comment, checks its `ready-for-review` status, and reads its declared paths for the no-empty-path gate. If configured sensitive paths exist, it also combines those declarations with the plan PR's changed filenames for the stronger-approver check. It then removes `spec-review` and dispatches the Coder with `pr` and `ref`; no Planner comment identifier or plan commit SHA is included in the dispatch. Evidence: `.github/forge/orchestrate.py:485-519,531-535@470a3f9`.

The orchestrator's `allowed_paths()` independently calls `latest_result("planner")` and returns the declared paths from that latest result. `plan_paths()` in the approval path is different: it adds the files changed in the plan PR, and is used only for sensitive-path approval. Evidence: `.github/forge/orchestrate.py:403-419,422-428,497-511@470a3f9`.

When the Coder delivers a non-blocked patch, `deliver()` calls `plan_paths()` at delivery time. That function fetches comments on the issue and supplied PR, filters to the configured bot's `## Planner result:` comments, sorts them by creation time, and parses `paths` from the newest one. Those paths become the validator's allowed prefixes. Therefore, if a newer trusted Planner result comment exists by delivery time, it can change the Coder's allowed paths after approval; this is a code-path conclusion, not a claim that such a comment was produced in a particular run. Evidence: `.github/forge/claude/deliver.py:80-92,182-195@470a3f9`; `.github/forge/claude/validate_changes.py:34-60@470a3f9`.

Tests at the reference commit cover approval dispatch (`.github/forge/tests/test_flow.py:66-83,116-145`) and the Coder's use of the latest trusted Planner comment (`.github/forge/tests/test_deliver.py:158-183`). They do not test a newer Planner result arriving after approval or bind approval to a plan comment/commit SHA.

## B. Retry of a blocked Coder

`retry()` requires the issue to be blocked, reads the newest trusted result, and calls `launch("coder")` when that result is `coder/blocked`. `launch()` requires an open plan PR and checks only whether `ready-for-dev` is currently on the issue. If both conditions hold, it clears state labels and dispatches the Coder; otherwise it sets `spec-review` and returns. The code does not revalidate who added `ready-for-dev` or re-run approval in this path. Evidence: `.github/forge/orchestrate.py:597-616,570-589@470a3f9`.

Observable result: a blocked Coder is dispatched again when an open plan PR and the existing `ready-for-dev` label are present; without that label it waits in `spec-review`. Tests cover both states in `.github/forge/tests/test_flow.py:211-214@470a3f9` (the retry event itself passes the human-event checks in `handle_human()`, `.github/forge/orchestrate.py:624-645@470a3f9`).

## C. Resume authority path

`main()` sends `FORGE_KIND == "resume"` directly to `resume()` and then `drive()`. `resume()` validates `P_AGENT` and the timestamp in `P_SINCE`, populates the pending wait, and updates elapsed wait time. It does not call `handle_human()`, `require_human_writer()`, or `label_event_confirmed()`. The workflow resolve job validates resume input shape and the target allowlist before creating the target token, then passes the resume values to the script; it does not supply a human sender or label for this kind. Evidence: `.github/forge/orchestrate.py:796-822,372-393,556-567@470a3f9`; `.github/workflows/forge-orchestrator.yml:141-147,209-231@470a3f9`.

Observable result: a well-formed resume proceeds to wait for the specified agent run, and a completed run is handled by `drive()`; the resume branch itself performs no human-authority check. Tests cover resume continuation, elapsed-time limits, stage count, and malformed agent input in `.github/forge/tests/test_await.py:119-137@470a3f9`; they do not assert an authority check on the resume path. Workflow tests check resume input validation in `.github/forge/tests/test_workflow.py:80-93@470a3f9`.

## D. Reviewer/Coder result with no open plan PR

For `reviewer/changes-requested`, `handle_agent()` calls `plan_pr()`, removes `ready-for-dev`, sets `planning`, then dispatches Planner with that result in `pr=` and a `ref=` even when `plan_pr()` returns an empty string. There is no empty-PR branch in this handler. On the separate retry route, `retry()` maps `reviewer/changes-requested` to `launch("planner")`; `launch()` dispatches Planner on the request issue when `plan_pr()` is empty. Evidence: `.github/forge/orchestrate.py:611-616,576-582,683-687@470a3f9`.

For `coder/ready-for-review`, `handle_agent()` calls `start_review(self.plan_pr())`. `start_review()` has no initial empty-PR check: it first calls `pr_files(pr)`, then reads `allowed_paths()`, performs scope and sensitive-path checks, and dispatches Reviewer with the supplied `pr`. If those reads succeed with an empty `pr`, the dispatch carries empty PR arguments; if `pr_files("")` fails, the handler sets `blocked` with the “Could not list the files” message. Which branch occurs depends on the GitHub API response to the constructed empty-number URL. Evidence: `.github/forge/orchestrate.py:679-680,430-456,403-405,341-344@470a3f9`.

Tests cover `reviewer/changes-requested` and `coder/ready-for-review` when a plan PR exists (`.github/forge/tests/test_flow.py:50-58,61-62,97-112,229-240@470a3f9`). They do not cover either result with no open plan PR. The planner-ready/no-PR case at `.github/forge/tests/test_flow.py:38-41@470a3f9` covers a different handler branch.

## Path-divergence table probes

The first two rows of `50-path-divergences.md` are confirmed with one focused probe per row, using the named function definitions extracted from the `470a3f9` sources:

1. Case-sensitive scope comparison: `scope_violations_of(["a/b/file.py"], "12", ["A/B"])` returns `['a/b/file.py']`; `validate("coder", "12", ["a/b/file.py"], "A/B")` returns `['outside the paths the approved plan declares: a/b/file.py']`. This confirms the row's case-handling observation. Source: `.github/forge/orchestrate.py:193-210,213-218@470a3f9`; `.github/forge/claude/validate_changes.py:21-26,34-60@470a3f9`.
2. Leading-dot stripping: `validate.norm("./.github/x")` returns `.github/x`, while `choose_model.norm("./.github/x")` returns `github/x`. This confirms the row's prefix-stripping observation. Source: `.github/forge/claude/validate_changes.py:21-26@470a3f9`; `.github/forge/claude/choose_model.py:44-46@470a3f9`.
