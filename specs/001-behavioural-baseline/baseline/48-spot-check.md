# Spot check of the behaviour register and the doc-code discrepancies (SC-002)

Checked against the reference commit `470a3f9`. Read-only: no existing file was changed.

## Method

- **Part 1 sample.** The 429 `B-` rows of the register table in [40-register.md](40-register.md) were listed in table order. `random.seed(2026)` and `random.sample(rows, 20)` picked the 20 rows below. The register's Citation and Test cells are truncated (`…`), so each row was read in full from its component file (the *File* column prefix), as the register instructs.
- **Code.** Each cited range was read with `git show 470a3f9:<path>`. Each cited test was located in `.github/forge/tests` at `470a3f9` and its body was read.
- **Verdicts.** `match`: the cited code does what the row says and the named test asserts the row's outcome. `wrong citation`: the cited lines do not contain the behaviour. `wrong claim`: the code, or the register's own status, contradicts the row. `wrong test`: the named test is missing or does not assert the row's outcome. Where a test asserts the main outcome but leaves a sub-aspect unasserted, the verdict stays `match` and the gap is noted in the reason.
- **Part 2.** The discrepancy's doc statement was read in the working-tree Markdown, as its header says. The code fact was read at `470a3f9`. Verdict `confirmed`: the discrepancy holds. `not confirmed`: it does not.

## Part 1: register sample (20 rows)

| # | Id | Register status | Component file | Verdict | Reason |
|---|---|---|---|---|---|
| 1 | B-ORCH-061 | protected | 10 | match | `orchestrate.py:629-631` logs the ignore and returns when `label_event_confirmed()` is false. `test_the_label_event_is_checked_on_the_issue` covers the four sub-cases (someone else added it, only that label counts, events unreadable, label not on the issue) and asserts no dispatch and unchanged labels. The log text is not asserted. |
| 2 | B-WF-ORCH-020 | protected | 10 | match | `forge-orchestrator.yml:233` hard-codes `FORGE_AWAIT: "1"` and `:235` reads `vars.FORGE_TOKEN_BUDGET`. The file has no `AWAIT_*`, `FORGE_MAX_STAGES` or `FORGE_NOW`. `test_triggers_and_wait` asserts `FORGE_AWAIT` is 1. |
| 3 | B-AGT-032 | GAP | 20 | match | `reviewer.md:19-26` (read-only, CI and alerts as evidence) and `:38-80` (procedure, verdict values, output shape) match the row. No test reads the reviewer prompt text: `test_claude_scripts` reads only its `max_turns`, and `run_for` checks tools and writer. GAP holds. |
| 4 | B-VAL-003 | protected | 21 | match (weak) | `validate_changes.py:35-36` returns `["bad issue"]` first. `test_limits` (misnamed) asserts only a truthy result for the issue `x7`. The exact return value, the "no path checks" part and the missing-issue trigger are not asserted. |
| 5 | B-YAML-011 | protected | 30 | match | `orchestrate.py:85` strips `\s+#.*$`, and `result_status` goes through `yaml_field`. `test_planner_fields` has `status: ready-for-review   # a \| b \| c`. The `a#b` case (kept) is not asserted by any test. |
| 6 | B-ORCH-053 | protected | 10 | match | `allowed_paths` (`:427-428`) uses `latest_result("planner")`, which reads issue and PR comments and filters by heading only, so any status counts. `test_scope_after_implementation` checks plan scope with a single Planner result. It does not test "latest in time", "posted on the PR" or "any status". |
| 7 | B-ORCH-115 | protected | 10 | match | `orchestrate.py:673-676`: `plan_pr()` queries `state=open`, and no PR gives `fail_stage`. `test_agent_results[planner no pr]` asserts the blocked label and a "Blocked" comment. The message text is not asserted. |
| 8 | B-DLV-021 | protected | 21 | match | `deliver.py:165` removes `<!--.*?-->` before `find_secrets` and posting. The `test_first_pass_pushes_...` fixture has `<!-- hidden -->` and asserts `hidden` is absent from the comment. |
| 9 | B-WF-DLV-003 | protected | 21 | wrong test | The citation is exact: `forge-agent-claude.yml:191-198` checks out the target with `fetch-depth: 0`, the App token and `persist-credentials: true`. `test_only_deliver_writes` asserts `persist-credentials` is False on the agent job's checkouts and that the deliver token has `contents: write`. It never asserts the deliver checkout's settings, so no cited assertion covers the row's outcome. |
| 10 | B-GRD-007 | protected | 21 | match | `guard.py:82-84` replaces images and removes the listed HTML tags. `test_the_posted_result_cannot_fetch_or_notify` asserts the remote URL, `<img` and `<a ` are gone and `@bob` is broken. The exact `[image removed: ...]` text is not asserted. |
| 11 | B-WF-INTK-012 | partial (register) | 11 | wrong claim | The citation is right: `forge-intake.yml:68` runs `intake.py`, and `intake.py:119-121` returns 1 when `send` raises. But the component row and the GAP list (register line 533) say `GAP, not-verified-here` with test `none`. `partial` requires a test that asserts the main behaviour, and there is none, so the register status is wrong. |
| 12 | B-DASH-011 | GAP | 30 | match | `build_status.py:74-83` (`main`) writes JSON, prints the count and defaults the repository. No test at `470a3f9` mentions `build_status` or `dashboard`. |
| 13 | B-DLV-007 | protected | 21 | match | `deliver.py:80-92` reads only bot-authored `## Planner result:` comments, latest by `created_at`. `test_scope_is_the_approved_plan_not_a_target_config` and `test_no_approved_plan_means_nothing_is_pushed` assert it. The unreadable or empty parsed-list outcome is not asserted. |
| 14 | B-GRD-003 | protected | 21 | match | `guard.py:47-55` recurses through lists and dicts, cleans strings, leaves keys and non-strings alone and returns new containers. `test_hidden_text_is_removed_from_what_people_wrote` asserts `clean_tree` on a nested list and dict with an int. Hidden text in keys is not tested. |
| 15 | B-PRE-023 | protected | 30 | match | `preflight.py:170-176` sits after the caller checks, not inside a FAIL branch, and reads `intake.py` at `cref` with `ENGINE_TOKEN`. `test_the_pinned_ref_must_exist_in_the_engine` asserts PASS and FAIL. The "runs even when the caller row is FAIL" and engine-token parts are not asserted. |
| 16 | B-DASH-007 | GAP | 30 | match | `build_status.py:38-39` returns `running` for running or queued, after the failed check at `:36-37`. No dashboard test exists. |
| 17 | B-DASH-003 | GAP | 30 | match | `build_status.py:55-62`: the first run per stage is kept, and `updated` is the max over all runs (line 62, outside the `if`). No dashboard test exists. |
| 18 | B-WF-AGT-003 | protected | 20 | match | `forge-agent-claude.yml:44` selects the timeout by agent, `:45-46` grant `contents: read`, and `:53` sets `persist-credentials: false`. The inputs are described (`:9-38`). The three cited tests assert the descriptions, the expression-free `run` blocks, and the agent permissions and `persist-credentials`. The timeout is not asserted. |
| 19 | B-PRE-033 | protected (row cell: "protected (no expression in run); GAP (regex)") | 30 | wrong test | The row's trigger and outcome are the regex and exit 1 at `forge-preflight.yml:42`. `test_preflight_workflow` asserts only that no `${{` expression appears in a `run` block. The regex behaviour is untested, which the row itself marks GAP, so the register's `protected` overstates it. |
| 20 | B-DASH-005 | GAP | 30 | match | `build_status.py:31` maps the conclusions as the row describes, with `failed` as the default. No dashboard test exists. |

**Part 1 totals: 17 matches / 3 mismatches (of 20).** Mismatches: B-WF-DLV-003 (wrong test), B-PRE-033 (wrong test), B-WF-INTK-012 (wrong claim, register status). No wrong citations were found.

## Part 2: doc-code discrepancies (70-doc-code-discrepancies.md)

| # | Verdict | Reason |
|---|---|---|
| 1 | confirmed | `request-contract.md:41-50` gives "Visible as: Label" for `implementing` and `reviewing`. `STATE_LABELS` (`orchestrate.py:53`) holds only `needs-clarification`, `planning`, `spec-review`, `needs-review` and `blocked`. `analysing` is a result comment and `delivered` is issue closure, so "states/labels" is a fair description. |
| 2 | confirmed | `agent-spec.md:66` contains the literal `({A})`. `approve()` (`orchestrate.py:489-522`) and `deliver.py:80-92, 185-190` match the description. |
| 3 | confirmed | `security-and-governance.md:34, 42-44` and `agent-spec.md:95-105` describe safe outputs, a detection step, `write_paths` and a label allowlist. The workflow has upload (`:153`), download (`:200`) and deliver (`:206`) steps, and no detection or safe-output step (grep). `configure_agent.py:24-38` returns tools, disallowed, domains, turns and writer only. `validate_changes.py:53-62` and `orchestrate.py:669-682` match. |
| 4 | confirmed (citation offset) | `agent-spec.md:84-85` states the rule. `deliver.py:53-65` reads only `status`. Nothing in `deliver.py` reads build, tests or validation (grep). The publication gate is `status != "blocked"` plus a patch (`:182`). The doc cite `47-48` is a blank line and the `## Rules` heading; the result format is at `45-46`. |
| 5 | confirmed | `security-and-governance.md:32` says the Coder may change only the paths of the plan a human approved. `approve()` (`:470-534`) checks the label, latest Planner result, open PR and nonempty paths, then dispatches with `pr` and `ref`, with no SHA check. `deliver.py:80-92` uses the latest bot Planner comment by `created_at` at delivery. |
| 6 | confirmed | `intake-spec.md:59-65` documents the 403 fallback. `README.md:194` names only `workflow_dispatch`. `intake.py:83-107` falls back to `repository_dispatch` on 403 only, and other errors raise. |
| 7 | confirmed | `security-and-governance.md:39` says the dispatch token needs Actions: write, not Contents: write. `intake.py:102-105` falls back to `repository_dispatch`, and `forge-orchestrator.yml:42-43, 136-138` still accept it. Note: the claim that `repository_dispatch` needs Contents: write comes from the code's own warning text and is not verified against GitHub. Per AGENTS.md it should be marked To verify. |
| 8 | confirmed | `security-and-governance.md:42` says labels are applied "from a result". `agent-spec.md:70-71` says agents never name labels. `handle_agent` (`orchestrate.py:657-694`) reads only `status`, and `set_state` is called by the orchestrator. |
| 9 | confirmed | `decisions/0012-approval-policy.md:34-36` says both rules deny approval when changed files cannot be read. In `approve()`, changed files are read only inside `if self.sensitive` (`:497-503`). A `declared_paths` RuntimeError becomes `[]` and is refused (`:515-522`). |
| 10 | confirmed (with note) | `security-and-governance.md:54` says repeated events are safe because each stage checks labels and results first. `set_state` and `clear_state` (`:296-305`) remove other labels with `check=False` (`:284-286`) and then add. A failed add raises (`add_label` uses the default `check`), so "label failures are not surfaced" holds only for removals. "Exactly one" comes from the code docstring at `:297`, not from the doc. |

**Part 2 totals: 10 matches / 0 mismatches (of 10).**

## Totals

- Part 1 (register sample): 17 matches / 3 mismatches (of 20).
- Part 2 (doc-code discrepancies): 10 matches / 0 mismatches (of 10).

## Notes

- Sub-aspects left unasserted under a `protected` or `match` verdict (not counted as mismatches): rows 1, 4, 5, 6, 13, 14, 15 and 18 above.
