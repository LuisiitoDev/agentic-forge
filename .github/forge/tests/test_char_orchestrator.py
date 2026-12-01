#!/usr/bin/env python3
"""Characterisation of the orchestrator (orchestrate.py at 470a3f9), SPEC-005, register rows B-ORCH-*.

Each test runs the reference script (or its class, for the rows that name a method) against the fake gh. A test name
carries its register id. Where the observed behaviour looks like a defect, the docstring says `BUG?`.
"""
import contextlib
import io
import unittest

from harness import BOT, ORCH_ENV, cm, result
from test_char_snapshot import Canned, RefHub, load_module

HUMAN = dict(FORGE_KIND="human", P_EVENT="issues", P_ACTION="labeled", P_SENDER="alice", P_LABEL="forge")
AWAIT = dict(FORGE_AWAIT="1", AWAIT_INTERVAL="0", AWAIT_FIND_TRIES="1", AWAIT_MAX="1000")
AGENT_DONE = dict(FORGE_KIND="agent", AGENT="coder", CONCLUSION="success", RUN_STARTED_AT="2026-11-18T08:59:00Z")
PR7 = [{"number": 7}]


def at(hhmm: str, user=BOT, body: str = "") -> dict:
    """A comment at 2026-11-18 hh:mm:00Z by `user` (the bot by default)."""
    return cm(body, f"2026-11-18T{hhmm}:00Z", user=user)


def fresh_result(agent: str, status: str, hhmm: str = "09:00", **kw) -> dict:
    return at(hhmm, body=result(agent, status, **kw))


class OrchestratorRows(RefHub):
    """Rows of the orchestrator: the whole script run as a process (the gh calls, comments and labels it leaves), and
    the methods of its class where a row names one (an Orchestrator built here, over the fake gh)."""

    def unit(self, labels="", **extra):
        """An Orchestrator built in this process over a fresh fake state with `labels` on the issue."""
        self.reset()
        self.write("labels.txt", "".join(f"{x}\n" for x in labels.split()))
        return load_module("orchestrate.py").Orchestrator(self.unit_env(**extra))

    # ---- B-ORCH-001: the required variables
    def test_b_orch_001_each_required_variable_missing_exits_1_before_any_gh_call(self):
        """Removing any one required variable makes the process exit 1 with `error: KeyError('<name>')`, and no gh
        call is made. Checked for each of the eight variables __init__ reads without a default."""
        for var in ("TARGET", "ISSUE", "TARGET_TOKEN", "ENGINE_TOKEN", "ENGINE_REPO", "ENGINE_REF", "FORGE_BOT_LOGIN",
                    "RUN_URL"):
            with self.subTest(var=var):
                self.orchestrate(**HUMAN, drop=(var,))
                self.assertEqual(self.rc, 1)
                self.assertIn(f"error: KeyError('{var}')", self.stderr)
                self.assertEqual(self.gh_calls(), [])

    # ---- B-ORCH-004: a malformed P_STAGES / P_WAITED resets the counter
    def test_b_orch_004_malformed_resume_counters_read_as_zero(self):
        """BUG? A non-digit P_STAGES or P_WAITED is read as 0, so a resumed wait gets its full FORGE_MAX_STAGES again.
        Observed on the constructor: "x" gives 0 and "" gives 0, "5" gives 5. Then a resume with P_STAGES=x and
        FORGE_MAX_STAGES=3 is not stopped as too many stages, which P_STAGES=5 is."""
        o = self.unit(P_STAGES="x", P_WAITED="y")
        self.assertEqual((o.stages_done, o.waited), (0, 0))
        self.assertEqual(self.unit(P_STAGES="", P_WAITED="").stages_done, 0)
        self.assertEqual(self.unit(P_STAGES="5", P_WAITED="7").stages_done, 5)
        now = "2026-11-18T09:00:00Z"
        base = dict(FORGE_KIND="resume", P_AGENT="ba", P_SINCE="2026-11-18T08:59:00Z", FORGE_NOW=now,
                    FORGE_MAX_STAGES="3", FORGE_AWAIT="1", AWAIT_FIND_TRIES="1", AWAIT_INTERVAL="0")
        self.orchestrate(**base, P_STAGES="5")
        self.assertIn("too many stages", self.read("posted.txt"))
        self.orchestrate(**base, P_STAGES="x")
        self.assertNotIn("too many stages", self.read("posted.txt"))
        self.assertIn("did not start", self.read("posted.txt"))

    # ---- B-ORCH-007: unknown kind
    def test_b_orch_007_unknown_or_empty_kind_exits_1_with_no_gh_call(self):
        """FORGE_KIND empty or anything but human, agent, resume logs `unknown kind X`, exits 1, makes no gh call."""
        for kind in ("", "bogus"):
            with self.subTest(kind=kind):
                self.orchestrate(FORGE_KIND=kind)
                self.assertEqual(self.rc, 1)
                self.assertIn(f"[forge] unknown kind {kind}", self.stderr)
                self.assertEqual(self.gh_calls(), [])

    # ---- B-ORCH-008: an error the script catches
    def test_b_orch_008_a_runtime_error_is_logged_and_stops_with_no_comment_or_label(self):
        """A RuntimeError from gh (here: the issue number 13 has no fake route, so the label read fails) is logged as
        `error: RuntimeError(...)`, exit 1. Nothing is commented, no label is added, no agent is dispatched."""
        self.orchestrate(**HUMAN, labels="forge", ISSUE="13")
        self.assertEqual(self.rc, 1)
        self.assertIn("error: RuntimeError(", self.stderr)
        self.assertEqual(self.read("posted.txt"), "")
        self.assertEqual(self.read("dispatch.log"), "")
        self.assertNotIn("blocked", self.read("labels.txt"))

    def test_b_orch_008_a_value_error_stops_after_the_dispatch_without_reporting_on_the_issue(self):
        """A ValueError (FORGE_MAX_STAGES is not an integer, raised in drive) is caught in main: exit 1, logged.
        The dispatch made before it stays, and the issue gets no comment and no `blocked` label."""
        self.orchestrate(**HUMAN, labels="forge", FORGE_MAX_STAGES="many", **AWAIT)
        self.assertEqual(self.rc, 1)
        self.assertIn("error: ValueError(", self.stderr)
        self.assertIn("forge-ba-claude", self.read("dispatch.log"))
        self.assertEqual(self.read("posted.txt"), "")
        self.assertNotIn("blocked", self.read("labels.txt"))

    # ---- B-ORCH-009: an exception that is not in the caught tuple
    def test_b_orch_009_an_uncaught_type_error_is_a_traceback_and_exit_1(self):
        """BUG? The `main` handler catches KeyError, RuntimeError, OSError and ValueError only. Two trusted results
        whose created_at values cannot be ordered (None and a string) make trusted_results raise a TypeError, which
        escapes: a traceback on stderr, exit 1, and no `[forge] error:` line from the handler."""
        comments = [dict(at("08:00", body=result("ba", "complete")), created_at=None), at("08:30", body=result("ba", "complete"))]
        self.orchestrate(comments=comments, FORGE_KIND="agent", AGENT="ba", CONCLUSION="success",
                         RUN_STARTED_AT="2026-11-18T08:00:00Z")
        self.assertEqual(self.rc, 1)
        self.assertIn("TypeError", self.stderr)
        self.assertNotIn("[forge] error:", self.stderr)
        self.assertEqual(self.read("posted.txt"), "")

    # ---- B-ORCH-010: log() format
    def test_b_orch_010_every_log_line_is_on_stderr_with_the_forge_prefix(self):
        """log(msg) writes `[forge] msg` to stderr. Every line the script writes, on any path, has that prefix, and
        nothing is written to stdout."""
        self.orchestrate(**dict(HUMAN, P_LABEL="bogus"))
        lines = [x for x in self.stderr.splitlines() if x]
        self.assertTrue(lines)
        self.assertTrue(all(x.startswith("[forge] ") for x in lines), lines)
        self.assertEqual(self.stdout, "")

    # ---- B-ORCH-014: token routing
    def test_b_orch_014_engine_token_for_dispatch_and_runs_target_token_for_labels_and_comments(self):
        """tgt calls carry TARGET_TOKEN ('t' in the fake's tokens.log), eng calls carry ENGINE_TOKEN ('e'). The
        dispatch (`workflow run`) is an eng call; labels, comments and the users lookup are tgt calls."""
        self.orchestrate(**HUMAN, labels="forge")
        calls, tokens = self.gh_calls(), [t for t in self.read("tokens.log").split("\n")]
        self.assertEqual(len(calls), len(tokens) - 1)
        pairs = list(zip(calls, tokens))
        dispatches = [t for c, t in pairs if c.startswith("gh workflow run")]
        target_calls = [t for c, t in pairs if " repos/o/r" in c or c.startswith("gh api users/")]
        self.assertEqual(dispatches, ["e"])
        self.assertTrue(target_calls)
        self.assertTrue(all(t == "t" for t in target_calls))

    # ---- B-ORCH-019: ensure_labels
    def test_b_orch_019_ensure_labels_creates_nine_labels_and_ignores_failures(self):
        """start_request calls ensure_labels: nine POSTs in this order, each with colour 5319e7 and check=False. A
        failing POST (here the canned gh exits 1 for every api call) does not stop the loop."""
        self.orchestrate(**HUMAN, labels="forge")
        names = [c.split("name=")[1].split()[0] for c in self.gh_calls() if " name=" in c]
        self.assertEqual(names, ["forge", "ready-for-dev", "clarified", "retry", "needs-clarification", "planning",
                                 "spec-review", "needs-review", "blocked"])
        self.assertTrue(all("color=5319e7" in c for c in self.gh_calls() if " name=" in c))
        canned = Canned(self)
        canned.answer("api--X", rc=1)
        o = load_module("orchestrate.py").Orchestrator(canned.env(**ORCH_ENV))
        o.ensure_labels()
        self.assertEqual(len(canned.calls()), 9)

    # ---- B-ORCH-024: a comment with no user
    def test_b_orch_024_a_result_comment_with_null_user_is_not_trusted(self):
        """A comment whose `user` is null is skipped, not treated as the bot. A coder result posted that way does not
        count: the agent has no result and the request is blocked (`produced no result comment`). The same text
        from the bot is trusted (control)."""
        nulled = dict(at("09:00", body=result("ba", "complete")), user=None)
        self.orchestrate(comments=[nulled], **dict(FORGE_KIND="agent", AGENT="ba", CONCLUSION="success",
                                                   RUN_STARTED_AT="2026-11-18T08:59:00Z"))
        self.assertIn("The `ba` run produced no result comment.", self.read("posted.txt"))
        self.orchestrate(comments=[at("09:00", body=result("ba", "complete"))],
                         **dict(FORGE_KIND="agent", AGENT="ba", CONCLUSION="success",
                                RUN_STARTED_AT="2026-11-18T08:59:00Z"))
        self.assertIn("forge-planner-claude", self.read("dispatch.log"))

    # ---- B-ORCH-041: require_human_writer with no sender
    def test_b_orch_041_empty_user_is_refused_with_no_sender_log(self):
        """require_human_writer('') logs `no sender` and returns False, without any gh call."""
        o = self.unit()
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertFalse(o.require_human_writer(""))
        self.assertIn("[forge] no sender", err.getvalue())
        self.assertEqual(self.gh_calls(), [])

    # ---- B-ORCH-042: the users lookup fails
    def test_b_orch_042_a_failed_users_lookup_is_refused_and_logged(self):
        """If `users/<user>` fails (a canned gh answering 1 for it), require_human_writer logs `cannot resolve` and
        returns False. Checked on the method, with the canned gh for that one call."""
        canned = Canned(self)
        canned.answer("api-users_alice", rc=1)
        o = load_module("orchestrate.py").Orchestrator(canned.env(**ORCH_ENV))
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertFalse(o.require_human_writer("alice"))
        self.assertIn("[forge] cannot resolve alice", err.getvalue())

    # ---- B-ORCH-044: the permission lookup fails
    def test_b_orch_044_a_failed_permission_lookup_stops_the_human_event(self):
        """The first collaborator lookup (the sender check) fails: the event is ignored with `sender is not an
        authorized human`, no label is added, no agent is dispatched."""
        self.orchestrate(**HUMAN, labels="forge", setup=lambda: self.write("role.calls", "1"), ROLE_FAIL="1")
        self.assertIn("[forge] no permission for alice", self.stderr)
        self.assertIn("[forge] ignored: sender is not an authorized human", self.stderr)
        self.assertEqual(self.read("dispatch.log"), "")
        self.assertEqual(self.read("labels.txt"), "forge\n")  # unchanged: the seeded label only
        self.assertFalse(any("-X POST" in c or "-X DELETE" in c for c in self.gh_calls()))

    # ---- B-ORCH-052: no Planner result when the scope is read
    def test_b_orch_052_no_planner_result_blocks_the_review(self):
        """A Coder result with no Planner result: allowed_paths raises `no planner result`, start_review blocks the
        request with `Could not read the paths of the approved plan`, and the reviewer is not dispatched."""
        self.orchestrate(comments=[fresh_result("coder", "ready-for-review")], pulls=PR7, files=["src/a.cs"],
                         labels="", **AGENT_DONE)
        self.assertIn("Could not read the paths of the approved plan", self.read("posted.txt"))
        self.assertIn("blocked", self.read("labels.txt"))
        self.assertNotIn("forge-reviewer", self.read("dispatch.log"))

    # ---- B-ORCH-054: the PR file list cannot be read
    def test_b_orch_054_failed_file_listing_blocks_the_review(self):
        """FILES_FAIL=1 makes the PR file listing fail: start_review blocks with `Could not list the files`, and no
        reviewer is dispatched."""
        self.orchestrate(comments=[fresh_result("coder", "ready-for-review")], pulls=PR7, files=["src/a.cs"],
                         labels="", FILES_FAIL="1", **AGENT_DONE)
        self.assertIn("Could not list the files the implementation changed, so it is not reviewed.",
                      self.read("posted.txt"))
        self.assertEqual(self.read("dispatch.log"), "")

    # ---- B-ORCH-064: unreachable else branches of handle_human
    def test_b_orch_064_the_gate_refuses_other_labels_before_the_unreachable_branches(self):
        """The gate at handle_human refuses any label other than the four, and any event other than issues/labeled,
        before the two trailing `else` branches (`ignored label`, `ignored <event>`). So those messages never print."""
        for label, event in (("bogus", "issues/labeled"), ("forge", "issues/edited"), ("", "issues/labeled")):
            with self.subTest(label=label, event=event):
                act = event.split("/")[1]
                self.orchestrate(**dict(HUMAN, P_LABEL=label, P_EVENT="issues", P_ACTION=act))
                self.assertIn("[forge] ignored: only the labels forge, ready-for-dev, clarified and retry",
                              self.stderr)
                self.assertNotIn("ignored label", self.stderr)
                self.assertNotIn("[forge] ignored issues", self.stderr)

    # ---- B-ORCH-065: start_request without the forge label
    def test_b_orch_065_start_request_returns_when_forge_is_not_on_the_issue(self):
        """start_request with no `forge` label logs `forge label is not on the issue any more` and dispatches nothing.
        Called on the method, since the process checks the label first (ORCH-090)."""
        o = self.unit(**HUMAN)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            o.start_request()
        self.assertIn("[forge] forge label is not on the issue any more", err.getvalue())
        self.assertEqual(self.read("dispatch.log"), "")

    # ---- B-ORCH-072, 073, 074: approve refusals
    def test_b_orch_072_approve_without_an_open_plan_pr_is_refused(self):
        """spec-review with no open pull request for forge/issue-12: `No open plan pull request was found for branch`
        is posted as a refusal, and ready-for-dev is removed."""
        self.orchestrate(**dict(HUMAN, P_LABEL="ready-for-dev"), labels="spec-review ready-for-dev", pulls=[])
        self.assertIn("No open plan pull request was found for branch `forge/issue-12`.", self.read("posted.txt"))
        self.assertIn("**Not approved.**", self.read("posted.txt"))

    def test_b_orch_073_approve_without_a_planner_result_is_refused(self):
        """The PR exists but no trusted Planner result does: `No planner result was found.`."""
        self.orchestrate(**dict(HUMAN, P_LABEL="ready-for-dev"), labels="spec-review ready-for-dev", pulls=PR7)
        self.assertIn("No planner result was found.", self.read("posted.txt"))

    def test_b_orch_074_approve_of_a_plan_that_is_not_ready_is_refused(self):
        """The latest Planner result says `needs-clarification`: `The latest plan is not ready for review.`."""
        self.orchestrate(**dict(HUMAN, P_LABEL="ready-for-dev"), labels="spec-review ready-for-dev", pulls=PR7,
                         comments=[fresh_result("planner", "needs-clarification")])
        self.assertIn("The latest plan is not ready for review.", self.read("posted.txt"))

    # ---- B-ORCH-102: retry with an unrecognised newest result
    def test_b_orch_102_retry_after_an_unrecognised_newest_result_is_blocked(self):
        """retry on a blocked request: the newest trusted result is `coder/complete`, which no rule continues from, so
        the request is blocked with `The latest result is `coder/complete``. With no status line at all the text reads
        `coder/unknown`."""
        self.orchestrate(**dict(HUMAN, P_LABEL="retry"), labels="blocked retry",
                         comments=[fresh_result("coder", "complete")])
        self.assertIn("The latest result is `coder/complete`, so there is no stage to continue from.",
                      self.read("posted.txt"))
        no_status = at("09:00", body="## Coder result: x\n\n```yaml\ntasks:\n  app: 1\n```\n")
        self.orchestrate(**dict(HUMAN, P_LABEL="retry"), labels="blocked retry", comments=[no_status])
        self.assertIn("The latest result is `coder/unknown`", self.read("posted.txt"))

    # ---- B-ORCH-107: reviewer with no plan pull request
    def test_b_orch_107_reviewer_without_a_plan_pr_is_blocked(self):
        """retry after a Coder result, with no open plan PR: launch('reviewer') blocks with `There is no plan pull
        request to review.` and dispatches nothing."""
        comments = [fresh_result("ba", "complete", "08:00"), fresh_result("planner", "ready-for-review", "08:10"),
                    fresh_result("coder", "ready-for-review", "08:20")]
        self.orchestrate(**dict(HUMAN, P_LABEL="retry"), labels="blocked retry", comments=comments, pulls=[])
        self.assertIn("There is no plan pull request to review.", self.read("posted.txt"))
        self.assertEqual(self.read("dispatch.log"), "")

    # ---- B-ORCH-121: a blocked agent result
    def test_b_orch_121_a_blocked_result_blocks_the_request_with_its_agent_named(self):
        """A Coder result with status blocked (and the run succeeded): `The `coder` agent reported that it is blocked.
        Its result comment explains why.`."""
        self.orchestrate(comments=[fresh_result("coder", "blocked")], labels="", **AGENT_DONE)
        self.assertIn("The `coder` agent reported that it is blocked. Its result comment explains why.",
                      self.read("posted.txt"))
        self.assertIn("blocked", self.read("labels.txt"))

    # ---- B-ORCH-123: find_run refuses a bad target, issue or agent name
    def test_b_orch_123_find_run_makes_no_query_for_a_bad_target_issue_or_agent(self):
        """find_run returns '' (and makes no gh call) when TARGET is not owner/name of safe characters, ISSUE is not
        digits, or the agent name is not lower-case letters. The workflow's regex makes this unreachable in
        production; the method still refuses."""
        since = "2026-11-18T08:59:00Z"
        bad = [("o/r\"x", "12", "ba"), ("o/r", "12a", "ba"), ("o/r", "12", "BA"), ("o/r", "12", "ba1")]
        for target, issue, agent in bad:
            with self.subTest(target=target, issue=issue, agent=agent):
                o = self.unit(TARGET=target, ISSUE=issue)
                self.assertEqual(o.find_run(agent, since), "")
                self.assertEqual(self.gh_calls(), [])

    # ---- B-ORCH-124: find_run with a malformed since
    def test_b_orch_124_find_run_makes_no_query_for_a_malformed_since(self):
        """A `since` that does not match %Y-%m-%dT%H:%M:%SZ gives '' with no query. A well-formed one does query and
        finds the run (control)."""
        o = self.unit()
        self.assertEqual(o.find_run("ba", "2026-11-18 08:59:00"), "")
        self.assertEqual(self.gh_calls(), [])
        self.write("runs-forge-ba-claude.json", {"workflow_runs": [
            {"id": 555, "display_title": "forge-ba-claude o/r#12", "created_at": "2026-11-18T09:00:00Z",
             "event": "workflow_dispatch"}]})
        self.assertEqual(o.find_run("ba", "2026-11-18T08:59:00Z"), "555")


if __name__ == "__main__":
    unittest.main()
