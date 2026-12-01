# 46 - Test suite at 470a3f9

Reference commit: `470a3f9` (the `main` merge of PR #80). Method: `git worktree add --detach <scratchpad>/head-tests 470a3f9`, then `python3 .github/forge/tests/run.py` from the worktree root, then `git worktree remove --force`. The working tree of the feature branch was not used.

## Tools

| Tool | Present | Notes |
|---|---|---|
| python3 | yes (`/usr/bin/python3`) | |
| PyYAML (`import yaml`) | yes | used by `test_workflow.py` |
| jq | yes (`/usr/bin/jq`) | used by `tests/bin/gh` to apply `--jq` filters |
| yq | yes (`/opt/homebrew/bin/yq`) | |
| gh | yes (`/opt/homebrew/bin/gh`) | not used by the tests; `tests/bin` shadows it on PATH |
| git | yes | used by `test_deliver.py`, `test_guard.py`, `test_claude_scripts.py`, `test_workflow.py::Repository` |
| .NET SDK | not needed | no C# at this commit |

No tool was missing.

## Result

- Command exit code: 0.
- `Ran 159 tests in 117.067s` then `OK`. Failures: 0. Errors: 0. Skipped: 0 (none reported).
- Wall time about 1 min 57 s (62 s user, 37 s system).
- Output was 159 dots and no failure text.

## Noise on stderr (not failures)

Two `::warning::workflow_dispatch refused (HTTP 403: Resource not accessible by personal access token (***)). The dispatch token needs Actions: write on eng/forge (ADR-0031); sending repository_dispatch, which needs Contents: write, instead.` lines. They come from `test_intake.py::Send.test_a_token_without_actions_write_falls_back_to_repository_dispatch` and `Send.test_the_error_never_shows_the_token`, which provoke the 403 on purpose with the fake gh (`WF_DISPATCH_403=1`). They are expected output of the intake fallback path.

## Caveats

- All tests use the fake `gh` (`tests/bin/gh`, `tests/bin/gh-fake`) or static file checks. Nothing here ran against real GitHub (`not-verified-here` for any behaviour that depends on real GitHub or the real `claude`/`awf` binaries).
- `test_workflow.py::Repository.test_no_broken_relative_link_in_the_markdown_files` and `test_no_shell_script_is_left` use `git ls-files` in the worktree, so they depend on the tracked files at 470a3f9.
- The worktree was removed after the run.
