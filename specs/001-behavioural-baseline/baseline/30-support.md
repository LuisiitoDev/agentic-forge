# 30 Support components: YAML reader, preflight, status-page builder and their workflows

Reference commit: `470a3f9` (read with `git show 470a3f9:<path>`). Citation form `path:start-end@470a3f9`.
Status values: `protected` (an existing test asserts it), `GAP` (no test; the cell says which characterisation test would close it), `not-verified-here` (only observable on real GitHub).
Test names are `file::Class.test` under `.github/forge/tests/` at 470a3f9.

Scope of this file (task T014): `agent_yaml.py`, `preflight.py`, `dashboard/build_status.py`, `forge-dashboard.yml`, `forge-preflight.yml`.
Workflow rows for the dashboard and preflight workflows use the ids `B-DASH-nnn` and `B-PRE-nnn` (the `B-WF-*` ids are reserved for the orchestrator, intake, agent and delivery workflows).

## 0. Important provenance fact for `agent_yaml.py`

`.github/forge/agent_yaml.py` does **not exist at 470a3f9**. It is an untracked file of the working tree, extracted from the orchestrator. At 470a3f9 the same reader lives in `orchestrate.py` and is imported by file path (`importlib.util.spec_from_file_location("orchestrate", ".../orchestrate.py")`) by `claude/deliver.py:23-27` and `claude/choose_model.py:20-24`. I verified that the working-tree `agent_yaml.py` lines 13-88 are byte-identical to `orchestrate.py@470a3f9` lines 62-136 (functions `yaml_block`, `yaml_field`, `yaml_nested`, `_scalar`, `yaml_list`) and lines 90-91 to lines 151-152 (`as_count`). The three `result_*` helpers (`result_status`, `result_created`, `result_tasks`, `orchestrate.py:139-148`) are **not** in `agent_yaml.py`. Citations below therefore point at `orchestrate.py@470a3f9`; every function name is the same in both files.

---

## 1. `agent_yaml.py` (the reader of the agents' result YAML)

### 1.1 Inputs, outputs, side effects, exit codes

| Item | Content |
| --- | --- |
| Inputs | Python strings only: a comment body (`str`), a list of lines (`list[str]`), a key name. No environment variable, no file, no network. |
| Outputs | `yaml_block` -> `list[str]`; `yaml_field`, `yaml_nested`, `_scalar` -> `str`; `yaml_list` -> `list[str]` or `None`; `as_count` -> `int`; `result_status`/`result_tasks` -> `str`; `result_created` -> `str`. |
| Side effects | None (pure functions, no I/O, no logging). |
| Exit codes | None of its own. A missing `created_at` key raises `KeyError` in `result_created` (`orchestrate.py:144`), which the orchestrator's `main` turns into exit 1 (`orchestrate.py:828-830`). |
| Callers at 470a3f9 | `orchestrate.py` (status, task counts, `paths`: lines 140, 148, 416); `claude/deliver.py:91` (`yaml_list` of the last Planner result, via `plan_paths`); `claude/choose_model.py:39-41` (`yaml_block`, `as_count`, `yaml_nested`, `yaml_list`). `deliver.py` also has its **own** second reader, `yaml_status` (`deliver.py:53-65`), see B-YAML-030. |
| Invariants | Pure; line oriented; regex on whole lines; no YAML library; first match wins; a malformed `paths` value is `None`, never `[]` (docstring `orchestrate.py:113-114`). |
| Failure modes | Unreadable input never raises: it returns `""`, `[]`, `0` or `None`. The caller decides open or closed (see the consumers row B-YAML-026). |
| Security boundary | The reader does no authentication. It trusts that the caller passed only bodies authored by the engine's bot (`latest_result`, `orchestrate.py:319-325`; `deliver.plan_paths`, `deliver.py:86-87`). Because it is a line scanner, nothing in a body can execute; the risk is mis-parsing, which is why `None` exists. |

### 1.2 Behaviours

Edge-case results marked "run" were obtained by running the function (identical code) on the shown input.

| id | trigger | condition | outcome | fail mode | citation | test | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-YAML-001 | `yaml_block(body)` | body has one ```` ```yaml ```` fence closed by a line starting with three backticks | returns the lines between the fences, without the fence lines | n/a | orchestrate.py:62-77@470a3f9 | test_orchestrate_parse.py::Parse.test_planner_fields | protected |
| B-YAML-002 | `yaml_block` | body has two yaml fences | only the first is returned; reading stops at the first closing fence (`break`); text after it (even `status: x`) is ignored | n/a | orchestrate.py:71-74@470a3f9 | test_orchestrate_parse.py::Parse.test_quoted_status_and_later_text | protected |
| B-YAML-003 | `yaml_block` | opening line is recognised by `line.startswith("```yaml")` at column 0 | prefix match: ```` ```yamlfoo ```` opens a block; an indented fence (`"  ```yaml"`) does not open one, so the block is `[]` (run) | open (a near-miss fence still counts) | orchestrate.py:66-69@470a3f9 | GAP: characterisation test with fences ```` ```yamlfoo ```` and `"  ```yaml"` | GAP |
| B-YAML-004 | `yaml_block` | a line starting ```` ```yaml ```` appears while already inside the block | skipped (not added, block not closed): `"```yaml\na: 1\n```yaml\nb: 2\n```"` -> `['a: 1','b: 2']` (run) | open | orchestrate.py:66-68@470a3f9 | GAP: nested-yaml-fence case | GAP |
| B-YAML-005 | `yaml_block` | any line starting with three backticks (including four or five) while inside | closes the block; before the yaml fence, any non-yaml fence line is ignored and its contents are not collected (run: ``` x ``` then yaml fence returns only the yaml lines) | n/a | orchestrate.py:71-77@470a3f9 | GAP: non-yaml fence before the yaml fence, and a four-backtick closer | GAP |
| B-YAML-006 | `yaml_block` | the yaml fence is never closed | every following line to the end of the body is returned (`"```yaml\na: 1"` -> `['a: 1']`, run) | open (a truncated comment is read as complete) | orchestrate.py:62-77@470a3f9 | GAP: unterminated fence | GAP |
| B-YAML-007 | `yaml_block` | no yaml fence in the body | returns `[]` | n/a | orchestrate.py:63-77@470a3f9 | test_orchestrate_parse.py::Parse.test_no_block | protected |
| B-YAML-008 | `yaml_block` | body uses CRLF line ends | split is on `"\n"` only, so each returned line keeps a trailing `"\r"` (run: `['a: 1\r']`); `yaml_field` and `yaml_nested` then return values ending in `"\r"`; `yaml_list` is unaffected because it strips | open | orchestrate.py:64,85-86,100-101@470a3f9 | GAP: CRLF body through `result_status` | GAP |
| B-YAML-009 | `yaml_field(lines, key)` | a line starts (column 0) with `key:` | returns the first such line's value; indented lines are never matched; a later duplicate is ignored (run: `["status: x","status: y"]` -> `x`) | n/a | orchestrate.py:80-87@470a3f9 | test_orchestrate_parse.py::Parse.test_planner_fields | protected |
| B-YAML-010 | `yaml_field` | the key is a prefix of another key, or the colon has no space | match needs `key + ":"` so `statusx:` does not match `status`; `status:ok` (no space) returns `ok` (run) | n/a | orchestrate.py:83-85@470a3f9 | GAP: `statusx:` before `status:` and `status:ok` | GAP |
| B-YAML-011 | `yaml_field` | value has a trailing comment | `\s+#.*$` is removed, so `ok # c` -> `ok`; `a#b` is kept because `#` needs whitespace before it (run) | n/a | orchestrate.py:85@470a3f9 | test_orchestrate_parse.py::Parse.test_planner_fields (comment on `status:` line) | protected |
| B-YAML-012 | `yaml_field` | value is quoted | removes one leading `"` and one trailing `"` independently: `"complete"` -> `complete`, `"x` -> `x`, `"x" ` (trailing space) -> `x" `; single quotes are never removed (`'x'` stays `'x'`) (run) | n/a | orchestrate.py:86@470a3f9 | test_orchestrate_parse.py::Parse.test_quoted_status_and_later_text (double quotes only) | protected |
| B-YAML-013 | `yaml_field` | key absent, or present with an empty value (`status:`) | returns `""`: absent and empty are indistinguishable | n/a | orchestrate.py:80-87@470a3f9 | test_orchestrate_parse.py::Parse.test_no_block | protected |
| B-YAML-014 | `yaml_nested(lines, parent, key)` | parent line must be exactly `parent:` plus optional whitespace | `tasks: # c` (a comment on the parent line) is NOT recognised as a parent, result `""` (run); the next indented `key:` line is the value | n/a | orchestrate.py:94-96@470a3f9 | GAP: parent line with trailing comment | GAP |
| B-YAML-015 | `yaml_nested` | parent scope ends at the first line that starts with a non-space character | a sibling top-level key ends the scope, so `other:` / `  app: 9` then `tasks:` / `  infra: 2` gives `app` -> `""`, `infra` -> `2`; blank lines do not end the scope; `- app: 3` at column 0 ends it | n/a | orchestrate.py:97-98@470a3f9 | test_orchestrate_parse.py::Parse.test_scoped_parent | protected |
| B-YAML-016 | `yaml_nested` | key line must be indented under the parent | `^\s+key:` at any depth: a grand-child `      app: 3` under `    sub:` is returned as the value of `app` (run); a tab indent also matches; first match wins (`app: 1` then `app: 2` -> `1`) | open (deeper nesting is accepted as the child) | orchestrate.py:99-102@470a3f9 | GAP: grandchild and duplicate-key cases | GAP |
| B-YAML-017 | `yaml_nested` | value is quoted or the key is a prefix | comment is stripped, but quotes are NOT removed (`"3"` returns `"3"`, which `as_count` turns into 0); `application:` does not match `app`; `app:3` (no space) matches | open (a quoted count reads as 0) | orchestrate.py:100-101@470a3f9 | GAP: quoted count `app: "3"` giving count 0 | GAP |
| B-YAML-018 | `yaml_nested` | parent absent, or key absent under it | returns `""` | n/a | orchestrate.py:90-102@470a3f9 | test_orchestrate_parse.py::Parse.test_no_tasks | protected |
| B-YAML-019 | `yaml_list(lines, key)` | key absent | returns `[]` (not `None`): "declares nothing" | n/a | orchestrate.py:112-136@470a3f9 | test_orchestrate_parse.py::Parse.test_lists ("absent") | protected |
| B-YAML-020 | `yaml_list` | `key:` with empty value (after comment strip), then `  - item` lines | block list: items matched by `^\s*-\s`, so a column-0 `- a` also counts; each item goes through `_scalar` (comment strip, `strip()`, one pair of matching `"` or `'` removed); `key:` followed directly by another top-level key gives `[]` | n/a | orchestrate.py:105-109,119-122,127-129@470a3f9 | test_orchestrate_parse.py::Parse.test_lists ("basic", "quotes", "comment", "ends at next key") | protected |
| B-YAML-021 | `yaml_list` | blank lines inside a block list | skipped | n/a | orchestrate.py:130-131@470a3f9 | GAP: blank line between items | GAP |
| B-YAML-022 | `yaml_list` | inside a block list, an indented line that is not `- item` and not blank (a map entry, a `# note`, a continuation line, a bare `-`) | returns `None` (unreadable). Run: `paths:` / `  # note` / `  - a` gives `None`; `paths:` / `  -` gives `None` | closed | orchestrate.py:134-135@470a3f9 | test_orchestrate_parse.py::Parse.test_lists ("nested map is unreadable" covers the map entry only) | protected (map entry); GAP for comment, continuation, bare dash |
| B-YAML-023 | `yaml_list` | flow list on one line `key: [a, "b c"]  # why` | returns the items split on `,` and passed through `_scalar`; `[]` and `[ ]` give `[]`; empty elements are kept (`[a,,b]` -> `['a','','b']`); a quoted comma is NOT honoured (`["a,b", c]` -> `['"a','b"','c']`, run) | open (a path containing a comma is silently split) | orchestrate.py:123-125@470a3f9 | test_orchestrate_parse.py::Parse.test_lists ("flow list", "empty flow list") | protected (basic forms); GAP for empty element and quoted comma |
| B-YAML-024 | `yaml_list` | the value is anything else: a scalar (`paths: src/a`), `~`, `null`, `\|`, `>`, an unclosed `[a, b`, or trailing text `[a] x` | returns `None` (unreadable), never `[]` | closed | orchestrate.py:126@470a3f9 | test_orchestrate_parse.py::Parse.test_lists ("scalar is unreadable") | protected (scalar); GAP for `~`, `null`, unclosed flow |
| B-YAML-025 | `yaml_list` | key repeated, or lines before the key | only the first `key:` at column 0 counts (`paths: [a]` then `paths: [b]` -> `['a']`); a second `key:` line inside a block ends the block; items before the key are not collected | n/a | orchestrate.py:117-118,127,132-133@470a3f9 | GAP: duplicate `paths:` key | GAP |
| B-YAML-026 | consumers of `yaml_list` | result is `None` | approval: `declared_paths` raises `RuntimeError` (fail closed, caller refuses or blocks); delivery: `plan_paths` returns `""`, so the Coder may change nothing; model choice: `choose_model.plan_facts` passes `None` on to its caller. `[]` and `None` are treated differently only by the orchestrator, `deliver.plan_paths` collapses both to `""` | closed | orchestrate.py:413-419@470a3f9; claude/deliver.py:91-92@470a3f9; claude/choose_model.py:36-41@470a3f9 | test_flow.py::Flow.test_a_plan_without_paths_is_not_approved (orchestrator, empty list); test_deliver.py::WriterTests.test_no_approved_plan_means_nothing_is_pushed | protected (orchestrator `[]` path and delivery no-plan path); GAP for `None` through `declared_paths` |
| B-YAML-027 | `as_count(value)` | value is a non-negative decimal integer made of ASCII digits | `int(value)`; `"03"` -> 3 | n/a | orchestrate.py:151-152@470a3f9 | test_orchestrate_parse.py::Parse.test_counts | protected |
| B-YAML-028 | `as_count` | empty, `None`, sign, space, trailing newline, non-ASCII digit (`"3 "`, `"-1"`, `"3\n"`, Arabic-indic 3) | returns 0 (run) | open (an unreadable count reads as 0, so it never raises a model tier) | orchestrate.py:151-152@470a3f9 | test_orchestrate_parse.py::Parse.test_counts (`""`, `x1` only) | protected (basic); GAP for sign, space, non-ASCII digit |
| B-YAML-029 | `result_status`, `result_tasks`, `result_created` | given a comment dict `{"body","created_at"}` | `status` is `yaml_field` of the first yaml block; `tasks.<key>` is `yaml_nested`; `created_at` is returned verbatim and `KeyError` if the key is missing; `result_*` exist only in `orchestrate.py` | n/a | orchestrate.py:139-148@470a3f9 | test_orchestrate_parse.py::Parse.test_planner_fields | protected |
| B-YAML-030 | `deliver.yaml_status` (a second reader, outside `agent_yaml`) | the delivery job reads the result's status itself | scans for the first `status:` line after a ```` ```yaml ```` line, returns `""` at the first line starting with three backticks, strips whitespace and every `"` at both ends. Difference from `yaml_field`: no nested-yaml-fence skip; `.strip()` of spaces; `strip('"')` removes several quotes. Recorded as a divergence candidate for the divergence file | n/a | claude/deliver.py:53-65@470a3f9 | test_deliver.py::ReadOnlyAndHeadingTests.test_a_result_with_no_change_is_just_commented (status read indirectly through `deliver`) | GAP: a direct comparison of `yaml_status` and `result_status` on the same bodies |
| B-YAML-031 | working-tree equivalence | `agent_yaml.py` (untracked) versus `orchestrate.py@470a3f9` | identical function bodies (checked with `diff`); the tests at 470a3f9 import `orchestrate.py`, not `agent_yaml.py`, so no test at 470a3f9 reaches `agent_yaml.py` | n/a | agent_yaml.py (working tree, untracked, 13-91); orchestrate.py:62-152@470a3f9 | GAP: run the `test_orchestrate_parse` cases against `agent_yaml.py` | GAP |

---

## 2. `.github/forge/preflight.py`

### 2.1 Inputs, outputs, side effects, exit codes

| Item | Content |
| --- | --- |
| Inputs (environment) | `TARGET` (required to be `owner/name`), `ENGINE_REPO` (indexed with `self.e["ENGINE_REPO"]`, so absent raises `KeyError`), `ENGINE_TOKEN`, `TARGET_TOKEN`, `APP_SLUG`, `ACTOR`, `ALLOWED`, `BOT_LOGIN`, `APP_ID`, `HAS_APP_KEY`, `HAS_CLAUDE`. All others default to `""` through `g()` (`preflight.py:34-35`). The full environment (`dict(os.environ)`) is passed on to every `gh` child with `GH_TOKEN` replaced (`preflight.py:46`, `195`). |
| Inputs (GitHub, read only) | `GET repos/{target}` (`.full_name`); `GET repos/{target}/collaborators/{actor}/permission` (`.permission`); `GET repos/{target}/labels?per_page=100 --paginate` (`.[].name`); `GET repos/{target}/contents/.github/workflows/forge.yml` (`.content`, base64); `GET repos/{engine}/contents/.github/forge/intake.py?ref={cref}` (`.content`, engine token); `GET repos/{engine}/actions/workflows?per_page=100` (active workflow names, no pagination). |
| Outputs | Markdown to stdout: heading `## Forge pre-flight for \`<target>\``, a table `\| Result \| Check \| Detail \|` with one row per check (`PASS`, `WARN`, `FAIL`, `INFO`), a blank line, then `**N failed, M warnings.**`. Errors only on stderr (`missing environment variable ...`). |
| Side effects | None on GitHub: only `gh api` GET calls (a `gh api` call without `-X` is a GET). No file is written; no secret is printed (secrets are reduced to `HAS_*` flags by the workflow). |
| Exit codes | 0 when no row is `FAIL` (`WARN` and `INFO` do not fail); 1 when at least one `FAIL`, when `TARGET` is malformed (`preflight.py:86-89`), or when a required environment variable is missing (`preflight.py:196-198`). An uncaught exception (for example `gh` not installed: `FileNotFoundError` from `subprocess.run`) is not handled and ends with Python's traceback and exit 1. |
| Invariants | Read only; one row per check; secrets never echoed; the order of rows is fixed (engine configuration, allowlist, App token, target checks, engine workflows, informational rows). |
| Failure modes | A failing `gh` call returns `None`/empty and the check reports `FAIL` or `INFO` instead of raising (`preflight.py:44-47`). Fail direction is "report as failed" (closed) for every configuration check. |
| Security boundary | Uses two tokens separately: `TARGET_TOKEN` (App installation token scoped to the target) for target reads and `ENGINE_TOKEN` (the workflow's own token) for engine reads (`preflight.py:49-53`). `ACTOR` is only used after matching `[A-Za-z0-9-]+` (`preflight.py:132-133`), so it cannot inject into the API path. `TARGET` is validated by `REPO_RE` before use (`preflight.py:86`). |

### 2.2 Behaviours

| id | trigger | condition | outcome | fail mode | citation | test | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-PRE-001 | `Preflight.run` | `TARGET` does not fullmatch `[A-Za-z0-9._-]+/[A-Za-z0-9._-]+` | one `FAIL target` row, summary, exit 1; no other check runs | closed | preflight.py:23,86-89@470a3f9 | test_preflight.py::Preflight.test_a_malformed_target_fails | protected |
| B-PRE-002 | `main` | `ENGINE_REPO` not in the environment | `KeyError` caught: prints `missing environment variable 'ENGINE_REPO'` to stderr, exit 1; the heading and table header are already printed | closed | preflight.py:90,193-198@470a3f9 | GAP: run without `ENGINE_REPO` and assert exit 1 and the stderr text | GAP |
| B-PRE-003 | step 1 | `APP_ID` empty / set | `FAIL FORGE_APP_ID variable is empty` / `PASS ... set` | closed | preflight.py:95@470a3f9 | test_preflight.py::Preflight.test_engine_configuration ("no app id") | protected |
| B-PRE-004 | step 1 | `HAS_APP_KEY` empty / non-empty | `FAIL FORGE_APP_KEY secret is missing` / `PASS ... secret exists` (the value is never seen, only the flag) | closed | preflight.py:96@470a3f9 | test_preflight.py::Preflight.test_engine_configuration ("no app key") | protected |
| B-PRE-005 | step 1 | `HAS_CLAUDE` empty / non-empty | `FAIL CLAUDE_CODE_OAUTH_TOKEN ... every run would fail` (and exit 1) / `PASS` | closed | preflight.py:97-100@470a3f9 | test_preflight.py::Preflight.test_engine_configuration ("no claude token", "claude token ok", exit code) | protected |
| B-PRE-006 | step 1 | `BOT_LOGIN` empty / set | `FAIL FORGE_BOT_LOGIN ... no agent result would be trusted` / `PASS` with the login in code font | closed | preflight.py:101-104@470a3f9 | test_preflight.py::Preflight.test_engine_configuration ("no bot login") | protected |
| B-PRE-007 | `in_list(needle, text)` | allowlist text from `ALLOWED` | text split on newlines; on each line everything after the first `#` is dropped; split on commas; spaces and tabs removed inside each entry; compare whole entry, case-insensitive; empty entries ignored. So `o/r, x/y # note` lists both, `o/r x/y` (space only) is one entry `o/rx/y` | n/a | preflight.py:66-73@470a3f9 | test_preflight.py::Preflight.test_the_one_allowlist ("case insensitive", "not in variable") | protected (case, absent); GAP for newline separators, `#` comments, internal spaces |
| B-PRE-008 | step 2 | target in / not in `ALLOWED` | `PASS FORGE_ALLOWED_TARGETS lists the target` / `FAIL ... the orchestrator would skip every event` | closed | preflight.py:107-110@470a3f9 | test_preflight.py::Preflight.test_the_one_allowlist | protected |
| B-PRE-009 | step 3 | `TARGET_TOKEN` empty | `FAIL App token could not be created ...`; all target checks (bot match, readability, permission, labels, caller, pinned ref) are skipped; steps 4 and 5 still run | closed | preflight.py:113-115@470a3f9 | test_preflight.py::Preflight.test_the_app_token ("no token") | protected |
| B-PRE-010 | step 3 | token exists | `PASS App token created for the target only` | n/a | preflight.py:117@470a3f9 | test_preflight.py::Preflight.test_everything_in_order | protected |
| B-PRE-011 | bot comparison | `APP_SLUG` empty | `WARN bot login ... not compared` (does not fail the run) | open (check skipped) | preflight.py:118-120@470a3f9 | GAP: empty `APP_SLUG` gives WARN and exit 0 | GAP |
| B-PRE-012 | bot comparison | `BOT_LOGIN` equals `<slug>[bot]` case-insensitively / differs | `PASS` / `FAIL ... its results would not be trusted` | closed | preflight.py:121-124@470a3f9 | test_preflight.py::Preflight.test_the_app_token ("bot login differs"); match is implicit in `test_everything_in_order` | protected |
| B-PRE-013 | target readability | `gh api repos/{target} --jq .full_name` succeeds / fails (any non-zero exit, including empty output with exit 0 counting as success) | `PASS target repository` / `FAIL ... not readable with the App token` | closed | preflight.py:126-129@470a3f9 | test_preflight.py::Preflight.test_the_app_token ("target unreadable") | protected |
| B-PRE-014 | permission lookup | `ACTOR` fullmatches `[A-Za-z0-9-]+` and the lookup returns a non-blank permission | `PASS permission lookup` naming the actor and permission | n/a | preflight.py:131-135@470a3f9 | test_preflight.py::Preflight.test_the_app_token ("permission lookup") | protected |
| B-PRE-015 | permission lookup | `ACTOR` has other characters (for example `x[bot]`), or the call fails or returns blank | `FAIL permission lookup ... cannot read collaborator permissions`; the API is not even called for a non-matching actor | closed | preflight.py:132-137@470a3f9 | GAP: a failing lookup and a bracketed actor give FAIL | GAP |
| B-PRE-016 | labels | any of `forge`, `ready-for-dev`, `clarified` not among the repository's labels (all pages, `--paginate`, `per_page=100`); a failed call counts as all missing | `INFO labels missing: ...` (never FAIL: the engine creates labels when a request starts); all present: `PASS` | open (informational) | preflight.py:139-145@470a3f9 | test_preflight.py::Preflight.test_labels_and_no_config ("labels missing is only info") | protected |
| B-PRE-017 | caller workflow | `.github/workflows/forge.yml` missing, empty, or undecodable base64 | `FAIL caller workflow ... is missing in the target`; `decode` returns `""` on empty input, on bad base64 or non-UTF-8 | closed | preflight.py:55-64,148-150@470a3f9 | test_preflight.py::Preflight.test_the_caller ("no caller") | protected |
| B-PRE-018 | caller workflow | first `uses: <x>@<ref>` and first `engine-ref: <ref>` are located by regex (`^[ \t]*uses:...`, `^[ \t]*engine-ref:...`, multi-line, first match each) | no match for either -> `FAIL no uses: ...@ref or no engine-ref found`; note a `uses:` of any other action earlier in the file would be taken as the caller's | closed | preflight.py:152-157@470a3f9 | GAP: caller file with no `engine-ref`; and one with another `uses:` first | GAP |
| B-PRE-019 | caller workflow | `<` appears in either ref | `FAIL still has the <TAG-OR-SHA> placeholder` | closed | preflight.py:158-159@470a3f9 | test_preflight.py::Preflight.test_the_caller ("placeholder pin") | protected |
| B-PRE-020 | caller workflow | `uses` ref differs from `engine-ref` | `FAIL ... must be the same` | closed | preflight.py:160-161@470a3f9 | test_preflight.py::Preflight.test_the_caller ("pins differ") | protected |
| B-PRE-021 | caller workflow | repository part of `uses` (text before `/.github/`) differs from `ENGINE_REPO`, case-insensitive | `FAIL calls <x>, not this engine (<engine>)` | closed | preflight.py:162-163@470a3f9 | GAP: caller pointing at another engine repository (the test caller uses `eng/forge`, equal to `ENGINE_REPO`) | GAP |
| B-PRE-022 | caller workflow | ref is 40 lowercase hex / anything else | `PASS pinned to a full commit SHA, both places equal` / `WARN pinned to <ref>, which is not a full commit SHA: a tag can move` (WARN does not fail the run) | open (WARN) | preflight.py:164-167@470a3f9 | test_preflight.py::Preflight.test_the_caller ("tag pin warns", "pinned to a SHA") | protected |
| B-PRE-023 | pinned ref | `cref` matches `[A-Za-z0-9._/-]+` and has no `<`; this block runs even when the caller row above was FAIL, as long as the ref is well formed | reads `repos/{engine}/contents/.github/forge/intake.py?ref={cref}` with the engine token; non-empty decoded content -> `PASS pinned ref ... intake exists at <ref>`; empty or call failed -> `FAIL ... the caller would fail`. At 470a3f9 the only file looked for is `intake.py` (the working tree looks for `intake.cs`, then `intake.py`: see B-LEG-013) | closed | preflight.py:169-176@470a3f9 | test_preflight.py::Preflight.test_the_pinned_ref_must_exist_in_the_engine | protected |
| B-PRE-024 | engine workflows | the six names `forge-ba-claude`, `forge-planner-claude`, `forge-coder-claude`, `forge-reviewer-claude`, `forge-orchestrator`, `forge-intake` must each appear among `.workflows[]` with `state == "active"` (first 100, no pagination) | all present: `PASS ... all six are active`; else `FAIL ... not active on the default branch: <names>`; a failed call gives all six missing. `forge-agent-claude`, `forge-dashboard`, `forge-preflight` are not checked | closed | preflight.py:24-25,178-185@470a3f9 | test_preflight.py::Preflight.test_engine_workflows | protected |
| B-PRE-025 | informational | always, last | two `INFO` rows: the dispatch token (`FORGE_DISPATCH_TOKEN`, lives in the target, cannot be checked) and Claude Code (token validity shows on the first agent run) | n/a | preflight.py:187-189@470a3f9 | test_preflight.py::Preflight.test_engine_configuration ("engine row") | protected |
| B-PRE-026 | summary | after the last row | prints a blank line and `**N failed, M warnings.**`; returns 0 iff `fails == 0` | n/a | preflight.py:37-42,75-78@470a3f9 | test_preflight.py::Preflight.test_everything_in_order; ::test_engine_configuration (exit code on missing Claude token) | protected |
| B-PRE-027 | read-only guarantee | whole run | no `-X POST/PUT/PATCH/DELETE`, no dispatch | n/a | preflight.py:44-47,126-185@470a3f9 | test_preflight.py::Preflight.test_nothing_is_changed | protected |
| B-PRE-028 | no target configuration read | whole run | the check never reads `.forge/config.yml` (ADR-0030); a target that still has one is not reported | n/a | preflight.py:147@470a3f9 | test_preflight.py::Preflight.test_labels_and_no_config ("no config needed") | protected |
| B-PRE-029 | `gh` helper | `gh` exits non-zero | returns `None`; `stdout` returned unstripped otherwise; token passed through `GH_TOKEN` of the child only | closed | preflight.py:44-47@470a3f9 | GAP: a direct test that a failing `gh` returns `None` and never raises (only exercised indirectly by the FAIL cases) | GAP |
| B-PRE-030 | no secret in output | whole run | tokens are never printed: only `HAS_*` flags, login, slug, permission, label names, ref strings | n/a | preflight.py:93-104,117,135@470a3f9 | GAP: assert that the output contains neither `TARGET_TOKEN` nor `ENGINE_TOKEN` values | GAP |

---

## 3. `.github/workflows/forge-preflight.yml`

### 3.1 Interface

| Item | Content |
| --- | --- |
| Trigger and inputs | `workflow_dispatch` only; one input `target` (`required: true`, `type: string`, description "Target repository, owner/name") (`forge-preflight.yml:12-18`). |
| Run title | `run-name: forge-preflight ${{ inputs.target }}` (`:10`). |
| Permissions | workflow level `contents: read`, `actions: read` (`:20-22`); no job override. |
| Concurrency | none declared. |
| Timeouts | job `check`: 10 minutes (`:28`). |
| Tokens | (1) the workflow's `github.token` as `ENGINE_TOKEN` (read of this repository's contents and workflow list, within `contents: read` and `actions: read`); (2) a GitHub App installation token scoped to the single target repository with `permission-issues: write`, `permission-pull-requests: read`, `permission-contents: read` (`:47-58`), the same grant the orchestrator requests; `issues: write` is requested although the script only reads. |
| Output | the table is written to stdout and appended to `$GITHUB_STEP_SUMMARY` through `tee -a` (`:73-75`). |

### 3.2 Behaviours

| id | trigger | condition | outcome | fail mode | citation | test | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-PRE-031 | workflow start | `workflow_dispatch` with `target` | only trigger; no push, schedule or call trigger | n/a | forge-preflight.yml:12-18@470a3f9 | test_workflow.py::Preflight.test_preflight_workflow | protected |
| B-PRE-032 | permissions | any run | workflow permissions are exactly `contents: read` and `actions: read` | closed | forge-preflight.yml:20-22@470a3f9 | test_workflow.py::Preflight.test_preflight_workflow | protected |
| B-PRE-033 | step "Split the target" | `TARGET` (from `inputs.target` through `env`, never inside the script text) does not match `^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$` | prints `::error::target must be owner/name`, exit 1, job fails before any token is created; otherwise writes `owner` and `repo` outputs with `${TARGET%%/*}` and `${TARGET##*/}` | closed | forge-preflight.yml:36-44@470a3f9 | test_workflow.py::Preflight.test_preflight_workflow asserts only that no `${{ }}` expression is inside `run` blocks; GAP: run the step's bash with a bad target | GAP |
| B-PRE-034 | step "Create a token scoped to the target repository" | `continue-on-error: true` | a failed token creation does not fail the job; the step outputs `token` and `app-slug` are then empty, which `preflight.py` reports as `FAIL App token` (B-PRE-009) | open at the step, closed in the check | forge-preflight.yml:46-58@470a3f9 | test_workflow.py::Preflight.test_preflight_workflow (asserts `continue-on-error` is `True` on the `app` step) | protected (flag); not-verified-here (that GitHub leaves the outputs empty) |
| B-PRE-035 | step "Run the checks" | secrets are passed by name only as flags | `HAS_APP_KEY: ${{ secrets.FORGE_APP_KEY != '' && '1' || '' }}` and the same for `HAS_CLAUDE` with `CLAUDE_CODE_OAUTH_TOKEN`; the secrets themselves never reach the script | closed | forge-preflight.yml:71-72@470a3f9 | test_workflow.py::Preflight.test_the_secrets_are_passed_by_name | protected |
| B-PRE-036 | step "Run the checks" | environment mapping | `TARGET` from the input; `ENGINE_REPO` = `github.repository`; `ENGINE_TOKEN` = `github.token`; `TARGET_TOKEN` = app token; `APP_SLUG` = app-slug output; `ACTOR` = `github.actor`; `ALLOWED` = `vars.FORGE_ALLOWED_TARGETS`; `BOT_LOGIN` = `vars.FORGE_BOT_LOGIN`; `APP_ID` = `vars.FORGE_APP_ID` | n/a | forge-preflight.yml:61-72@470a3f9 | GAP: assert each env key maps to the documented source | GAP |
| B-PRE-037 | step "Run the checks" | script run | `set -o pipefail; python3 .github/forge/preflight.py \| tee -a "$GITHUB_STEP_SUMMARY"`: the job fails when the script exits non-zero (pipefail), so a `FAIL` row fails the run | closed | forge-preflight.yml:73-75@470a3f9 | test_workflow.py::Preflight.test_preflight_workflow (asserts the last `run` contains the python3 command); pipefail itself: not-verified-here | protected (command); not-verified-here (summary and pipefail on GitHub) |
| B-PRE-038 | checkout | `sparse-checkout: .github/forge`, `persist-credentials: false`, action pinned to a full SHA (v7.0.1) | only the script folder is checked out; no credential left in the workspace | closed | forge-preflight.yml:30-34@470a3f9 | test_workflow.py::Preflight.test_preflight_workflow (SHA pins; asserts all `uses` are SHA pinned) | protected |
| B-PRE-039 | Python runtime | `python3` of the `ubuntu-latest` image, no `setup-python`, standard library only | not pinned to a version | n/a | forge-preflight.yml:25-27,75@470a3f9 | GAP: none possible without a runner; recorded as an assumption | not-verified-here |

---

## 4. `.github/forge/dashboard/build_status.py`

### 4.1 Inputs, outputs, side effects, exit codes

| Item | Content |
| --- | --- |
| Inputs | `argv[1]`: output path (required: a missing argument raises `IndexError` after the `gh` call, traceback, exit 1). Environment: `GH_TOKEN` (used by `gh`), `GITHUB_REPOSITORY` (default `LuisiitoDev/agentic-forge`). GitHub data: `gh run list --repo <repo> --limit 300 --json databaseId,displayTitle,status,conclusion,createdAt,updatedAt,url,event`. `databaseId` and `event` are fetched but never used. |
| Outputs | A JSON file: `{"generated": <UTC ISO seconds>, "stages": ["ba","planner","coder","reviewer"], "requests": [...]}`; each request `{"target","issue"(int),"stages":{agent:{"state","run_url","started","updated"}},"updated","state"}`; requests ordered by `updated` descending; written with `ensure_ascii=False`, `indent=2`, no trailing newline. Prints `N requests written to <path>` to stdout. |
| Side effects | One `gh run list` call (read only), one file written (overwritten). The `gh` call lists runs of **all** workflows of the repository (no `--workflow` filter); only titles matching the agent pattern are used. |
| Exit codes | 0 on success. `gh` failure: `subprocess.run(check=True)` raises `CalledProcessError`, not caught, traceback, exit 1. Invalid JSON from `gh`: `JSONDecodeError`, exit 1. Output path not writable: `OSError`, exit 1. |
| Invariants | No model runs; output is a pure function of the run list plus the clock; runs come newest first, so the first run seen per stage is the latest. |
| Failure modes | A run whose title does not match is skipped silently; an unknown `conclusion` counts as `failed`. Only the latest 300 runs of the whole repository are considered, so a request can drop off the page when other workflows (the dashboard itself runs every 15 minutes) push its runs out of the window: not-verified-here as to when. |
| Security boundary | Reads with the workflow token (`actions: read`). Publishes target names, issue numbers and run URLs to GitHub Pages. Pages visibility (public or restricted) is not known from the code: not-verified-here. The agent runs are matched only by the `run-name` title, which the engine sets from validated inputs; a workflow run with a forged title would be shown, but the engine's workflows are the only ones in the repository that could produce such titles. |

### 4.2 Behaviours

| id | trigger | condition | outcome | fail mode | citation | test | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-DASH-001 | `list_runs` | always | `gh run list --repo <repo> --limit 300 --json <FIELDS>`, parsed with `json.loads(out or "[]")` (empty output = no runs); non-zero exit raises | closed (crash, no file written) | build_status.py:17,20-25@470a3f9 | GAP: run `build_status.py` with the fake `gh` (add a `run list` handler) and assert the command line and parse | GAP |
| B-DASH-002 | `build` | `displayTitle` matches `^forge-(ba\|planner\|coder\|reviewer)-claude (\S+?)#(\d+)$` | the run belongs to request `target#issue` (issue as int); anything else (orchestrator, intake, dashboard runs, titles with trailing space or other agents) is skipped. `forge-ba-claude o/r#05` gives issue 5 | n/a | build_status.py:16,48-52@470a3f9 | GAP: title matching table (matching, extra text, trailing space, `#05`) | GAP |
| B-DASH-003 | `build` | several runs for the same agent and request | the first one in list order (newest first) is kept; older ones are ignored for the stage but still raise the request's `updated` (`max` of ISO strings) | n/a | build_status.py:54-62@470a3f9 | GAP: two runs of the same stage, keep the newest | GAP |
| B-DASH-004 | `stage_state` | `status` is not `completed` | `in_progress` -> `running`; every other status (`queued`, `waiting`, `requested`, `pending`) -> `queued` | n/a | build_status.py:28-30@470a3f9 | GAP: status table | GAP |
| B-DASH-005 | `stage_state` | `status == completed` | `success` -> `success`; `failure` -> `failed`; `cancelled` -> `cancelled`; anything else (`timed_out`, `skipped`, `neutral`, `action_required`, empty, `None`) -> `failed` (run) | closed (unknown counts as failed) | build_status.py:31@470a3f9 | GAP: conclusion table | GAP |
| B-DASH-006 | `request_state` | any stage `failed` | `failed` | n/a | build_status.py:36-37@470a3f9 | GAP | GAP |
| B-DASH-007 | `request_state` | no failed stage; any stage `running` or `queued` | `running` | n/a | build_status.py:38-39@470a3f9 | GAP | GAP |
| B-DASH-008 | `request_state` | no failed, no running or queued; reviewer stage is `success` | `waiting_human` ("a human approves and merges") | n/a | build_status.py:40-41@470a3f9 | GAP | GAP |
| B-DASH-009 | `request_state` | otherwise | `done` if any stage exists (so a request with only `ba` finished successfully, or with only a `cancelled` stage, shows `done` although the pipeline is mid-way: the state is derived from runs, not from the request's labels); `idle` is returned only for an empty stage map, which `build` never produces | open (a mid-way request can read `done`) | build_status.py:42@470a3f9 | GAP: `ba` success only -> `done`; cancelled only -> `done` (both run) | GAP |
| B-DASH-010 | `build` output shape | after grouping | each request's `stages` is rebuilt in the fixed order ba, planner, coder, reviewer (only those present); requests sorted by `updated` descending; top-level `stages` list is the full order; `generated` is `datetime.now(utc).isoformat(timespec="seconds")` (ends `+00:00`) | n/a | build_status.py:63-71@470a3f9 | GAP: output shape and ordering | GAP |
| B-DASH-011 | `main` | `argv[1]` given | writes the JSON, prints the count line, exit 0; `GITHUB_REPOSITORY` unset defaults to `LuisiitoDev/agentic-forge` | closed on errors (traceback) | build_status.py:74-83@470a3f9 | GAP | GAP |

---

## 5. `.github/workflows/forge-dashboard.yml`

### 5.1 Interface

| Item | Content |
| --- | --- |
| Triggers | `schedule` cron `*/15 * * * *`; `push` to `main` filtered to paths `site/**`, `.github/forge/dashboard/**`, `.github/workflows/forge-dashboard.yml`; `workflow_dispatch` (no inputs) (`forge-dashboard.yml:8-14`). |
| Run title | none declared (default run title). The dashboard's own runs therefore never match the status-page title pattern. |
| Permissions | workflow `contents: read`; job `build`: `actions: read`, `contents: read`, `pages: read`; job `deploy`: `pages: write`, `id-token: write` (`:16-18,28-31,49-51`). |
| Concurrency | group `forge-dashboard`, `cancel-in-progress: false` (`:19-21`): a running deployment is never cancelled, a newer one waits. |
| Timeouts | both jobs 5 minutes (`:27,47`). |
| Tokens | `secrets.GITHUB_TOKEN` as `GH_TOKEN` for `gh run list` (`:36`); the `deploy` job uses the OIDC token (`id-token: write`) implicitly through `actions/deploy-pages`. |
| Steps | build: `actions/checkout@v4` (tag, not a SHA), `python3 .github/forge/dashboard/build_status.py site/data/runs.json`, `actions/configure-pages@v5`, `actions/upload-pages-artifact@v3` with `path: site`; deploy: `actions/deploy-pages@v4`, environment `github-pages`. The workflow's header says it needs Settings > Pages > Source = "GitHub Actions" (`:6`): a precondition, not verified here. |

### 5.2 Behaviours

| id | trigger | condition | outcome | fail mode | citation | test | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-DASH-012 | schedule | every 15 minutes (cron, on the default branch) | rebuilds and redeploys the status page; GitHub may delay or skip scheduled runs | n/a | forge-dashboard.yml:9-10@470a3f9 | GAP: parse the YAML and assert triggers, as `test_workflow.py` does for the other workflows (none exists for the dashboard) | not-verified-here (schedule behaviour) |
| B-DASH-013 | push to `main` | changed path under `site/`, `.github/forge/dashboard/`, or this workflow file | same build and deploy | n/a | forge-dashboard.yml:11-13@470a3f9 | GAP: same | GAP |
| B-DASH-014 | build job | any trigger | `build_status.py` runs with `GH_TOKEN` and `GITHUB_REPOSITORY` and overwrites `site/data/runs.json` in the runner's checkout (the committed file is a placeholder and is not changed in git); then the whole `site/` folder is uploaded as the Pages artifact | closed (a failing script fails the job, so the previously deployed page stays) | forge-dashboard.yml:33-42@470a3f9 | GAP: a workflow structure test for the dashboard | GAP |
| B-DASH-015 | deploy job | `needs: build`, environment `github-pages` | deploys the artifact; the page URL is the `page_url` output | closed | forge-dashboard.yml:44-57@470a3f9 | GAP | not-verified-here |
| B-DASH-016 | concurrency | a second run starts while one is deploying | queued behind it, never cancels it | n/a | forge-dashboard.yml:19-21@470a3f9 | GAP | not-verified-here |
| B-DASH-017 | action pinning | `actions/checkout@v4`, `configure-pages@v5`, `upload-pages-artifact@v3`, `deploy-pages@v4` use tags | not SHA pinned, unlike the engine's other workflows (`test_workflow.py` asserts SHA pins only for the preflight and agent workflows) | open (a moved tag changes the deployed code) | forge-dashboard.yml:33,39,40,57@470a3f9 | GAP: pin test for the dashboard (or record the exception) | GAP |
| B-DASH-018 | runs list scope | the `gh run list` is not filtered to the agent workflows | the limit of 300 is shared with every other run of the repository (orchestrator, intake, dashboard every 15 minutes, preflight) | open (older requests silently disappear) | forge-dashboard.yml:38@470a3f9; build_status.py:20-25@470a3f9 | GAP: not testable without a large fake run list | GAP |

---

## 6. Divergences and docs notes seen while reading these components

- `deliver.yaml_status` (B-YAML-030) is a second, different reader of the same `status:` line.
- `test_preflight.py` fixtures still write `contents/.forge/config.yml` and name the fake engine file `engine-targets.json` and the engine file `intake.py` (`test_preflight.py:34,36`); both are leftovers, behaviour is unaffected (see `60-legacy-and-decisions.md`).
- `forge-preflight.yml` requests `permission-issues: write` for a read-only check (B-PRE-034 context); the script does not need it.
- `docs/first-run-checklist.md` is the document the preflight points at (docstring `preflight.py:2`); not compared line by line here.
