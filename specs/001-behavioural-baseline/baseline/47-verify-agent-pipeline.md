# Verification: agent pipeline baseline

Reference: commit `470a3f90a31069c698661f8a50d3624e93115a3a` (`470a3f9`). Source was read with `git show` at that commit. This verification did not run GitHub Actions.

## Checks

- Behaviour rows reviewed: **39 total** — **34** rows beginning `| B-AGT-` and **5** beginning `| B-WF-AGT-`.
- Citation references checked: **64 references**, containing **94 line ranges** after correction. Each cited path exists at the reference commit and each cited range is within its file. The cited source was checked against its associated component contract or behaviour claim.
- Named test references checked: **55**; every test file and test method exists under `.github/forge/tests` at the reference commit.
- Status labels checked: **39**. There are **31 `protected`** rows with named tests and **8 `GAP`** rows without a named test. No `not-verified-here` label is used.
- Requested component coverage checked: **17 of 17 present** — `configure_agent.py`, `fetch_request.py`, `choose_model.py`, `build_prompt.py`, `collect_changes.py`, `run_claude.py`, `action.yml`, the agent job of `forge-agent-claude.yml`, the four wrapper workflows, four `.github/forge/agents/*.md` files, and `runtime/context.md`. No requested component is missing.

The requested `baseline/README-for-authors.md` is absent from both the workspace and reference commit. I used the adjacent baseline convention in `21-validation-delivery.md`: `protected` for behavior covered by a local test, `GAP` when no direct test is mapped, and `not-verified-here` for GitHub-side effects local fakes cannot establish. The target file's labels follow that convention. I cannot confirm whether the missing author guide imposed any additional status rule.

## Changes made

Only citations in `20-agent-pipeline.md` were corrected:

- Component contract for `build_prompt.py`: before `.github/forge/claude/build_prompt.py:4-5,53-85@470a3f9`; after `.github/forge/claude/build_prompt.py:4-5,31-50,53-85@470a3f9`. The original range did not include `delivery()`, which defines the role-specific delivery instructions claimed by the contract.
- `fetch_request.py` component contract: before `.github/forge/claude/fetch_request.py:2-8,22-26,37-73@470a3f9`; after `.github/forge/claude/fetch_request.py:2-8,22-26,29-35,37-73@470a3f9` and `.github/forge/claude/guard.py:40-55@470a3f9`. The original citation omitted the filtering/order logic for trusted result comments and the implementation of recursive input cleaning.
- Row `B-AGT-005`: before `.github/forge/claude/fetch_request.py:37-64@470a3f9`; after `.github/forge/claude/fetch_request.py:37-64@470a3f9` and `.github/forge/claude/guard.py:40-55@470a3f9`. The original citation showed the cleaner being called but not what it does.
- Row `B-AGT-014`: before `.github/forge/claude/choose_model.py:79-90@470a3f9`; after `.github/forge/claude/choose_model.py:36-42,67-90@470a3f9`. The original range showed the unreadable result-file fallback but not that missing plan paths are treated as sensitive when choosing a model.

No test names or status labels required correction.

## Gaps and claims not confirmed

The existing characterization gaps remain:

- `B-AGT-007`: no test separately characterizes `gh` failure, malformed JSON, missing environment, and possible partial files.
- `B-AGT-014`: no test characterizes an unreadable results path and its model-routing effect.
- `B-AGT-018`: no test asserts the complete Coder and Reviewer delivery instructions.
- `B-AGT-029` through `B-AGT-033`: no mapped tests characterize the BA, Planner, Coder, Reviewer, and runtime-context prompt content/precedence.

The source inspection confirms the checked-in workflow and action definitions, but does not confirm their effects in a live GitHub Actions run or the behavior of external hosted actions and runner infrastructure. No requested component is omitted from the baseline file.
