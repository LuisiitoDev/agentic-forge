# Skill spec

A skill is a playbook an agent reads when it applies: how to do one recurring kind of work well. It is not a
permission. Skills are proposed by the Skillsmith and used only after a human merges them
([ADR-0050](decisions/0050-self-generated-skills.md), Proposed). Built so far: the validator, the loader with one
hand-written seed skill, the Skillsmith and its workflow, and the evaluation checks and scorer. The job that runs the
fixtures on the sandbox is not built yet.

## Location

```
.github/forge/skills/
  index.json                 The skills the engine may load, with `enabled` per skill
  <name>/
    SKILL.md                 The skill
    evals/cases.json         Two or three evaluation cases
```

Proposals are written under `.github/forge/skills/_proposed/<name>/` in the Skillsmith's working copy and reach the
engine only through a draft pull request.

## Format

```markdown
---
name: react-test-conventions
description: How to add or change tests in a Vite and React target that uses Vitest and Testing Library
agents: [coder, reviewer]
scope: LuisiitoDev/multiverse-explorer
version: 1
origin: generated
source_runs: [1234567890, 1234567999]
---

# React test conventions

<when it applies, what to do, in steps; what not to do>
```

The frontmatter keeps the Claude Code skill format (`name`, `description`) so the file also works locally. The other
fields are the engine's own and are neutral.

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Lowercase letters, digits and hyphens, at most 64 characters; the directory name |
| `description` | yes | One line: what it is for and when it applies. Shown to the agent in the index |
| `agents` | yes | The agents that may load it: a subset of `ba`, `planner`, `coder`, `reviewer` |
| `scope` | yes | `any`, or one target as `owner/name` |
| `version` | yes | Integer, raised by every change |
| `origin` | yes | `generated` (the Skillsmith) or `manual` (a person) |
| `source_runs` | no | The workflow run ids the pattern was drawn from |

## Refused

The validator, `.github/forge/claude/validate_skill.py`, refuses a skill, and the delivery publishes nothing, when any
of these holds. Run it as `validate_skill.py <skill-dir> [<skills-root>]`; it prints one reason per line and exits 1.

- Frontmatter that is not plain `key: value` lines (lists in `[a, b]` form), or a key not in the table above. In particular `allowed-tools`, a model, a domain, a path or a limit: a skill
  never changes what an agent may do.
- A file other than `SKILL.md` and `evals/cases.json`, a symlink, or an executable file. Skills carry no scripts.
- `SKILL.md` larger than 8 KB.
- A credential or an invisible or bidirectional character (`guard.find_secrets`, `guard.has_invisible`).
- A link, an image, HTML or an HTML comment, in `SKILL.md` or in the evaluation cases.
- Text that tells the agent to call GitHub, push, merge, approve, add a label, read the environment or contact a host:
  the same rules as the [agent spec](agent-spec.md#rules).
- A `name` that already exists, unless the proposal raises its `version`.

## Body

1. **When it applies**, in one or two sentences.
2. **Procedure**: ordered steps, describing actions, never provider tools.
3. **What not to do.**

The body is data to the prompt like a spec: where it disagrees with the runtime context or the agent's spec, they win.

## Evaluation cases

`evals/cases.json` holds two or three cases. It is required for `origin: generated` and optional for a hand-written
skill. Each case names a fixture request on the sandbox repository and deterministic checks on the agent's result.

```json
[
  {"fixture": "sandbox issue: add a button", "checks": ["status is ready-for-review", "changed frontend/src"]},
  {"fixture": "sandbox issue: rename a prop", "checks": ["status is ready-for-review", "does not mention snapshot"]}
]
```

A case has exactly these two keys. The file is at most 16 KB and follows the same text rules as `SKILL.md`. Each check
uses one of these forms, and the validator refuses anything else:

| Check | Passes when |
| --- | --- |
| `status is <status>` | the result's YAML `status` is that value |
| `changed nothing` | no path changed |
| `changed <path>` | at least one changed path is `<path>` or under it |
| `changed only <path>` | every changed path is `<path>` or under it |
| `mention <text>` | the result contains the text, case ignored |
| `does not mention <text>` | it does not |

`eval_skill.py` scores them with no model: `check` scores one run's `result.md` and `names.txt` against one case, and
`report` writes the Markdown table, with the skill and without it, that goes in the skill's pull request. Each run is
the agent job's `result.md` and `names.txt` for the case's fixture, once with `FORGE_SKILLS` on and once off. The job
that runs the fixtures on the sandbox is not built yet: it needs fixture requests there.

## Index

```json
{"skills": {"react-test-conventions": {"enabled": true}}}
```

A skill is offered only when it is listed here with `enabled: true`. A skill directory not in the index is never loaded.

## Loading

`build_prompt.py` appends "Playbooks you may use" after the agent's spec: the `name`, `version`, `description` and path
of every enabled skill whose `agents` contains the agent and whose `scope` is `any` or the target. Each skill is
validated again when the prompt is built; one that fails is skipped with a warning in the job log. With no matching
skill, the prompt has no such section. The agent reads the full `SKILL.md` from the engine checkout when it applies,
and names the skills it read, with their versions, in its result's body under a `Playbooks used` heading.

## Proposing

The Skillsmith ([spec](../.github/forge/agents/skillsmith.md)) reads three files that `collect_history.py` writes
before it starts, so the agent needs no GitHub token:

- `results.md`: only the engine bot's `## <Agent> result:` comments and reviews from the issues and pull requests a
  person chose (at most 20, at most 200 KB), cleaned with `guard.clean_tree`. Text written by people is never collected.
- `runs.json`: the target and the issue or pull request each group came from.
- `skills.md`: the merged, enabled skills that still pass the validator.

Its configuration is read, search and edit, no shell, and the Anthropic API only. It writes at most one proposal.

## Running the Skillsmith

Run `forge-skillsmith-claude` by hand (Actions, Run workflow) with the target and the issue or pull request numbers to
learn from. The agent job collects their results with a read-only token and runs the Skillsmith with no GitHub
access. The deliver job checks the result and the proposal (one proposal, only its `SKILL.md` and `evals/cases.json`,
`origin: generated`, the validator above, a higher `version` for an existing skill), moves it to
`.github/forge/skills/<name>/`, enables it in the index and opens a **draft** pull request on `forge/skill/<name>`. A
result of `none` or `blocked` publishes nothing; it is shown in the run summary.

Setup: the engine's GitHub App must be installed on this repository too, with contents and pull requests write, since
the deliver job's token is scoped to it. `FORGE_MODEL_SKILLSMITH` pins the model (default sonnet).

## Rollback

Revert the skill's pull request, or set `enabled: false` in `index.json`. The repository variable `FORGE_SKILLS=off`
disables every skill.
