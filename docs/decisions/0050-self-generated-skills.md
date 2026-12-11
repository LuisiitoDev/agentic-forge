# ADR-0050: The engine proposes its own skills; a human merges them before any agent uses them

**Status:** Proposed (owner request of 2026-12-11; needs owner acceptance). Documentation only: nothing here is built
or has run on GitHub.

**Related:** [skill spec](../skill-spec.md), [ADR-0003](0003-neutral-agent-spec.md),
[ADR-0022](0022-all-agents-on-claude-in-awf.md), [ADR-0026](0026-prompt-injection-defenses.md),
[ADR-0029](0029-labels-are-the-only-trigger.md), [ADR-0030](0030-the-approved-plan-is-the-scope.md),
[ADR-0047](0047-json-result-protocol.md), ADR-0049 (Proposed, in pull request #145),
[AGENTS.md](../../AGENTS.md) section 4.

**Naming:** the proposing agent was first called the Skillsmith. The owner renamed it the Skilltron on 2026-12-11,
because another system uses that name.

## Context

The engine's agents repeat the same mistakes and the same rework across requests: a Reviewer finding that comes back,
a `blocked` reason that recurs, a convention of a target the Coder has to rediscover. Today nothing carries what one
run learned to the next. The prompt of an agent is fixed: `build_prompt.py` joins `runtime/context.md`, the delivery
text and the agent's spec. Nothing loads Claude Code skills, and no agent has the `Skill` tool.

The owner wants the engine to write its own skills: short playbooks an agent reads when they apply.

A skill is an instruction to every later run. That makes it the most durable place an injected instruction could
land: one poisoned run would steer every run after it. The design has to keep invariant 3 (humans approve
consequences), invariant 4 (agents have no GitHub write access), invariant 5 (request and repository content is
untrusted) and invariant 6 (fail closed).

## Decision

1. **A skill is a playbook, not a permission.** It is one `SKILL.md` in the Claude Code skill format (frontmatter and a
   Markdown body), with neutral extra fields, stored in the engine under `.github/forge/skills/<name>/`. Its format and
   its refusals are in the [skill spec](../skill-spec.md). A skill never changes an agent's tools, network, turns or
   writable paths: those stay in `configure_agent.py` and the approved plan ([ADR-0030](0030-the-approved-plan-is-the-scope.md)).
2. **A new agent, the Skilltron, proposes skills.** It runs from its own workflow, started by hand
   (`workflow_dispatch`), not by a request label ([ADR-0029](0029-labels-are-the-only-trigger.md) is about requests and
   is unchanged). Its capabilities are `read`, `search` and `edit` limited to its proposal directory; its network is the
   Anthropic API only; it holds no GitHub token.
3. **Its inputs are trusted results only.** A script, not the agent, collects the bot-authored `## <Agent> result:`
   comments, the Reviewer's findings, the `blocked` reasons and the status page data of the chosen runs, cleans them
   with `guard.clean_tree` ([ADR-0026](0026-prompt-injection-defenses.md)) and the current skill index. Issue and pull
   request text written by people is not an input.
4. **Deterministic validation before anything is published.** The deliver job checks each proposal against the skill
   spec: frontmatter allowlist, name, size, files, secrets, invisible characters, links and instructions the agent spec
   forbids. Any failure replaces the result with a `blocked` one; nothing is pushed.
5. **A human merge is the approval.** The deliver job opens a **draft** pull request in the engine repository, on
   `forge/skill/<name>`, with the pattern seen, the source runs and the evaluation results. It never merges. A skill is
   used only once it is on the engine's default branch. This needs a GitHub App token that can write contents and pull
   requests on the engine repository, held by the deliver job only; the agent job keeps no write token (invariant 4).
6. **Loading is by index, read on demand.** `build_prompt.py` appends a short list, name and description, of the merged
   skills whose `agents` and `scope` match the run. The agent reads the full file when it applies. No new tool is added
   and the specs stay neutral ([ADR-0003](0003-neutral-agent-spec.md)). The result records the skills read, with their
   versions.
7. **Rollback is git.** A skill is removed by reverting its pull request or disabled in the skill index; a repository
   variable `FORGE_SKILLS=off` disables all of them.
8. **Order of work, one step per pull request:** this ADR and the spec; the validator with tests; the loader and one
   hand-written seed skill, run on the sandbox; the Skilltron spec, its configuration and the history collector; its
   workflow and the App permission; the evaluation job on the sandbox. If ADR-0049
   is accepted first, the code steps land in `src/agentic_forge/`.

## Consequences

- What one run learns can reach later runs, and every such change is a reviewed diff in the engine's history.
- The engine repository becomes a place the engine writes to (draft pull requests only). Its branch protection and the
  owner's review are the control; the engine does not approve its own changes.
- Evaluation runs spend subscription usage. The terms for a subscription token in automation are still **To verify**
  ([roadmap](../roadmap.md)).
- A merged skill that makes runs worse is visible: the results name the skills used, so the status page can attribute
  outcomes per skill.

## Alternatives

- **Every agent proposes skills in its result** (an optional field in the JSON result of
  [ADR-0047](0047-json-result-protocol.md)). Cheaper, but it grows every agent's contract and job, and the proposals are
  noisy. Kept as a later input to the Skilltron.
- **An agent writes `.claude/skills/` during a run and uses it at once.** Rejected: no human approves it (invariant 3),
  and one prompt injection would become a permanent instruction.
- **Skills stored in each target** (for example under `.forge/skills/`). Rejected for now: target content is untrusted
  data ([ADR-0030](0030-the-approved-plan-is-the-scope.md)). Target-specific skills live in the engine with a `scope`.
- **Native Claude Code skill loading** (copying skills to `.claude/skills/` and allowing the `Skill` tool). Not chosen
  for the first version: it needs provider vocabulary outside `.github/forge/claude/` and its behaviour under
  `--print` is unverified. It may replace the index later.

## To verify

- Whether `claude --print` loads skills from `.claude/skills/` under its working directory, and whether it discovers a
  target's own `target/.claude/skills/` from the workspace root. If it does, a target could inject skills today; the
  agent job would then remove `target/.claude/skills/` from the run copy or disable skill loading by setting.
- Whether the `Skill` tool must be in `--allowed-tools` for a skill to be used under `--print`.
- The exact limits of the `name` and `description` fields in the Claude Code skill format.
