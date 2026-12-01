# Path, scope and sensitive-path divergences

Reference: Python source at `470a3f90a31069c698661f8a50d3624e93115a3a` (short id `470a3f9`). All source citations below name that commit.

## Count and comparison boundary

There are **four path-handling sites** in the requested comparison: orchestrator, validator, model router, and delivery. There are **ten named functions** in those sites: orchestrator `norm_path`, `scope_violations_of`, `norm_scope`, `sensitive_hits`, `unapproved_sensitive` (5); validator `norm`, `validate` (2); model router `norm`, `touches_sensitive` (2); delivery `plan_paths` (1). `deliver.plan_paths` does not normalize paths itself: it retrieves the newest trusted Planner `paths` list and returns a newline-delimited string. `deliver` passes that string to `validate`, where the validator normalizes allowed prefixes. Citations: `.github/forge/orchestrate.py:160-229@470a3f9`; `.github/forge/claude/validate_changes.py:21-75@470a3f9`; `.github/forge/claude/choose_model.py:44-54@470a3f9`; `.github/forge/claude/deliver.py:80-92,185-190@470a3f9`.

The table distinguishes normalization from the decision made by each consumer. “Scope” is the orchestrator allowlist comparison or validator's Coder path check. “Sensitive” is whether the supplied path is a hit for sensitive prefixes `A/B, .github, infra/`. Outputs are from the probe below, which loaded the source files obtained with `git show 470a3f9:<path>`.

## Normalizer probe output

Input values are shown literally, including the empty string and surrounding spaces. The four output columns are the actual return values of the named normalizers.

| Input | orchestrate.norm_path | orchestrate.norm_scope | validate.norm | choose_model.norm |
|---|---|---|---|---|
| `./a/b` | `a/b` | `a/b` | `a/b` | `a/b` |
| `/a/b` | `a/b` | `a/b` | `a/b` | `a/b` |
| `a/b/` | `a/b` | `a/b` | `a/b` | `a/b` |
| `A/B` | `a/b` | `A/B` | `A/B` | `a/b` |
| `a/../b` | `a/../b` | `a/../b` | `a/../b` | `a/../b` |
| `a//b` | `a//b` | `a//b` | `a//b` | `a//b` |
| `.hidden` | `.hidden` | `.hidden` | `.hidden` | `hidden` |
| `..` | `..` | `..` | `..` | `` |
| `./.github/x` | `.github/x` | `.github/x` | `.github/x` | `github/x` |
| `././A/b` | `./a/b` | `./A/b` | `./A/b` | `a/b` |
| `file..txt` | `file..txt` | `file..txt` | `file..txt` | `file..txt` |
| `` (empty) | `` | `` | `` | `` |
| `  a/b/  ` | `  a/b/  ` | `a/b` | `a/b` | `a/b` |

Observed rules: orchestrator `norm_path` lowercases, removes at most one leading `./`, one leading `/`, and one trailing `/`, without trimming whitespace or collapsing segments. `norm_scope` and validator `norm` trim whitespace, remove at most one `./`, then strip all leading and trailing `/`; they preserve case and do not collapse internal segments. `choose_model.norm` trims and lowercases, then uses `lstrip("./")` (removes any run of dots and slashes at the start), strips leading `/` and trailing `/`, but does not resolve `..` or collapse internal slashes. Citations: `.github/forge/orchestrate.py:160-169,213-218@470a3f9`; `.github/forge/claude/validate_changes.py:21-26@470a3f9`; `.github/forge/claude/choose_model.py:44-46@470a3f9`.

## Scope and sensitive-path probe output

For the scope result, the exact declared paths were `A/B`, `a/b`, `.hidden`, `file..txt`, and empty; issue number was `12`. Validator results below are `validate("coder", "12", [input], declared_paths_as_lines)`. Sensitive matching used the exact prefix string `A/B, .github, infra/`.

| Probe | Actual output |
|---|---|
| `scope_violations_of(all inputs, "12", allowed)` | `['a/../b', 'a//b', '..', './.github/x', '././A/b', '']` |
| `validate` result for `./a/b` | `['outside the paths the approved plan declares: ./a/b']` |
| `validate` result for `/a/b` | `['unsafe path: /a/b']` |
| `validate` result for `a/b/` | `[]` |
| `validate` result for `A/B` | `[]` |
| `validate` result for `a/../b` | `['unsafe path: a/../b']` |
| `validate` result for `a//b` | `['outside the paths the approved plan declares: a//b']` |
| `validate` result for `.hidden` | `[]` |
| `validate` result for `..` | `['unsafe path: ..']` |
| `validate` result for `./.github/x` | `['outside the paths the approved plan declares: ./.github/x']` |
| `validate` result for `././A/b` | `['outside the paths the approved plan declares: ././A/b']` |
| `validate` result for `file..txt` | `['unsafe path: file..txt']` |
| `validate` result for empty | `[]` |
| `validate` result for `  a/b/  ` | `['outside the paths the approved plan declares:   a/b/  ']` |
| `sensitive_hits(all inputs, prefixes)` | `['./a/b', '/a/b', 'a/b/', 'A/B', 'a/../b', '..', './.github/x']` |
| `touches_sensitive` true inputs | `['./a/b', '/a/b', 'a/b/', 'A/B', 'a/../b', './.github/x', '././A/b', '  a/b/  ']` |
| `unapproved_sensitive(all inputs, declared=['A/B','a/b','.github'], prefixes)` | `['a/../b', '..']` |

The orchestrator scope check rejects any `..` segment, accepts the issue's `.forge/requests/12/` tree independently, then does case-sensitive whole-prefix matching after `norm_scope`; it does not independently reject absolute paths or internal repeated slashes; an empty path is a violation because it matches no allow prefix. The validator skips empty changed-path entries, rejects paths starting `/`, containing any `..` substring, backslash, or control character, blocks `.git` and `.github` segments, and compares the original changed path case-sensitively against normalized allowed prefixes. Its `..` check is stricter than the orchestrator's segment check (`file..txt` is unsafe to validator but not inherently rejected by `scope_violations_of`). Citations: `.github/forge/orchestrate.py:193-218@470a3f9`; `.github/forge/claude/validate_changes.py:34-63@470a3f9`.

Both sensitive matchers normalize paths and prefixes, treat a `..` segment as sensitive, and compare whole segments. They diverge because `choose_model.norm` uses `lstrip("./")`: for example it turns `.github/x` into `github/x`, while orchestrator `norm_path` preserves `.github/x`. `unapproved_sensitive` first finds sensitive declared paths, then permits each such declaration and its descendants; it separately flags a changed `..` path. Citations: `.github/forge/orchestrate.py:172-190,220-229@470a3f9`; `.github/forge/claude/choose_model.py:44-54@470a3f9`.

## Delivery's plan paths and consumption

Probe fixture: a trusted bot comment with `paths: [./a/b/, /A/B]`, issue `9`, no PR comment, and bot login `forge[bot]`. Actual `deliver.plan_paths("o/r", "9", "", "forge[bot]")` output was the literal two-line string `./a/b/\n/A/B`. The probe then passed that output as `allowed` to `validate("coder", "12", ["a/b/file.py", "A/B/file.py"], allowed)`; actual validator output was `[]`. This confirms delivery itself preserves Planner spellings and the validator normalizes only the allowed prefixes before comparing paths. Source: `.github/forge/claude/deliver.py:80-92,185-190@470a3f9`; `.github/forge/claude/validate_changes.py:21-26,34-60@470a3f9`.

`deliver.plan_paths` selects comments authored by the configured bot and headed `## Planner result:`, from issue and PR, sorts by `created_at`, parses the latest result's `paths`, and joins `paths or []`. Missing bot/comment/unreadable list yields an empty string; delivery's validator then has no allowed Coder paths. Source: `.github/forge/claude/deliver.py:80-92,185-190@470a3f9`.

## Characterised differences and recommendation

| Difference | Consequence shown by probe | Recommendation | Owner decision |
|---|---|---|---|
| Case handling differs: orchestrator sensitive matching and model routing lowercase; scope checks and validation preserve case. | `A/B` matches sensitive prefix `A/B` in both sensitive matchers, while scope/validator only match an allowed prefix with matching case. | Change only through a deliberate parity decision; preserve current behavior for migration until decided. | |
| Prefix stripping differs: `choose_model.norm` removes all leading `.` and `/`; other normalizers remove at most one `./` and strip `/` separately. | `./.github/x` becomes `github/x` for model routing but `.github/x` for orchestrator/validator. | Decide whether to align the router with the path validators; document the chosen `.github` treatment. | |
| Whitespace differs: orchestrator `norm_path` does not trim, while the other normalizers do. | `  a/b/  ` is unchanged by orchestrator sensitive matching and normalized to `a/b` elsewhere. | Keep input trimming rules explicit and align only with a recorded decision. | |
| Unsafe-path policy differs: validator rejects any `..` substring; orchestrator scope rejects a `..` segment; sensitive matching rejects a `..` segment. | `file..txt` fails validator but is not a `..` segment for orchestrator checks; empty input is skipped by validator but listed as a scope violation. | Preserve the stricter delivery rejection and decide whether scope should match it. | |
| Validation compares raw changed paths to normalized plan prefixes; `plan_paths` does not normalize its returned paths. | A single leading `./` in a changed path is not made equivalent by normalization on the changed-path side. | Keep as-is until parity owner chooses a canonical path contract. | |
