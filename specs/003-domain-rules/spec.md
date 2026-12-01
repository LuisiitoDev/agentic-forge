# Feature Specification: Domain Rules

**Feature Branch**: `feature/csharp-intake-orchestrate` (current branch; no new branch created)

**Created**: 2026-12-01

**Status**: Draft, for owner approval (Principle XII)

**Jira**: ME-17

**Input**: SPEC-003. Implement the workflow, approval and path rules the orchestrator enforces, as pure C# in
`AgenticForge.Domain`, with no I/O, no clock and no serialization. The Python at `470a3f9` is the behavioural source
of truth; the one intended difference is named as D-001 and recorded in [ADR-0036](../../docs/decisions/0036-traversal-refused-anywhere.md).

## Scope

In scope: the rules the orchestrator decides from facts it has gathered (`orchestrate.py`), as listed below.

Out of scope (each needs its own specification):

- The YAML reader, the GitHub calls and the comment/label writes (Application and Infrastructure).
- The validator's patch and path safety checks (`validate_changes.py`, B-VAL-005 to B-VAL-016), except where DR-021 cites them.
- The model router (`choose_model.py`). It has its own normaliser (`choose_model.py:44-46`, `lstrip("./")`) and is not ported here. See Q-6.
- Human-readable refusal and block texts. The Domain returns reason codes; Application maps them to text.

## Rules

Each rule has an id `DR-nnn`, the Python it reproduces (`path:lines@470a3f9`) and the baseline rows it covers. Rows marked
(D-001) carry the named deviation.

### Stage transitions

- **DR-001 Run conclusion.** A stage whose run did not end `success` is blocked. Python: `orchestrate.py:658-660`.
  Baseline: B-ORCH-112.
- **DR-002 Trusted, fresh result.** A stage's result counts only if it is authored by the engine's bot, its body starts
  with that stage's heading (`## <Title> result:`), it is the newest such result by `created_at` (stable sort), and its
  `created_at` is not less than the run start (ordinal string comparison). Python: `orchestrate.py:319-325`, `327-339`,
  `653-655`, `661-664`. Baseline: B-ORCH-023, B-ORCH-024 (null author is untrusted), B-ORCH-025, B-ORCH-109,
  B-ORCH-111, B-ORCH-113.
- **DR-003 Agent-result routing.** For a fresh, successful run, the (stage, status) pair decides:
  `ba/complete` dispatches the Planner to the issue and sets `planning`; `planner/ready-for-review` needs an open plan PR
  (else blocked), removes `ready-for-dev` and sets `spec-review`; `coder/ready-for-review` starts the review gate
  (DR-025); `reviewer/pass` sets `needs-review`; `reviewer/changes-requested` removes `ready-for-dev`, sets `planning`
  and dispatches the Planner to the plan PR; `ba|planner/needs-clarification` sets `needs-clarification` and posts
  the questions; any `blocked` is blocked; any other pair is blocked as unknown. Python: `orchestrate.py:665-694`.
  Baseline: B-ORCH-114 to B-ORCH-122.
- **DR-004 Retry.** `retry` on a request that is not `blocked` is ignored. With no trusted result, BA is launched. The
  newest trusted result decides: a `blocked` status relaunches that stage (DR-005); the next-stage table
  `ba/complete -> planner`, `planner/ready-for-review -> coder`, `coder/ready-for-review -> reviewer`,
  `reviewer/changes-requested -> planner` launches the next stage; `reviewer/pass` sets `needs-review`; any agent with
  `needs-clarification` sets `needs-clarification` (no comment, unlike DR-003); anything else is blocked with no stage
  to continue from. The `retry` label is removed first, always. Python: `orchestrate.py:597-622`. Baseline:
  B-ORCH-095 to B-ORCH-102, B-ORCH-109.
- **DR-005 Launch on retry.** BA: clear state, dispatch BA to the issue. Planner: remove `ready-for-dev`, set `planning`,
  dispatch to the plan PR (the issue if none). Coder: if there is no plan PR or `ready-for-dev` is absent, set
  `spec-review` and do not dispatch; otherwise clear state and dispatch the Coder to the plan PR. Reviewer: no plan PR
  is blocked; otherwise clear state and run the review gate. Python: `orchestrate.py:570-595`. Baseline: B-ORCH-103 to
  B-ORCH-108.
- **DR-006 A changed plan needs approval again.** Any transition that produces a new plan (DR-003 planner ready, DR-003
  changes-requested, DR-005 planner) removes `ready-for-dev`. Python: `orchestrate.py:577`, `677`, `685`. Baseline:
  B-ORCH-104, B-ORCH-116, B-ORCH-119.

### Human events and their gates

- **DR-007 Human-event gate.** Only `issues/labeled` for `forge`, `ready-for-dev`, `clarified` or `retry` is handled.
  The label event must be confirmed: the issue's latest `labeled` event for that label has the sender as actor.
  The sender must be an authorised human writer (DR-013). Then the label routes: `forge` to DR-008, `ready-for-dev` to
  the approval (DR-014 to DR-019), `clarified` (consumed first) to DR-009, `retry` (consumed first) to DR-004.
  Python: `orchestrate.py:624-650`, `556-567`. Baseline: B-ORCH-060 to B-ORCH-064, B-ORCH-088 to B-ORCH-094.
- **DR-008 Start request.** `forge` absent from the issue: ignored. Any of `needs-clarification`, `planning`,
  `spec-review`, `needs-review` present: ignored (`blocked` is not in this list, so a blocked request can be restarted).
  Otherwise: ensure labels, clear state, dispatch BA. Python: `orchestrate.py:459-467`. Baseline: B-ORCH-065 to
  B-ORCH-067.
- **DR-009 Resume after clarification.** Without `needs-clarification`: ignored. Otherwise the Planner is resumed when
  its result is newer than BA's (ordinal comparison of `created_at`; or BA has no result), and sets `planning`; else BA
  is resumed and only `needs-clarification` is removed. Python: `orchestrate.py:537-554`. Baseline: B-ORCH-084 to
  B-ORCH-087.
- **DR-010 Refusal.** Every refused approval removes `ready-for-dev` and posts a refusal. Python: `orchestrate.py:366-369`.
  Baseline: B-ORCH-040.

### State labels

- **DR-011 Exactly one state label.** The state labels are `needs-clarification`, `planning`, `spec-review`,
  `needs-review`, `blocked` (`orchestrate.py:53`). Setting a state removes every other state label and adds the target
  (`orchestrate.py:296-301`); clearing removes all (`303-305`). After any set, the issue carries exactly one state label.
  Baseline: B-ORCH-017, B-ORCH-020, B-ORCH-021.
- **DR-012 Blocked.** A blocked stage sets `blocked` and posts the reason. Python: `orchestrate.py:359-364`. Baseline:
  B-ORCH-039.

### Approval policy (Principle I, ADR-0011, ADR-0012)

- **DR-013 Authorised human writer.** The sender is an authorised human writer when the account type is exactly `User`
  and the collaborator permission is `admin` or `write`. Any failed lookup, empty sender, a bot or other permission is
  refused. Python: `orchestrate.py:372-393`. Baseline: B-ORCH-041 to B-ORCH-046.
- **DR-014 Self-approval.** Unless `FORGE_ALLOW_SELF_APPROVAL` is exactly `true` (case-sensitive; `True` and `1` are
  false), the sender must differ from the requester, compared case-insensitively. An unknown requester is denied.
  Python: `orchestrate.py:247`, `396-397`, `475-483`. Baseline: B-ORCH-002, B-ORCH-069 to B-ORCH-071.
- **DR-015 Approval preconditions.** Approval needs `spec-review` on the issue, an open plan PR for
  `forge/issue-<n>`, a trusted Planner result, and that result's status is `ready-for-review`. Checked in that order.
  Python: `orchestrate.py:470-495`. Baseline: B-ORCH-068, B-ORCH-072 to B-ORCH-074.
- **DR-016 Sensitive paths need admin or maintain.** Only when `FORGE_SENSITIVE_PATHS` is non-empty: if the plan's
  declared paths plus the plan PR's changed files cannot be read, approval is denied; if any of them hits a sensitive
  prefix, the approver's role must be `admin` or `maintain` (the role, not the permission). Python:
  `orchestrate.py:497-511`. Baseline: B-ORCH-003, B-ORCH-075 to B-ORCH-078.
- **DR-017 A plan must declare paths.** The Coder's whole scope is the plan's declared paths (ADR-0030). An unreadable
  list counts as none. A list with no non-blank entry is refused. Python: `orchestrate.py:413-419`, `513-522`. Baseline:
  B-ORCH-050, B-ORCH-079.
- **DR-018 Infrastructure tasks refuse approval.** `tasks.infra` greater than zero refuses approval. A count is read
  only when it is a digit string (`[0-9]+`); any other value reads as zero. Python: `orchestrate.py:151-152`, `524-530`.
  Baseline: B-ORCH-031, B-ORCH-080. See Q-1.
- **DR-019 Accepted approval.** `spec-review` is removed. If `tasks.app` is greater than zero the Coder is dispatched
  to the plan PR; otherwise the request is blocked (no application tasks). Python: `orchestrate.py:531-535`. Baseline:
  B-ORCH-081 to B-ORCH-083.

### Paths and the scope checks

- **DR-020 Path forms.** Two forms are kept, as the Python keeps them (parity; see Q-2, Q-5):
  the *scope form* trims whitespace, removes one leading `./`, then strips all leading and trailing `/`, and keeps case
  (`orchestrate.py:213-217`); the *sensitive form* lowercases, removes one leading `./`, one leading `/` and one
  trailing `/`, and does not trim (`orchestrate.py:160-169`). Baseline: B-ORCH-032, B-ORCH-034.
- **DR-021 Traversal is refused anywhere (D-001).** A path containing the two characters `..` anywhere is a scope
  violation (DR-023) and a sensitive hit (DR-022). Python checks `..` only as a whole segment: `orchestrate.py:185`,
  `202-203`. The validator already refuses any `..` substring (`validate_changes.py:44`, B-VAL-005). Baseline:
  B-ORCH-033, B-ORCH-035 (both as deviations). The example `file..txt` is accepted by the Python scope check and
  refused here.
- **DR-022 Sensitive matching.** Prefixes come from `FORGE_SENSITIVE_PATHS`, split on commas and newlines, with all
  whitespace removed, then the sensitive form; empty ones are dropped. A path hits when its sensitive form equals a
  prefix or starts with it followed by `/` (whole segments; `infra/` does not match `infra-docs/x`). Empty raw paths
  are skipped. Python: `orchestrate.py:172-190`. Baseline: B-ORCH-033.
- **DR-023 Scope check.** Each changed path must be inside an approved path (scope form equals the approved path, or
  starts with it followed by `/`; case-sensitive) or be under `.forge/requests/<issue>/`. An empty path is a violation.
  Approved entries are scope-normalised, and empty ones dropped. Python: `orchestrate.py:193-210`, `213-217`. Baseline:
  B-ORCH-035, B-ORCH-056.
- **DR-024 Sensitive re-check after the Coder.** Changed sensitive paths must each be covered by a declared path that is
  itself a sensitive hit (the declared path, or a directory above it). Checked only when `FORGE_SENSITIVE_PATHS` is
  non-empty, and only after DR-023 passes. A changed traversal path is never covered. Python: `orchestrate.py:220-229`,
  `447-455`. Baseline: B-ORCH-036, B-ORCH-057.
- **DR-025 Review gate order.** Before the Reviewer is dispatched: (1) the PR's changed files must be listed; (2) the
  approved plan's paths must be readable, else blocked; (3) DR-023 (blocked with the violating files); (4) DR-024
  (blocked with the hidden files); (5) dispatch the Reviewer to the plan PR. Python: `orchestrate.py:430-456`. Baseline:
  B-ORCH-052 to B-ORCH-055, B-ORCH-058.

## Success criteria

- SC-1: every DR rule has at least one test row; each row's expected value is the Python outcome, with the Python
  citation in a comment.
- SC-2: the only behaviour that differs from the Python is D-001 (DR-021, `..` anywhere). Every other row matches.
- SC-3: `AR-01` and `AR-06` pass; the Domain has no reference to another project and no provider, GitHub, Claude or
  serialization type.
- SC-4: `dotnet build tests/AgenticForge.Domain.Tests -c Release` has zero warnings and the tests pass.

## Deviations

- **D-001 `..` anywhere in a path (ADR: [ADR-0036](../../docs/decisions/0036-traversal-refused-anywhere.md), Accepted 2026-12-01).** The path
  rule is the orchestrator's (DR-020 to DR-023) with `..` refused anywhere in a path, not only as a segment. Python
  examples: `file..txt` is accepted by `scope_violations_of` (`orchestrate.py:202-203`) and not a sensitive hit (`:185`);
  the Domain refuses it in both. Owner decision, recorded here as Principle XII requires. Applying it to sensitive
  matching is my reading of "the path rule" and is listed as Q-7.

## Open questions

Answered by the owner on 2026-12-01. Each answer is the recommendation the owner accepted, except Q-7, which is the
wider reading. Where an answer keeps Python behaviour, the gap is recorded here and not fixed in this slice.

- **Q-1 Non-digit infrastructure count.** `tasks.infra: 1 task`, `"1"` or `2 ` read as zero in Python
  (`orchestrate.py:151-152`, `526`), so such a plan is approved.
  **Decision: parity.** This is a known gap against the constitution's infrastructure rule. A separate spec must fix it.
- **Q-2 Untrimmed sensitive matching.** The sensitive form does not trim (`orchestrate.py:184`), so a changed path with
  a leading space (` infra/x`) is not a sensitive hit. That fails open.
  **Decision: parity for this slice.** The fix is a deliberate security change: a separate fix spec and ADR, not yet
  written. Until then, this is an open security finding.
- **Q-3 Two state labels on one issue.** `start_request` checks for any in-progress label, and nothing defines what
  happens when two state labels are present.
  **Decision: parity.** The Domain treats it as the Python does.
- **Q-4 The `.forge/requests/<issue>/` exemption.** DR-023 lets the Coder's changes under the plan folder pass, but the
  validator refuses `.forge` for the Coder (`validate_changes.py:57-58`, B-VAL-009).
  **Decision: parity.** Both rules stay as the Python has them. The conflict is recorded for the publication spec to
  resolve.
- **Q-5 Case folding.** Python `str.lower()` uses full Unicode mapping; .NET `ToLowerInvariant()` uses simple mapping.
  They differ on some characters (for example U+0130).
  **Decision: parity.** The Domain must fold as Python does. The current implementation does not yet, so this is an open
  task before the parity tests can pass.
- **Q-6 Scope of this slice.** The model router's sensitive normaliser (`choose_model.py:44-54`) and the validator's
  other safety checks (B-VAL-005 to B-VAL-007: `.git`, `.github`, backslash, control characters) are not in this slice.
  **Decision: confirmed, these are later specs.**
- **Q-7 Sensitive matching under D-001.** Under D-001 a `..` path is a sensitive hit (DR-022), so a plan containing
  `file..txt` needs an admin or maintain approver when sensitive paths are configured. Python does this only for a
  `..` segment.
  **Decision: the wider reading.** The owner confirmed it, and it is recorded in ADR-0036. It is the fail-closed choice.
  This departs from the earlier parity recommendation, because parity would make sensitive matching more permissive.
- **Q-8 Retry without a comment.** `retry` with `needs-clarification` sets the state but posts no question comment
  (`orchestrate.py:619-620`), while DR-003 posts one.
  **Decision: parity.** Whether it is intended is not confirmed. The owner may still change it.
- **Q-9 Coder launch without a plan PR.** `launch("coder")` with no PR sets `spec-review` and dispatches nothing
  (`orchestrate.py:585-587`). This looks unintended but is safe.
  **Decision: parity.** Whether it is intended is not confirmed. The owner may still change it.
