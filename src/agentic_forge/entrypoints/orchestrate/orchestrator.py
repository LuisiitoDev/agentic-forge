"""The orchestration: a line-for-line port of `class Orchestrator`, orchestrate.cs:272-1121 (ADR-0049).

Deterministic routing, no model involved. Method order and names follow the C# (snake_case); every docstring cites
the C# lines it ports. The process call, the monotonic clock, the sleep and the wall clock are injectable so the
tests never start `gh`, wait or read the real time."""

from __future__ import annotations

import os
import re
import sys
import time
import urllib.parse
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime

from agentic_forge.domain.text import dotnet_trim, invariant_lower, ordinal_key
from agentic_forge.entrypoints.orchestrate import paths, results
from agentic_forge.entrypoints.orchestrate.comment import Comment
from agentic_forge.entrypoints.orchestrate.dotnet_errors import (
    ArgumentOutOfRangeException,
    FormatException,
    IOException,
    JsonException,
    KeyNotFoundException,
    OverflowException,
    Win32Exception,
)
from agentic_forge.entrypoints.orchestrate.dotnet_json import get_string, read_values
from agentic_forge.entrypoints.orchestrate.dotnet_parse import (
    add_seconds,
    count,
    format_time,
    int_env,
    parse_double,
    split_whitespace,
    total_seconds,
    try_time,
    wrap_long,
)
from agentic_forge.entrypoints.orchestrate.forge_error import ForgeError
from agentic_forge.entrypoints.orchestrate.gh_call import GhCall, ProcessCall
from agentic_forge.entrypoints.orchestrate.token_budget import token_budget

MARK = "<!-- forge:orchestrator -->"  # orchestrate.cs:274
STATE_LABELS = ("needs-clarification", "planning", "spec-review", "needs-review", "blocked")  # :276
AGENT_TITLES = {"ba": "BA", "planner": "Planner", "coder": "Coder", "reviewer": "Reviewer"}  # :277-278
NEXT = {  # orchestrate.cs:798-802
    "ba/complete": "planner",
    "planner/ready-for-review": "coder",
    "coder/ready-for-review": "reviewer",
    "reviewer/changes-requested": "planner",
}
_INT32_MAX_MS = 2_147_483_647
_LONG_TICKS = 9_223_372_036_854_775_807

JsonValue = object


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Orchestrator:
    """`sealed class Orchestrator`, orchestrate.cs:272-1121."""

    def __init__(
        self,
        env: Mapping[str, str],
        *,
        process: ProcessCall | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        utc_now: Callable[[], datetime] = _utc_now,
    ) -> None:
        """Constructor, orchestrate.cs:280-329. `monotonic`, `sleep` and `utc_now` stand for the Stopwatch,
        `Thread.Sleep` and `DateTime.UtcNow`."""
        self._monotonic = monotonic
        self._thread_sleep = sleep
        self._utc_now = utc_now
        self.started = monotonic()  # Stopwatch.StartNew(), :281
        self.env = env
        self._gh = GhCall(env, process)
        self.kind = self.env_get("FORGE_KIND")
        self.target = self.required("TARGET")
        self.issue = self.required("ISSUE")
        self.target_token = self.required("TARGET_TOKEN")
        self.engine_token = self.required("ENGINE_TOKEN")
        self.engine_repo = self.required("ENGINE_REPO")
        self.engine_ref = self.required("ENGINE_REF")
        self.bot = self.required("FORGE_BOT_LOGIN")
        self.run_url = self.required("RUN_URL")
        self.allow_self_approval = self.env_get("FORGE_ALLOW_SELF_APPROVAL", "false") == "true"
        self.sensitive = self.env_get("FORGE_SENSITIVE_PATHS")
        self.p_event, self.p_action = self.env_get("P_EVENT"), self.env_get("P_ACTION")
        self.p_sender, self.p_label = self.env_get("P_SENDER"), self.env_get("P_LABEL")
        self.agent = self.env_get("AGENT")
        self.conclusion = self.env_get("CONCLUSION")
        self.run_started_at = self.env_get("RUN_STARTED_AT")
        self.pending_agent = ""  # :286
        self.pending_since = ""
        # A resumed orchestration (ADR-0028) carries on with the wait the previous run handed off.
        self.stages_done = count(self.env_get("P_STAGES"))
        self.waited = count(self.env_get("P_WAITED"))
        self.wait_started = 0.0  # TimeSpan waitStarted, :289

    @staticmethod
    def log(msg: str) -> None:
        """`Log`, orchestrate.cs:291-295: `[forge] <msg>` on stderr, flushed."""
        print(f"[forge] {msg}", file=sys.stderr, flush=True)

    def env_get(self, key: str, fallback: str = "") -> str:
        """`Env`, orchestrate.cs:297: the fallback only when the key is absent (an empty value is a value)."""
        return self.env.get(key, fallback)

    def required(self, key: str) -> str:
        """`Required`, orchestrate.cs:299-300."""
        if key not in self.env:
            raise KeyNotFoundException(f"missing environment variable {key}")
        return self.env[key]

    # ---- GitHub access
    def gh(self, token: str, args: Sequence[str], check: bool = True) -> str:
        """`Gh`, orchestrate.cs:332-350."""
        return self._gh(token, args, check)

    def tgt(self, *args: str) -> str:
        """orchestrate.cs:352."""
        return self.gh(self.target_token, args)

    def tgt_or_empty(self, *args: str) -> str:
        """orchestrate.cs:353."""
        return self.gh(self.target_token, args, check=False)

    def eng(self, *args: str) -> str:
        """orchestrate.cs:354."""
        return self.gh(self.engine_token, args)

    def eng_or_empty(self, *args: str) -> str:
        """orchestrate.cs:355."""
        return self.gh(self.engine_token, args, check=False)

    def issue_labels(self) -> list[str]:
        """orchestrate.cs:357."""
        return self.tgt(
            "api", f"repos/{self.target}/issues/{self.issue}/labels", "--paginate", "--jq", ".[].name"
        ).split("\n")

    def has_label(self, name: str) -> bool:
        """orchestrate.cs:359."""
        return name in self.issue_labels()

    def add_label(self, name: str) -> None:
        """orchestrate.cs:361."""
        self.tgt("api", "-X", "POST", f"repos/{self.target}/issues/{self.issue}/labels", "-f", f"labels[]={name}")

    def remove_label(self, name: str) -> None:
        """orchestrate.cs:363-364. `Uri.EscapeDataString` leaves only the unreserved characters."""
        escaped = urllib.parse.quote(name, safe="-_.~")
        self.tgt_or_empty("api", "-X", "DELETE", f"repos/{self.target}/issues/{self.issue}/labels/{escaped}")

    def post_comment(self, text: str) -> None:
        """orchestrate.cs:366-367."""
        self.tgt("api", "-X", "POST", f"repos/{self.target}/issues/{self.issue}/comments", "-f", f"body={MARK}\n{text}")

    def ensure_labels(self) -> None:
        """orchestrate.cs:369-373."""
        for name in ["forge", "ready-for-dev", "clarified", "retry", *STATE_LABELS]:
            self.tgt_or_empty(
                "api", "-X", "POST", f"repos/{self.target}/labels", "-f", f"name={name}", "-f", "color=5319e7"
            )

    def set_state(self, state: str) -> None:
        """Exactly one state label at a time, orchestrate.cs:375-381."""
        for name in STATE_LABELS:
            if name != state:
                self.remove_label(name)
        self.add_label(state)

    def clear_state(self) -> None:
        """orchestrate.cs:383-386."""
        for name in STATE_LABELS:
            self.remove_label(name)

    # ---- results written by agents
    @staticmethod
    def text(o: JsonValue, key: str) -> str:
        """`Text`, orchestrate.cs:389-391: a string property of an object, else "" (a missing property, a
        non-string, or a value that is not an object). Reading a string with a lone surrogate fails."""
        if isinstance(o, dict) and key in o and isinstance(o[key], str):
            return get_string(o[key])
        return ""

    def comments_of(self, number: str) -> list[Comment]:
        """orchestrate.cs:393-410. `--jq .[]` prints one JSON value after another; each must be an object with a
        string `created_at`."""
        output = self.tgt("api", f"repos/{self.target}/issues/{number}/comments", "--paginate", "--jq", ".[]")
        items: list[Comment] = []
        for c in read_values(output):
            if not isinstance(c, dict) or not isinstance(c.get("created_at"), str):
                raise ForgeError("a comment has no creation time")
            user = c.get("user")
            items.append(Comment(self.text(c, "body"), get_string(c["created_at"]), self.text(user, "login")))
        return items

    def latest_result(self, name: str) -> Comment | None:
        """The latest trusted result comment of an agent, or None. Trusted = authored by the engine's bot and
        starting with the agent's result heading (`## BA result: complete`). Results live on the request issue (BA,
        first plan) and on the plan pull request (everything after), so both are read. orchestrate.cs:412-420."""
        heading = f"## {AGENT_TITLES.get(name, name)} result:"
        matching = [res for _, res in self.trusted_results() if res.body.startswith(heading)]
        return matching[-1] if matching else None

    def trusted_results(self) -> list[tuple[str, Comment]]:
        """(agent, comment) of every trusted result of any agent, oldest first. orchestrate.cs:422-436."""
        pr = self.plan_pr()
        comments = self.comments_of(self.issue)
        if pr != "":
            comments.extend(self.comments_of(pr))
        found: list[tuple[str, Comment]] = []
        for c in comments:
            m = re.match(r"## (BA|Planner|Coder|Reviewer) result:", c.body)
            if m is not None and c.login == self.bot:
                found.append((invariant_lower(m.group(1)), c))
        return sorted(found, key=lambda t: ordinal_key(t[1].created_at))  # stable, like LINQ OrderBy

    def plan_pr(self) -> str:
        """orchestrate.cs:438-443."""
        owner = self.target.split("/")[0]
        return dotnet_trim(
            self.tgt(
                "api",
                f"repos/{self.target}/pulls?head={owner}:forge/issue-{self.issue}&state=open",
                "--jq",
                ".[0].number // empty",
            )
        )

    # ---- dispatching agents
    def dispatch(self, wf: str, thread: str, *extra: str) -> None:
        """Runs the agent's workflow, `forge-<agent>-claude.yml` (Claude Code inside AWF, ADR-0022). `thread` is where
        the agent posts its result: the request issue before the plan pull request exists, the plan pull request
        after. orchestrate.cs:445-461."""
        self.log(f"dispatch {wf} for {self.target}#{self.issue}, result on #{thread}")
        self.eng(
            "workflow",
            "run",
            f"{wf}-claude.yml",
            "--repo",
            self.engine_repo,
            "--ref",
            self.engine_ref,
            "-f",
            f"target={self.target}",
            "-f",
            f"issue={self.issue}",
            "-f",
            f"thread={thread}",
            "-f",
            f"target_repo_name={self.target.split('/')[-1]}",
            *extra,
        )
        # Remember it: with FORGE_AWAIT the orchestrator waits for this run (see drive).
        self.pending_agent = wf[len("forge-") :] if wf.startswith("forge-") else wf
        now = self.env_get("FORGE_NOW")
        self.pending_since = now if now != "" else format_time(self._utc_now())

    def dispatch_on_pr(self, wf: str, pr: str) -> None:
        """orchestrate.cs:463."""
        self.dispatch(wf, pr, "-f", f"pr={pr}", "-f", f"ref=forge/issue-{self.issue}")

    def fail_stage(self, reason: str) -> None:
        """orchestrate.cs:465-472."""
        self.log(f"blocked: {reason}")
        self.set_state("blocked")
        self.post_comment(
            f"**Blocked.** {reason}\n\nSee the orchestrator run: {self.run_url}\n\n"
            "Fix the cause, then add the label `retry` to continue from the stage that stopped, or remove "
            "and add `forge` to start over."
        )

    def refuse(self, reason: str) -> None:
        """orchestrate.cs:474-479."""
        self.log(f"refused: {reason}")
        self.remove_label("ready-for-dev")
        self.post_comment(f"**Not approved.** {reason}")

    # ---- authority (ADR-0011)
    def require_human_writer(self, user: str) -> bool:
        """A human (not a bot) with write access to the target. Checked here, never taken from the payload's claims.
        orchestrate.cs:482-520. Note that `maintain` is not accepted: only `admin` and `write`."""
        if user == "":
            self.log("no sender")
            return False
        try:
            type_ = dotnet_trim(self.tgt("api", f"users/{user}", "--jq", ".type"))
        except ForgeError:
            self.log(f"cannot resolve {user}")
            return False
        if type_ != "User":
            self.log(f"{user} is a {type_}, not a human")
            return False
        try:
            perm = dotnet_trim(
                self.tgt("api", f"repos/{self.target}/collaborators/{user}/permission", "--jq", ".permission")
            )
        except ForgeError:
            self.log(f"no permission for {user}")
            return False
        if perm in ("admin", "write"):
            return True
        self.log(f"{user} has {perm} access, write is required")
        return False

    # ---- approval policy (ADR-0012)
    def requester(self) -> str:
        """orchestrate.cs:523."""
        return dotnet_trim(self.tgt_or_empty("api", f"repos/{self.target}/issues/{self.issue}", "--jq", ".user.login"))

    def approver_role(self, user: str) -> str:
        """orchestrate.cs:525-526."""
        return dotnet_trim(
            self.tgt_or_empty("api", f"repos/{self.target}/collaborators/{user}/permission", "--jq", ".role_name")
        )

    def pr_files(self, pr: str) -> list[str]:
        """orchestrate.cs:528-530. Empty lines are dropped; nothing else is trimmed."""
        output = self.tgt("api", f"repos/{self.target}/pulls/{pr}/files", "--paginate", "--jq", ".[].filename")
        return [f for f in output.split("\n") if f != ""]

    def plan_paths(self, plan: Comment, pr: str) -> list[str]:
        """Every path the plan declares plus every file changed on the plan branch. The wider of the two, so a plan
        cannot hide a path by leaving it out of its own list. orchestrate.cs:532-535."""
        declared = self.declared_paths(plan)
        files = self.pr_files(pr)
        return sorted(dict.fromkeys([*declared, *files]), key=ordinal_key)

    @staticmethod
    def declared_paths(plan: Comment) -> list[str]:
        """The `paths` the plan lists. ForgeError when the list is there but cannot be read: fail closed.
        orchestrate.cs:537-539."""
        listed = results.yaml_list(results.yaml_block(plan.body), "paths")
        if listed is None:
            raise ForgeError("the plan's paths list cannot be read")
        return listed

    # ---- scope gate before review
    def allowed_paths(self) -> list[str]:
        """The paths of the approved plan (the latest Planner result): the Coder's whole scope (ADR-0030). The target
        needs no configuration. ForgeError when there is no plan or its list cannot be read. orchestrate.cs:541-544."""
        plan = self.latest_result("planner")
        if plan is None:
            raise ForgeError("no planner result")
        return self.declared_paths(plan)

    def start_review(self, pr: str) -> None:
        """orchestrate.cs:546-587."""
        try:
            files = self.pr_files(pr)
        except ForgeError:
            self.fail_stage("Could not list the files the implementation changed, so it is not reviewed.")
            return
        try:
            declared = self.allowed_paths()
        except (ForgeError, JsonException):
            self.fail_stage("Could not read the paths of the approved plan, so the implementation is not reviewed.")
            return
        bad = paths.scope_violations(files, self.issue, declared)
        if len(bad) > 0:
            listing = "\n".join(f"- `{f}`" for f in bad)
            self.fail_stage(
                "The implementation changed files outside the paths the approved plan declares "
                f"(`paths` of the Planner result):\n\n{listing}"
            )
            return
        # Sensitive paths were checked against the plan at approval. Check them again against what the Coder really
        # changed: a plan may declare `src/` while `src/auth/` is sensitive, and no admin or maintain approver saw that.
        hidden = paths.unapproved_sensitive(files, declared, self.sensitive) if self.sensitive != "" else []
        if len(hidden) > 0:
            listing = "\n".join(f"- `{f}`" for f in hidden[:10])
            self.fail_stage(
                "The implementation changed sensitive paths that the approved plan did not declare, so "
                "no admin or maintain approver saw them. Replan with these paths and approve again:"
                f"\n\n{listing}"
            )
            return
        self.dispatch("forge-reviewer", pr, "-f", f"pr={pr}", "-f", f"ref=forge/issue-{self.issue}")

    # ---- human events
    def start_request(self) -> None:
        """orchestrate.cs:590-605."""
        if not self.has_label("forge"):
            self.log("forge label is not on the issue any more")
            return
        if any(self.has_label(name) for name in ("needs-clarification", "planning", "spec-review", "needs-review")):
            self.log("request already in progress")
            return
        self.ensure_labels()
        self.clear_state()
        self.dispatch("forge-ba", self.issue)

    def approve(self) -> None:
        """orchestrate.cs:607-708."""
        if not self.has_label("spec-review"):
            self.refuse("The plan is not awaiting approval.")
            return

        # Two people per change: whoever opened the request may not approve its plan, unless the engine allows it.
        if not self.allow_self_approval:
            req = self.requester()
            if req == "":
                self.refuse("Could not tell who opened this request, so the approval is denied.")
                return
            if invariant_lower(req) == invariant_lower(self.p_sender):
                self.refuse("You opened this request, so another person with write access must approve the plan.")
                return

        pr = self.plan_pr()
        if pr == "":
            self.refuse(f"No open plan pull request was found for branch `forge/issue-{self.issue}`.")
            return
        plan = self.latest_result("planner")
        if plan is None:
            self.refuse("No planner result was found.")
            return
        if results.status(plan) != "ready-for-review":
            self.refuse("The latest plan is not ready for review.")
            return

        # Sensitive paths need a stronger approver. Fails closed: if the paths or the role cannot be read, deny.
        if self.sensitive != "":
            try:
                plan_paths = self.plan_paths(plan, pr)
            except ForgeError:
                self.refuse("Could not list the files this plan changes, so the approval is denied.")
                return
            hits = paths.sensitive_hits(plan_paths, self.sensitive)
            if len(hits) > 0:
                role = self.approver_role(self.p_sender)
                if role not in ("admin", "maintain"):
                    listing = "\n".join(f"- `{h}`" for h in hits[:10])
                    self.refuse(
                        "This plan touches sensitive paths, so it must be approved by someone with the admin "
                        f"or maintain role (you have: `{'unknown' if role == '' else role}`):\n\n{listing}"
                    )
                    return

        # The plan's paths are the Coder's whole scope (ADR-0030): a plan that declares none, or none that can be
        # read, cannot be implemented, so it is not approved.
        try:
            declared = self.declared_paths(plan)
        except ForgeError:
            declared = []
        if not any(dotnet_trim(p) != "" for p in declared):
            self.refuse(
                "The plan declares no `paths`, and the Coder may change only the paths the approved plan "
                "declares. Ask for a replan that lists them."
            )
            return

        app = results.as_count(results.tasks(plan, "app"))
        # The engine has no infrastructure agent (ADR-0023): a plan that still lists infrastructure tasks is not run.
        infra_text = results.tasks(plan, "infra")
        infra = results.as_count(infra_text)
        if infra > 0:
            # BigInteger.ToString: the digits without leading zeros (Python refuses to print over 4300 digits).
            self.refuse(
                f"This plan has infrastructure tasks (`tasks.infra: {infra_text.lstrip('0')}`), and the engine does "
                "not run infrastructure work: a person does it. Ask for a replan without them."
            )
            return
        self.remove_label("spec-review")
        if app > 0:
            self.dispatch_on_pr("forge-coder", pr)
        else:
            self.fail_stage("The plan has no application tasks.")

    def resume_after_clarification(self) -> None:
        """orchestrate.cs:710-735."""
        if not self.has_label("needs-clarification"):
            self.log("not waiting for clarification")
            return
        ba = self.latest_result("ba")
        planner = self.latest_result("planner")
        next_ = "ba"
        if planner is not None and (ba is None or ordinal_key(planner.created_at) > ordinal_key(ba.created_at)):
            next_ = "planner"
        self.remove_label("needs-clarification")
        if next_ == "planner":
            self.set_state("planning")
            pr = self.plan_pr()
            if pr != "":
                self.dispatch_on_pr("forge-planner", pr)
            else:
                self.dispatch("forge-planner", self.issue)
        else:
            self.dispatch("forge-ba", self.issue)

    def label_event_confirmed(self) -> bool:
        """ADR-0031: the payload's sender and label are claims of whoever holds a dispatch token. Act only when the
        issue's own events show that sender added that label last, and the label is still on the issue.
        orchestrate.cs:737-755."""
        if self.p_label == "" or not self.has_label(self.p_label):
            return False
        flt = f'[.[] | select(.event == "labeled" and .label.name == "{self.p_label}")] | last | .actor.login // empty'
        try:
            output = self.tgt("api", f"repos/{self.target}/issues/{self.issue}/events", "--paginate", "--jq", flt)
        except ForgeError:
            return False
        actors = [line for line in (dotnet_trim(part) for part in output.split("\n")) if line != ""]
        return len(actors) > 0 and invariant_lower(actors[-1]) == invariant_lower(self.p_sender)

    # ---- retry (ADR-0033)
    def launch(self, stage: str) -> None:
        """Runs one stage again, with the arguments that stage has at this point of the request.
        orchestrate.cs:757-796."""
        pr = self.plan_pr()
        if stage == "ba":
            self.clear_state()
            self.dispatch("forge-ba", self.issue)
        elif stage == "planner":
            self.remove_label("ready-for-dev")  # a new plan needs a new approval
            self.set_state("planning")
            if pr != "":
                self.dispatch_on_pr("forge-planner", pr)
            else:
                self.dispatch("forge-planner", self.issue)
        elif stage == "coder":
            # The Coder runs only for a plan a person approved: `ready-for-dev` is still on the issue.
            if pr == "" or not self.has_label("ready-for-dev"):
                self.set_state("spec-review")
                return
            self.clear_state()
            self.dispatch_on_pr("forge-coder", pr)
        else:
            if pr == "":
                self.fail_stage("There is no plan pull request to review.")
                return
            self.clear_state()
            self.start_review(pr)

    def retry(self) -> None:
        """Continues a blocked request from the stage that stopped, decided only by the trusted results: the newest one
        says what finished, so the next stage runs; a `blocked` result, or none for a stage, runs that stage again.
        orchestrate.cs:804-834."""
        self.remove_label("retry")  # a signal, consumed at once
        if not self.has_label("blocked"):
            self.log("retry ignored: the request is not blocked")
            return
        trusted = self.trusted_results()
        if len(trusted) == 0:
            self.launch("ba")
            return
        last, res = trusted[-1]
        status = results.status(res)
        key = f"{last}/{status}"
        if status == "blocked":
            self.launch(last)
        elif key in NEXT:
            self.launch(NEXT[key])
        elif key == "reviewer/pass":
            self.set_state("needs-review")
        elif status == "needs-clarification":
            self.set_state("needs-clarification")
        else:
            self.fail_stage(
                f"The latest result is `{last}/{'unknown' if status == '' else status}`, "
                "so there is no stage to continue from."
            )

    def handle_human(self) -> None:
        """orchestrate.cs:836-871."""
        ev = f"{self.p_event}/{self.p_action}"
        if ev != "issues/labeled" or self.p_label not in ("forge", "ready-for-dev", "clarified", "retry"):
            self.log("ignored: only the labels forge, ready-for-dev, clarified and retry are human events")
            return
        if not self.label_event_confirmed():
            self.log("ignored: the issue does not show this sender adding this label")
            return
        if not self.require_human_writer(self.p_sender):
            self.log("ignored: sender is not an authorized human")
            return
        if self.p_label == "forge":
            self.start_request()
        elif self.p_label == "ready-for-dev":
            self.approve()
        elif self.p_label == "clarified":
            # A signal, not a state: consumed at once, so the next answer can add it again.
            self.remove_label("clarified")
            self.resume_after_clarification()
        elif self.p_label == "retry":
            self.retry()

    # ---- agent results
    def handle_agent(self) -> None:
        """orchestrate.cs:873-927."""
        if self.conclusion != "success":
            self.fail_stage(f"The `{self.agent}` run ended with `{self.conclusion}`.")
            return
        res = self.latest_result(self.agent)
        if res is None or not results.fresh(res.created_at, self.run_started_at):
            self.fail_stage(f"The `{self.agent}` run produced no result comment.")
            return
        status = results.status(res)
        self.log(f"{self.agent} -> {status}")
        key = f"{self.agent}/{status}"
        if key == "ba/complete":
            self.set_state("planning")
            self.dispatch("forge-planner", self.issue)
        elif key == "planner/ready-for-review":
            if self.plan_pr() == "":
                self.fail_stage(
                    f"The planner reported a plan but no pull request exists for `forge/issue-{self.issue}`."
                )
                return
            self.remove_label("ready-for-dev")
            self.set_state("spec-review")
        elif key == "coder/ready-for-review":
            self.start_review(self.plan_pr())
        elif key == "reviewer/pass":
            self.set_state("needs-review")
        elif key == "reviewer/changes-requested":
            pr = self.plan_pr()
            self.remove_label("ready-for-dev")
            self.set_state("planning")
            self.dispatch_on_pr("forge-planner", pr)
        elif key in ("ba/needs-clarification", "planner/needs-clarification"):
            self.set_state("needs-clarification")
            self.post_comment(
                "**Questions above.** Answer them in a comment, then add the label `clarified` to continue."
            )
        elif status == "blocked":
            self.fail_stage(f"The `{self.agent}` agent reported that it is blocked. Its result comment explains why.")
        else:
            self.fail_stage(f"The `{self.agent}` agent reported an unknown status `{status}`.")

    # ---- waiting for the agent runs (ADR-0018)
    @staticmethod
    def try_time(s: str) -> datetime | None:
        """orchestrate.cs:930-932."""
        return try_time(s)

    def find_run(self, name: str, since: str) -> str:
        """The run a dispatch started, found by workflow file, creation time and the run-name the agent workflows set
        (`forge-<agent>-claude OWNER/REPO#NUMBER`). The title is built from the validated target and issue and a
        fixed agent name, and a clock margin covers the difference between the runner's clock and GitHub's.
        orchestrate.cs:934-949."""
        if not (
            re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", self.target)
            and re.fullmatch(r"[0-9]+", self.issue)
            and re.fullmatch(r"[a-z]+", name)
        ):
            return ""
        t = self.try_time(since)
        if t is None:
            return ""
        margin = format_time(add_seconds(t, -30))
        flt = (
            f'[.workflow_runs[] | select(.display_title == "forge-{name}-claude {self.target}#{self.issue}" '
            f'and .created_at >= "{margin}")] | sort_by(.created_at) | last | .id // empty'
        )
        return dotnet_trim(
            self.eng_or_empty(
                "api",
                f"repos/{self.engine_repo}/actions/workflows/forge-{name}-claude.yml/runs?event=workflow_dispatch&per_page=30",
                "--jq",
                flt,
            )
        )

    def sleep(self, seconds: float) -> None:
        """`Sleep`, orchestrate.cs:951-954: nothing for zero, a negative or NaN; otherwise `Thread.Sleep(
        TimeSpan.FromSeconds(seconds))`, which has millisecond resolution, refuses a TimeSpan beyond its range
        (OverflowException, +Infinity included) and a wait above Int32.MaxValue milliseconds
        (ArgumentOutOfRangeException)."""
        if seconds > 0:
            ticks = seconds * 10_000_000
            if ticks >= _LONG_TICKS:
                raise OverflowException("TimeSpan overflowed because the duration is too long.")
            milliseconds = int(ticks) // 10_000
            if milliseconds > _INT32_MAX_MS:
                raise ArgumentOutOfRangeException(
                    f"timeout ('{milliseconds}') must be less than or equal to '{_INT32_MAX_MS}'."
                )
            self._thread_sleep(milliseconds / 1000)

    def elapsed(self) -> float:
        """`started.Elapsed.TotalSeconds`."""
        return self._monotonic() - self.started

    def await_run(self, name: str, since: str) -> int:
        """0 when the run completed (and sets agent, conclusion, runStartedAt), 1 when no run appeared, 2 when it did
        not complete in time, 3 when the token budget ran out first. orchestrate.cs:956-992."""
        interval = parse_double(self.env_get("AWAIT_INTERVAL", "20"))
        start = self.elapsed()
        run_id = ""
        i = 0
        while i < int_env(self.env_get("AWAIT_FIND_TRIES", "9")):
            run_id = self.find_run(name, since)
            if run_id != "":
                break
            self.sleep(interval)
            i += 1
        if run_id == "":
            return 1
        self.log(f"waiting for {name} run {run_id}")
        while True:
            line = dotnet_trim(
                self.eng_or_empty(
                    "api",
                    f"repos/{self.engine_repo}/actions/runs/{run_id}",
                    "--jq",
                    '.status + " " + (.conclusion // "-") + " " + (.run_started_at // "-")',
                )
            )
            parts = [*split_whitespace(line), "", "", ""]
            status, result, run_started = parts[0], parts[1], parts[2]
            if status == "completed":
                break
            if wrap_long(self.waited + int(self.elapsed() - start)) >= int_env(self.env_get("AWAIT_MAX", "5400")):
                return 2
            if int(self.elapsed()) >= self.token_budget(self.env_get("FORGE_TOKEN_BUDGET")):
                return 3
            self.sleep(interval)
        self.agent = name
        self.conclusion = "" if result == "-" else result
        self.run_started_at = since if run_started in ("-", "") else run_started
        self.log(f"{name} run {run_id} completed: {'unknown' if self.conclusion == '' else self.conclusion}")
        return 0

    def drive(self) -> None:
        """Follows the agents this orchestration dispatched, one after the other, until nothing is pending.
        orchestrate.cs:994-1029."""
        if self.env_get("FORGE_AWAIT", "0") != "1":
            return
        stages = self.stages_done
        limit = int_env(self.env_get("FORGE_MAX_STAGES", "12"))
        while self.pending_agent != "":
            name, since = self.pending_agent, self.pending_since
            self.pending_agent = ""
            stages = wrap_long(stages + 1)
            self.wait_started = self.elapsed()
            if stages > limit:
                self.fail_stage(f"This request went through too many stages in one orchestration (limit {limit}).")
                return
            outcome = self.await_run(name, since)
            if outcome == 0:
                self.handle_agent()
            elif outcome == 1:
                self.fail_stage(
                    f"The `{name}` run did not start: no run titled `forge-{name}-claude "
                    f"{self.target}#{self.issue}` appeared after the dispatch."
                )
                return
            elif outcome == 2:
                self.fail_stage(f"The `{name}` run did not finish within {self.env_get('AWAIT_MAX', '5400')} seconds.")
                return
            else:
                self.hand_off(name, since, stages)
                return
            self.waited = 0

    @staticmethod
    def token_budget(raw: str) -> int:
        """FORGE_TOKEN_BUDGET in seconds, empty or malformed means the default. Never above 3300: the token lives an
        hour, and a larger value would let it expire before the hand-off. orchestrate.cs:1031-1038."""
        return token_budget(raw)

    def hand_off(self, name: str, since: str, stages: int) -> None:
        """The target token is about to expire while an agent still runs (ADR-0028). A new orchestrator run gets a
        fresh token and carries on with the same wait: same agent, same dispatch time, the stages and seconds already
        spent, so AWAIT_MAX and FORGE_MAX_STAGES still bound the whole request. orchestrate.cs:1040-1059."""
        total = wrap_long(self.waited + int(self.elapsed() - self.wait_started))
        self.log(f"handing off the wait for {name} after {total}s")
        try:
            self.eng(
                "workflow",
                "run",
                "forge-orchestrator.yml",
                "--repo",
                self.engine_repo,
                "--ref",
                self.engine_ref,
                "-f",
                f"target={self.target}",
                "-f",
                f"issue={self.issue}",
                "-f",
                f"agent={name}",
                "-f",
                f"since={since}",
                "-f",
                f"stages={wrap_long(stages - 1)}",
                "-f",
                f"waited={total}",
            )
        except ForgeError:
            self.fail_stage(
                f"The `{name}` run was still going when the orchestrator's token was about to expire, and "
                "a new orchestrator run could not be started to keep waiting. See the "
                f"`{name}` run in the engine's Actions tab, then start the request again."
            )

    def resume(self) -> None:
        """A handed-off wait: no event to handle, only the agent run to keep waiting for. orchestrate.cs:1061-1082."""
        name, since = self.env_get("P_AGENT"), self.env_get("P_SINCE")
        since_time = (
            self.try_time(since)
            if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", since)
            else None
        )
        if name not in AGENT_TITLES or since_time is None:
            self.log("bad resume inputs")
            return
        self.pending_agent, self.pending_since = name, since
        # The carried seconds miss the time between the hand-off and this run's start (queued behind the run that
        # handed off). The wall clock since the dispatch covers it, so AWAIT_MAX stays a bound on the whole wait.
        now = self.env_get("FORGE_NOW")
        if now == "":
            now_time = self._utc_now()
        else:
            parsed = self.try_time(now)
            if parsed is None:
                raise FormatException(f"FORGE_NOW is not a time: {now}")
            now_time = parsed
        self.waited = max(self.waited, total_seconds(now_time, since_time))

    def main(self) -> int:
        """orchestrate.cs:1084-1103."""
        if self.kind == "human":
            self.handle_human()
        elif self.kind == "agent":
            self.handle_agent()
        elif self.kind == "resume":
            self.resume()
        else:
            self.log(f"unknown kind {self.kind}")
            return 1
        self.drive()
        return 0


def run(
    env: Mapping[str, str] | None = None,
    *,
    process: ProcessCall | None = None,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    utc_now: Callable[[], datetime] = _utc_now,
) -> int:
    """`Orchestrator.Run`, orchestrate.cs:1105-1121: the environment is read once; the failures the C# catches are
    logged as `[forge] error: <.NET type name>: <message>` and end with 1; any other exception is not caught."""
    try:
        snapshot = dict(os.environ) if env is None else dict(env)
        return Orchestrator(snapshot, process=process, monotonic=monotonic, sleep=sleep, utc_now=utc_now).main()
    except (
        KeyNotFoundException,
        ForgeError,
        JsonException,
        FormatException,
        OverflowException,
        IOException,
        Win32Exception,
    ) as e:
        Orchestrator.log(f"error: {type(e).__name__}: {e}")
        return 1
