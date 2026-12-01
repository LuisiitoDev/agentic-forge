# 11 - Intake baseline

- Reference commit: `470a3f9` (all citations are `path:start-end@470a3f9`, read with `git show 470a3f9:<path>`).
- Sources: `.github/forge/intake.py` (whole file, 127 lines), `.github/workflows/forge-intake.yml` (68 lines), `.github/forge/templates/forge-caller.yml` (20 lines).
- Tests read: `.github/forge/tests/test_intake.py` (162 lines), `.github/forge/tests/test_workflow.py` (class `Intake`, lines 44-69), fake `gh` in `.github/forge/tests/bin/gh`, and `test_preflight.py` for the caller check (belongs to the preflight baseline).
- Status values: `protected` (a test asserts it), `GAP` (no test asserts it), `not-verified-here` (only observable on real GitHub).
- Abbreviations: `I = .github/forge/intake.py`, `W = .github/workflows/forge-intake.yml`, `C = .github/forge/templates/forge-caller.yml`, `TI = .github/forge/tests/test_intake.py`, `TW = .github/forge/tests/test_workflow.py`.

## 1. Component summary

The intake turns one `issues/labeled` event of a target repository into one dispatch to the engine repository, or into nothing. It is an early filter, never the security boundary (`I:4-6`, `W:7-8`): the orchestrator holds the only allowlist and re-checks sender and approval policy. It runs in the target's event context, called from a thin caller workflow the target owns.

Flow: target `forge.yml` (template C) -> `uses` reusable `forge-intake.yml` (W) -> checkout of the engine at `engine-ref` -> `python3 engine/.github/forge/intake.py` -> `decide(env)` -> `send(payload, env)` -> `gh api` POST to the engine repository (`workflow_dispatch` of `forge-orchestrator.yml`; on HTTP 403 only, `repository_dispatch` event `forge`).

### 1.1 Inputs

Environment variables read by `intake.py` (all set by W step "Decide and dispatch", `W:54-67`):

| Variable | Read at | Meaning | Source in W |
|---|---|---|---|
| `EVENT_NAME` | I:35 | event name | `github.event_name` |
| `ACTION` | I:35 | event action | `github.event.action` |
| `REPO` | I:46 | target `owner/name` | `github.repository` |
| `SENDER` | I:41,50 | login of the person who acted | `github.event.sender.login` |
| `SENDER_TYPE` | I:42 | `User` / `Bot` / ... | `github.event.sender.type` |
| `ISSUE` | I:52,65 | issue number | `github.event.issue.number` |
| `IS_PR` | I:54 | string `true` when the issue is a pull request | `github.event.issue.pull_request != null` |
| `LABEL` | I:57 | label just added | `github.event.label.name` |
| `LABELS_JSON` | I:113 | JSON list of the issue's label names (default `[]`) | `toJSON(github.event.issue.labels.*.name)` |
| `ISSUE_LABELS` | I:61 | newline-joined label names; derived by `main` from `LABELS_JSON`, overwriting any inherited value (`I:113`) | derived |
| `BOT_LOGIN` | I:41 | login of the engine's bot; forced to `""` by `main` (`I:112`), settable only when `decide` is called directly | derived |
| `DELIVERY` | I:66 | delivery id, `run-<run_id>-<run_attempt>` | `W:64` |
| `ENGINE_REPO` | I:79,103 | repository receiving the dispatch (`LuisiitoDev/agentic-forge`) | `W:65` |
| `ENGINE_BRANCH` | I:95 | ref of the `workflow_dispatch`; falls back to `main` when unset or empty | `W:66` (`main`) |
| `DISPATCH_TOKEN` | I:89 | token used for the POST | `secrets.dispatch-token` (`W:67`) |
| `GH_TOKEN` (ambient) | I:80 | never used: overridden by `DISPATCH_TOKEN` for each `gh` call | n/a |

Files: none read or written by `intake.py`. Arguments: none. `gh` is used as an external tool on `PATH`.

### 1.2 Outputs

- stdout: one line, the decision (`ignore <reason>` or `dispatch <payload json>`), always printed (`I:114-115`). When the decision is `dispatch` and the send works, a second line `dispatched` (`I:122`). On HTTP 403 the line `::warning::workflow_dispatch refused (...)` is also printed on stdout (`I:102-103`).
- stderr: the `RuntimeError` message when the send fails (`I:120`).
- No GitHub Actions step outputs, no files.
- Side effect on GitHub: one `workflow_dispatch` of `forge-orchestrator.yml` on the engine repository, or (403 fallback) one `repository_dispatch` event `forge`.

### 1.3 Side effects (every external call)

| Call | When | Citation |
|---|---|---|
| `gh api -X POST repos/<ENGINE_REPO>/actions/workflows/forge-orchestrator.yml/dispatches --input -` with token `DISPATCH_TOKEN` | the decision is `dispatch` and a token exists | I:79-80,96 |
| `gh api -X POST repos/<ENGINE_REPO>/dispatches --input -` with token `DISPATCH_TOKEN` | only when the first call failed and its message starts `HTTP 403` | I:105 |

No `git` calls, no comments, no labels, no reads from GitHub. Workflow-level side effect: one `actions/checkout` of the engine (`W:43-51`).

### 1.4 Exit codes

| Code | Condition | Citation |
|---|---|---|
| 0 | decision is `ignore` (any reason); or `dispatch` and the send succeeded | I:116-123 |
| 1 | `send` raised `RuntimeError` (no token, non-403 failure, or both calls failed) | I:119-121 |
| 1 (traceback) | any other exception in `main` (see B-INTK-030, B-INTK-033); `not-verified-here` on real runners | I:110-123 |

### 1.5 Invariants

1. `decide` returns exactly one line and never contains a newline in an `ignore` reason; the reason is a fixed string and never echoes an input (`I:38,43,48,51,53,55,59,62`; tested, TI:101-107 and I-17 at TI:89-90).
2. Reasons are fixed; `decide` is deterministic for the same env (TI:107).
3. Case of the target is preserved in the payload (`I:65`; TI:97-99).
4. The intake never reads issue titles, bodies, comment text or other label data than names (`I:5-6`; the env list in W:54-67 carries none).
5. No allowlist of targets exists in the intake (`I:45`; TW:65-69).
6. A missing token never falls back to ambient `GH_TOKEN` (`I:78,89-91`; TI:156-158).
7. Event values reach the script only through `env`, never through `${{ }}` inside `run` (`W:15,68`; TW:52).

### 1.6 Failure modes

| Situation | Behaviour | Fail mode |
|---|---|---|
| Event not `issues/labeled` | ignore, exit 0 | closed (nothing dispatched) |
| Any malformed value | ignore, exit 0 | closed |
| No dispatch token | `RuntimeError`, exit 1, no `gh` call | closed |
| workflow_dispatch fails non-403 | exit 1, no fallback | closed |
| workflow_dispatch 403 | fallback to repository_dispatch; if that fails, exit 1 | closed (raises) |
| `gh` binary missing, `ENGINE_REPO` unset, invalid `LABELS_JSON` | uncaught exception, exit 1 | closed (nothing dispatched), but message is a traceback |

### 1.7 Trust boundary (as observed in code)

- Untrusted inputs: every event value (`SENDER`, `LABEL`, `REPO`, `ISSUE`, label names). Each used value is validated by regex (repo, sender, issue) or by exact match against a closed list (label) before it enters the payload (`I:46-62`).
- The caller workflow lives in the target and the target controls it (`W:8-9`); nothing in the intake is trusted because of that. The caller can pass any `engine-ref` and any secret; it can also skip the intake and call `workflow_dispatch` itself only with a token it already owns.
- The only credential is `dispatch-token`, a secret of the caller resolved against the target (`W:10-13`, `not-verified-here`). It is used for the checkout (`W:48`) and for the POST (`I:80`). Per `W:19-20` it needs Actions: write on the engine (Contents: read if private); a legacy token with Contents: write works only through the fallback (`I:87-88`).
- Workflow `permissions: {}` (`W:35`) gives the intake job's own `GITHUB_TOKEN` no permissions; `persist-credentials: false` (`W:51`) keeps the token out of the checked-out git config.
- The intake does not authorise: it does not check write access, the allowlist (`FORGE_ALLOWED_TARGETS`, held by the orchestrator, ADR-0032) or self-approval. It only drops the events that can never be valid and the engine's own bot.
- What is never read: issue title, issue body, comment text and any label other than by name (`I:5-6`).

## 2. Behaviours: `intake.py` decision (`decide`)

| id | trigger | condition | outcome | fail mode | citation | test | status |
|---|---|---|---|---|---|---|---|
| B-INTK-001 | `decide` called | `EVENT_NAME/ACTION` is anything but `issues/labeled` (includes `issues/opened`, `issues/unlabeled`, `issue_comment/*`, `push`, empty) | `ignore event not handled`; labels are the only trigger, a comment never starts anything (ADR-0029) | closed | I:35-38 | TI::Decide.test_events, TI::Decide.test_comments_never_trigger | protected |
| B-INTK-002 | event passed B-INTK-001 | `SENDER_TYPE == "Bot"` (exact, case-sensitive) | `ignore sender is a bot` | closed | I:41-43 | TI::Decide.test_bots ("I-08 type Bot") | protected |
| B-INTK-003 | same | `SENDER` lowercased ends with `[bot]` (so `X[BOT]` too) | `ignore sender is a bot` | closed | I:41-43 | TI::Decide.test_bots ("I-08 [bot] suffix": `someone[bot]`) | protected (lower-case suffix only; the upper-case suffix `X[BOT]` is GAP: assert `ignore` for `SENDER="X[BOT]"`) |
| B-INTK-004 | same | `BOT_LOGIN` non-empty and equals `SENDER`, both lowercased | `ignore sender is a bot` | closed | I:41-43 | TI::Decide.test_bots ("I-08 BOT_LOGIN case", "I-08 BOT_LOGIN plain") | protected |
| B-INTK-005 | same | `BOT_LOGIN` empty | the BOT_LOGIN rule never matches (an empty sender is then caught by B-INTK-007) | closed | I:42 | none: `main` always passes empty (B-INTK-031) and no test passes empty BOT_LOGIN with an empty SENDER | GAP: assert `decide(BOT_LOGIN="", SENDER="")` is `ignore malformed sender`, not `ignore sender is a bot` |
| B-INTK-006 | `decide` called | `REPO` does not fullmatch `[A-Za-z0-9._-]+/[A-Za-z0-9._-]+` (checked after the bot rule); trailing newline rejected (fullmatch) | `ignore malformed target` | closed | I:46-48 | TI::Decide.test_no_allowlist_here (cases `app`, `me/app/extra`, `me/a pp`, `/app`, `me/`, `me/app;x`, `me/app\n`) | protected |
| B-INTK-007 | same | `SENDER` does not fullmatch `[A-Za-z0-9-]+(\[bot\])?` | `ignore malformed sender`; reason never echoes the value | closed | I:50-51 | TI::Decide.test_malformed_values (I-13 and I-17: spaces, quotes, `$(`, backtick, newline, `;`, empty, `alice\n`) | protected |
| B-INTK-008 | same | `ISSUE` does not fullmatch `[1-9][0-9]*` (rejects `0`, `007`, `-1`, empty, `7.5`, `7\n`) | `ignore malformed issue number` | closed | I:52-53 | TI::Decide.test_malformed_values (I-12) | protected |
| B-INTK-009 | same | `IS_PR == "true"` (exact string) | `ignore pull request`; applies to every label, including `forge` | closed | I:54-55 | TI::Decide.test_clarified ("I-07 pull request", "I-07 pr on label event") | protected |
| B-INTK-010 | same | `LABEL` not exactly one of `forge`, `ready-for-dev`, `clarified`, `retry` (case-sensitive, no trimming) | `ignore label not handled` | closed | I:24-26,57-59 | TI::Decide.test_labels (`bug`, `forge:claude`, `not-forge`, `forge `, `Forge`, empty) | protected |
| B-INTK-011 | `LABEL` is `clarified` or `retry` | the line `forge` is not among the newline-split `ISSUE_LABELS` (whole-line match, so `not-forge`, `forge:claude` do not count) | `ignore label is not on a request` | closed | I:27,60-62 | TI::Decide.test_clarified ("I-06" three cases), TI::Decide.test_labels ("I-02 retry without forge") | protected |
| B-INTK-012 | `LABEL` is `clarified` or `retry` and `forge` is among the labels | none other | proceeds to the payload | n/a | I:61-67 | TI::Decide.test_clarified (clarified), TI::Decide.test_labels (retry) | protected |
| B-INTK-013 | `LABEL` is `forge` or `ready-for-dev` | `ISSUE_LABELS` is not consulted (empty list still dispatches); the orchestrator decides whether a request exists | proceeds to the payload | n/a | I:57-62 | TI::Decide.test_labels (I-01, I-02 with `ISSUE_LABELS=""`) | protected |
| B-INTK-014 | all checks passed | none | returns `dispatch ` + compact JSON with keys in this order: `event`, `action`, `target`, `issue` (int), `sender`, `delivery`, `label`; separators `,` and `:` without spaces; values copied verbatim (target and sender keep their case; `delivery` is not validated) | n/a | I:64-67 | TI::Decide.test_payload (compares parsed dict and `issue` is `int`) | protected for content; GAP for key order and compact separators: assert the exact string |
| B-INTK-015 | any `ignore` | none | exactly one line, begins `ignore `, no newline, no input echoed; same env gives same output | n/a | I:33-62 | TI::Decide.test_ignore_is_one_line_and_deterministic, TI::Decide.test_malformed_values (I-17) | protected |
| B-INTK-016 | check order | the checks run in this order: event, bot, repo, sender, issue, PR, label, forge-on-request. A bot with a malformed sender reports `sender is a bot`; a PR with a bad label reports `pull request` | the first failing check names the reason | n/a | I:37-62 | none asserts the reason text of any ignore | GAP: assert the full reason string per case and the order for two simultaneous faults |
| B-INTK-017 | `decide` with a missing key | `env.get(k, "")` makes a missing key an empty string | falls to the first check it fails; `decide` does not raise for missing keys | closed | I:34 | none (every test supplies DEFAULTS) | GAP: assert `decide({})` is `ignore event not handled` |
| B-INTK-018 | the unreachable branch | `(\[bot\])?` in the sender pattern can never match a sender that reaches it, because a `[bot]` suffix is rejected by B-INTK-003 first | no outcome; documented as dead pattern | n/a | I:42,50 | none | GAP (observation only): no test needed beyond B-INTK-003 |
| B-INTK-019 | sender with an underscore (GitHub Enterprise Managed User style login) or any character outside `[A-Za-z0-9-]` | pattern excludes `_` | `ignore malformed sender`; whether real logins of such users contain `_` is not verified | closed | I:50-51 | TI::Decide.test_malformed_values covers `;`, space and others but not `_` | GAP, not-verified-here: assert `a_b` is ignored (characterise) and check with real EMU logins |
| B-INTK-020 | what `decide` never reads | `decide` reads only the 11 env keys listed in 1.1; no title, body, comment text, label descriptions | n/a | closed | I:5-6,33-67 | TW::Intake covers no env list | GAP: statically assert that the `Decide` code reads only the listed keys, and that W:54-67 carries no title or body |

## 3. Behaviours: `intake.py` send (`send`, `_post`, `_gh_error`)

| id | trigger | condition | outcome | fail mode | citation | test | status |
|---|---|---|---|---|---|---|---|
| B-INTK-021 | `send` called | `DISPATCH_TOKEN` missing or empty | raise `RuntimeError("no dispatch token")`; no `gh` call; ambient `GH_TOKEN` is never used | closed | I:89-91 | TI::Send.test_no_token_never_falls_back_to_the_ambient_one (asserts `tokens.log` empty) | protected |
| B-INTK-022 | token present | none | POST `repos/<ENGINE_REPO>/actions/workflows/forge-orchestrator.yml/dispatches` with body `{"ref": ENGINE_BRANCH or "main", "inputs": {target, issue (as string), label, sender, delivery}}` compact JSON; `event` and `action` are not sent | n/a | I:92-96 | TI::Send.test_success (path and body) | protected |
| B-INTK-023 | any POST | token is passed as `GH_TOKEN` of the child process, overriding the environment | only `DISPATCH_TOKEN` is ever presented to `gh` | closed | I:77-80 | TI::Send.test_success (`tokens.log` equals `{dispatch-tok}` with an ambient token set) | protected |
| B-INTK-024 | first POST returns code 0 | none | `send` returns; no second call | n/a | I:97-98 | TI::Send.test_success (single event file) | protected |
| B-INTK-025 | `ENGINE_BRANCH` unset or empty | `env.get("ENGINE_BRANCH") or "main"` | `ref` is `main`; a set value is used verbatim | n/a | I:95 | test_success asserts `main` only when the key is absent | GAP: assert `ENGINE_BRANCH=""` gives `main` and `ENGINE_BRANCH=x` gives `x` |
| B-INTK-026 | first POST fails | first error line does not start with `HTTP 403` | raise `RuntimeError("dispatch failed: <first>")`; no repository_dispatch | closed | I:99-101 | TI::Send.test_failure_is_an_error_that_says_why (HTTP 404, no event written) | protected |
| B-INTK-027 | first POST fails | first error line starts with `HTTP 403` (any 403, including causes other than a missing Actions: write permission) | print `::warning::workflow_dispatch refused (<first>). The dispatch token needs Actions: write on <ENGINE_REPO> (ADR-0031); sending repository_dispatch, which needs Contents: write, instead.` on stdout, then POST `repos/<ENGINE_REPO>/dispatches` with `{"event_type":"forge","client_payload":<full payload>}` (payload includes `event`, `action`, integer `issue`) | n/a | I:102-105 | TI::Send.test_a_token_without_actions_write_falls_back_to_repository_dispatch (path and body) | protected for the request; GAP for the warning text: assert stdout contains `::warning::workflow_dispatch refused` |
| B-INTK-028 | repository_dispatch also fails | after a 403 | raise `RuntimeError("dispatch failed: <first>; repository_dispatch: <second>")` | closed | I:106-107 | TI::Send.test_the_error_never_shows_the_token (asserts message contains `HTTP 403` and not the token) | protected for the 403 part and masking; GAP for the exact two-part format: assert the full message |
| B-INTK-029 | `_gh_error(stderr, token)` | stderr text | returns the first line starting `HTTP `, else the first stderr line, else `no answer`; replaces the token with `***` (when token non-empty); removes every character outside printable ASCII (`[^ -~]`); truncates to 200 characters | closed (never prints the token) | I:70-74 | TI::Send.test_the_error_never_shows_the_token (masking; fake `gh` prints the token inside the `HTTP 403:` line) | protected for masking; GAP for the rest: unit-test the preference for the `HTTP ` line, empty stderr -> `no answer`, non-ASCII stripping, 200-character cut |
| B-INTK-030 | `send` with unusable environment | `ENGINE_REPO` unset (`KeyError`), `gh` missing (`FileNotFoundError`), `payload` not JSON or lacking keys (`json.JSONDecodeError` / `KeyError`) | exception is not a `RuntimeError`, so `main` does not catch it: traceback, exit 1, nothing dispatched | closed | I:79,92-93,119-121 | none | GAP, not-verified-here: assert `send` with no `ENGINE_REPO` raises KeyError (characterises the traceback path) |

## 4. Behaviours: `intake.py` entry point (`main`)

| id | trigger | condition | outcome | fail mode | citation | test | status |
|---|---|---|---|---|---|---|---|
| B-INTK-031 | script start | always | copy of `os.environ`; `BOT_LOGIN` forced to `""` (the App's bot is type `Bot`, already ignored) | n/a | I:111-112 | none (`main` is not called by any test) | GAP: run `main` with `SENDER=my-bot[bot]` and assert ignored by the suffix rule |
| B-INTK-032 | script start | `LABELS_JSON` set | `ISSUE_LABELS` = names joined by `\n`; unset or empty gives `[]` and an empty string; any `ISSUE_LABELS` in the environment is overwritten | closed | I:113 | none | GAP: run `main` with `LABELS_JSON='["forge","bug"]'` and `LABEL=retry` and assert dispatch |
| B-INTK-033 | `LABELS_JSON` invalid JSON, or valid but not a list of strings (for example `null`) | `json.loads`/`join` raise | uncaught exception, traceback, exit 1, nothing dispatched; whether GitHub's `toJSON` can produce such a value is not verified | closed | I:113 | none | GAP, not-verified-here: run `main` with `LABELS_JSON="null"` and assert exit 1 without a dispatch |
| B-INTK-034 | decision computed | any | prints the decision line to stdout, including for `dispatch` the full payload JSON (target, sender, issue, label, delivery) | n/a | I:114-115 | none | GAP: assert stdout first line for ignore and dispatch through `main` |
| B-INTK-035 | decision is `ignore` | none | no `send`; exit 0 (a faulty or hostile event never turns the target's check red) | closed | I:116,123 | none | GAP: run `main` with an ignored event and assert exit 0 and no `gh` call |
| B-INTK-036 | decision is `dispatch`, `send` succeeds | none | prints `dispatched`, exit 0 | n/a | I:117-123 | none | GAP: run `main` with the fake hub and assert stdout and exit 0 |
| B-INTK-037 | decision is `dispatch`, `send` raises `RuntimeError` | none | prints the message to stderr, exit 1 (target's check turns red) | closed | I:119-121 | none | GAP: run `main` with `DISPATCH_FAIL=1` and assert exit 1 and stderr |
| B-INTK-038 | the intake has no second allowlist | the source contains no `ALLOWED_TARGETS` word and no `targets.txt` | any well-formed repository is forwarded (`other/repo`, `ME/APP`) | n/a | I:45 ; W:11-14 | TI::Decide.test_no_allowlist_here, TW::Intake.test_no_second_allowlist | protected |

## 5. Behaviours: `forge-intake.yml` (reusable workflow)

| id | trigger | condition | outcome | fail mode | citation | test | status |
|---|---|---|---|---|---|---|---|
| B-WF-INTK-001 | called by a target workflow | the only trigger is `workflow_call` | no other event starts it | n/a | W:24-25 | TW::Intake.test_intake_workflow (`list(triggers) == ["workflow_call"]`) | protected |
| B-WF-INTK-002 | call | input `engine-ref` (string, required) and secret `dispatch-token` (required) | the caller must pass both or the call is rejected by GitHub | closed | W:26-34 | none | GAP, not-verified-here: statically assert `required: true` on both |
| B-WF-INTK-003 | workflow | `permissions: {}` at workflow level | the job's `GITHUB_TOKEN` has no scopes | closed | W:35 | TW::Intake.test_intake_workflow | protected |
| B-WF-INTK-004 | job `intake` | `runs-on: ubuntu-latest`, `timeout-minutes: 5`, no `concurrency`, no `if`, no `needs` | one job per call; two events give two independent runs; a hung job is killed at 5 minutes | closed | W:38-41 | none | GAP: assert `timeout-minutes == 5` and absence of `concurrency` |
| B-WF-INTK-005 | step 1 | `actions/checkout` pinned to a 40-character SHA (v7.0.1 comment); `repository: LuisiitoDev/agentic-forge` fixed; `ref: ${{ inputs.engine-ref }}`; `token: ${{ secrets.dispatch-token }}`; `sparse-checkout: .github/forge`; `path: engine`; `persist-credentials: false` | the engine code at the caller's pinned ref lands in `engine/`; a failed checkout fails the job before any dispatch | closed | W:43-51 | TW::Intake.test_intake_workflow (SHA pin, `persist-credentials` is False) | protected for pin and persist-credentials; GAP for repository, ref, sparse-checkout and path values |
| B-WF-INTK-006 | step 2 `env` | maps `EVENT_NAME` `github.event_name`; `ACTION` `github.event.action`; `REPO` `github.repository`; `SENDER` `github.event.sender.login`; `SENDER_TYPE` `github.event.sender.type`; `ISSUE` `github.event.issue.number`; `IS_PR` `github.event.issue.pull_request != null`; `LABEL` `github.event.label.name`; `LABELS_JSON` `toJSON(github.event.issue.labels.*.name)`; `DELIVERY` `run-<run_id>-<run_attempt>`; `ENGINE_REPO` and `ENGINE_BRANCH` constants (`LuisiitoDev/agentic-forge`, `main`); `DISPATCH_TOKEN` `secrets.dispatch-token` | in a called workflow `github.*` is the caller's event; no title, body or comment text is mapped | n/a | W:54-67 | none | GAP: parse W and assert the exact env map (and that no key references `title`, `body` or `comment`) |
| B-WF-INTK-007 | step 2 `run` | one command: `python3 engine/.github/forge/intake.py`; no `${{ }}` in `run` | the script's exit code is the job's | closed | W:15,68 | TW::Intake.test_intake_workflow (the only `run` equals the command; no expression in a `run`) | protected |
| B-WF-INTK-008 | runner | no `setup-python` step; the script relies on `python3` of the `ubuntu-latest` image and on the preinstalled `gh` | none | closed | W:40-68 | none | GAP, not-verified-here: depends on the runner image; only a real run proves it |
| B-WF-INTK-009 | dispatch target | the POST is made to `ENGINE_REPO` with `ref: ENGINE_BRANCH` (`main`), while the script and orchestrator code checked out come from `engine-ref` | the orchestrator that starts is the workflow on `main`, not the one at `engine-ref` | n/a | W:46-47,65-66 ; I:95 | none | GAP: documented observation; assert `ENGINE_BRANCH: main` in W |
| B-WF-INTK-010 | docs vs code | workflow header and step name describe "one repository_dispatch" and "the allowlist" (`W:3-4`, `W:43`); code sends `workflow_dispatch` first and has no allowlist (`I:84-88`, `I:45`) | listed as a documentation disagreement; the code is the baseline | n/a | W:3-4,43 ; I:84-88 | none | GAP (observation): no test; to be listed in the discrepancy register |
| B-WF-INTK-011 | caller secret resolution | `vars`/`secrets` resolve against the caller, so the engine's `FORGE_ALLOWED_TARGETS` is unreadable here | the intake has no allowlist (ADR-0032) | n/a | W:10-14 | TW::Intake.test_no_second_allowlist (absence only) | not-verified-here (resolution rule seen only on GitHub) |
| B-WF-INTK-012 | script exit 1 | send failed or traceback | the job fails; the failure shows in the target's checks | closed | W:68 ; I:119-121 | none | GAP, not-verified-here: needs a real failing run |

## 6. Behaviours: caller template (`templates/forge-caller.yml`)

| id | trigger | condition | outcome | fail mode | citation | test | status |
|---|---|---|---|---|---|---|---|
| B-WF-INTK-013 | target event | `on: issues: types: [labeled]` only | every label added to any issue or pull request of the target starts the caller; there is no `if` filter, so PR labels and every unrelated label start the intake job (filtered by the script) | n/a | C:8-10 | TW::Intake.test_caller_template (`triggers == {"issues": {"types": ["labeled"]}}`) | protected for the trigger; GAP for the absence of a job-level `if` |
| B-WF-INTK-014 | caller | `permissions: {}` | no scopes for the caller's token | closed | C:12 | TW::Intake.test_caller_template | protected |
| B-WF-INTK-015 | caller | job `forge` has `uses` and `with` only; no `steps`, no `run` ("no logic on purpose") | nothing executes in the target besides the called workflow | closed | C:5,14-20 | TW::Intake.test_caller_template (no job has `steps` or `run`) | protected |
| B-WF-INTK-016 | caller | `uses: LuisiitoDev/agentic-forge/.github/workflows/forge-intake.yml@<TAG-OR-SHA>` and `with: engine-ref: <TAG-OR-SHA>`; both must be replaced with the same release | the pinned workflow and the checked-out engine come from the same ref; a left placeholder is an invalid reference and the run fails | closed | C:2,16-18 | TW::Intake.test_caller_template (`uses` prefix and `engine-ref` present); equality and placeholder checks are done by preflight, TP: test_preflight.py:148-163 (mapped in the preflight baseline) | protected for shape; GAP for the template's two placeholders being identical |
| B-WF-INTK-017 | caller | `secrets: dispatch-token: ${{ secrets.FORGE_DISPATCH_TOKEN }}` | the target's secret `FORGE_DISPATCH_TOKEN` (repository or organization secret) is the token the intake uses | closed | C:2-4,19-20 | none | GAP: assert the secret mapping in the template; an unset secret reaches the script as empty and gives `no dispatch token` (B-INTK-021) |

## 7. Divergences and observations (for the discrepancy register)

1. W:3-4 and W:43 (and the intake spec) say the intake sends one `repository_dispatch` and checks "the allowlist"; code sends `workflow_dispatch` (I:96) and has no allowlist (I:45). Code is the baseline.
2. The sender pattern's `(\[bot\])?` is unreachable (B-INTK-018).
3. `GH_TOKEN` ambient is never used (`I:80`), yet W does not set it either.
4. Any HTTP 403 (not only a missing Actions: write permission) triggers the repository_dispatch fallback (B-INTK-027).
5. The dispatched `ref` is `main` while code comes from `engine-ref` (B-WF-INTK-009).

## 8. Tests read for this baseline

- `TI::Decide`: test_labels, test_events, test_comments_never_trigger, test_clarified, test_bots, test_no_allowlist_here, test_malformed_values, test_payload, test_ignore_is_one_line_and_deterministic.
- `TI::Send`: test_success, test_failure_is_an_error_that_says_why, test_a_token_without_actions_write_falls_back_to_repository_dispatch, test_the_error_never_shows_the_token, test_no_token_never_falls_back_to_the_ambient_one. Fake `gh` knobs: `WF_DISPATCH_403`, `DISPATCH_FAIL` (`tests/bin/gh:91-100`).
- `TW::Intake`: test_intake_workflow, test_caller_template, test_no_second_allowlist.
- The tests were read, not run, for this document.
