#!/usr/bin/env python3
"""Characterisation of the intake (intake.py at 470a3f9), SPEC-005, register rows B-INTK-*.

`decide` and `send` are called from the reference module; `main` runs as a process over the fake gh, which records
the dispatch in dispatch_event.json. The target's workflow text (WF-INTK) is in test_char_workflows.py.
"""
import ast
import json
import subprocess
import sys
import unittest

from harness import BIN, FakeHub
from test_char_snapshot import env_for, load_module, load_yaml, read_text, script, workflow

# What the intake workflow passes to the script (forge-intake.yml, step 2), for a labelled issue by a person.
EVENT = dict(EVENT_NAME="issues", ACTION="labeled", REPO="o/r", SENDER="alice", SENDER_TYPE="User", ISSUE="12",
             IS_PR="false", LABEL="forge", DELIVERY="run-1-1", ENGINE_REPO="eng/forge", ENGINE_BRANCH="main",
             DISPATCH_TOKEN="dispatch-token-value")
DECIDE = dict(EVENT, ISSUE_LABELS="forge", BOT_LOGIN="")


def source(name: str) -> str:
    return read_text(script(name))


def decision(**changes) -> str:
    """decide() of the reference on the labelled-issue event with `changes` applied."""
    return load_module("intake.py").decide(dict(DECIDE, **changes))


class IntakeRows(FakeHub):
    def run_main(self, labels_json="[]", **changes):
        """Runs intake.py as the workflow does. Returns the completed process; the fake gh's dispatch is in self."""
        self.reset()
        env = env_for(BIN, FAKE_DIR=self.dir, LABELS_JSON=labels_json, **dict(EVENT, **changes))
        r = subprocess.run([sys.executable, script("intake.py")], env=env, capture_output=True, text=True)
        self.r = r
        return r

    def dispatched(self) -> dict:
        """The body and path of the workflow_dispatch the fake gh received, or {}."""
        text = self.read("dispatch_event.json")
        return json.loads(text) if text else {}

    # ---- B-INTK-005: BOT_LOGIN empty
    def test_b_intk_005_empty_bot_login_and_empty_sender_is_a_malformed_sender_not_a_bot(self):
        """With BOT_LOGIN empty the bot rule never matches. An empty SENDER is then rejected by the sender pattern:
        `ignore malformed sender`, not `ignore sender is a bot`."""
        self.assertEqual(decision(SENDER="", BOT_LOGIN=""), "ignore malformed sender")

    # ---- B-INTK-016: order of the checks
    def test_b_intk_016_the_first_failing_check_gives_the_reason(self):
        """The checks run in the order event, bot, repo, sender, issue, PR, label, request label. Two faults at once
        report the earlier one: a bot with a malformed sender is `sender is a bot`; a PR with a bad label is `pull
        request`; a bad repo with a bad sender is `malformed target`; a bad sender with a bad issue number is
        `malformed sender`."""
        self.assertEqual(decision(SENDER="bad sender[bot]", SENDER_TYPE="Bot"), "ignore sender is a bot")
        self.assertEqual(decision(IS_PR="true", LABEL="bogus"), "ignore pull request")
        self.assertEqual(decision(REPO="not a repo", SENDER="bad sender"), "ignore malformed target")
        self.assertEqual(decision(SENDER="bad sender", ISSUE="0"), "ignore malformed sender")
        self.assertEqual(decision(ISSUE="0", LABEL="bogus"), "ignore malformed issue number")

    # ---- B-INTK-017: missing keys
    def test_b_intk_017_decide_of_an_empty_mapping_ignores_and_does_not_raise(self):
        """Every key is read with a default of empty, so decide({}) falls to the first check: `ignore event not handled`."""
        self.assertEqual(load_module("intake.py").decide({}), "ignore event not handled")
        self.assertEqual(load_module("intake.py").decide({"EVENT_NAME": "issues", "ACTION": "labeled"}),
                         "ignore malformed target")

    # ---- B-INTK-018: the dead bracket group in the sender pattern
    def test_b_intk_018_a_bracketed_sender_never_reaches_the_pattern_that_allows_brackets(self):
        """The sender pattern allows an optional `[bot]` suffix, but any sender ending in `[bot]` is rejected earlier
        by the suffix rule. So a bracketed sender gives `sender is a bot` whatever its name, and a bracket anywhere
        else gives `malformed sender`."""
        self.assertEqual(decision(SENDER="x[bot]", SENDER_TYPE="User"), "ignore sender is a bot")
        self.assertEqual(decision(SENDER="a[b]", SENDER_TYPE="User"), "ignore malformed sender")
        self.assertIn(r'[A-Za-z0-9-]+(\[bot\])?', source("intake.py"))

    # ---- B-INTK-020: what decide reads
    def test_b_intk_020_decide_reads_only_the_eleven_keys_and_the_workflow_maps_no_text(self):
        """Statically: the string keys decide reads (its `g("...")` calls) are exactly the eleven listed in the module
        header. The workflow's env for the script maps no title, body or comment text."""
        tree = ast.parse(source("intake.py"))
        decide_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "decide")
        keys = {c.args[0].value for c in ast.walk(decide_fn)
                if isinstance(c, ast.Call) and getattr(c.func, "id", "") == "g" and c.args
                and isinstance(c.args[0], ast.Constant)}
        self.assertEqual(keys, {"EVENT_NAME", "ACTION", "REPO", "SENDER", "SENDER_TYPE", "ISSUE", "IS_PR", "LABEL",
                                "ISSUE_LABELS", "BOT_LOGIN", "DELIVERY"})
        env = load_yaml(workflow("forge-intake.yml"))["jobs"]["intake"]["steps"][1]["env"]
        self.assertFalse([k for k in env if any(w in k.lower() for w in ("title", "body", "comment"))])
        self.assertFalse(any("title" in str(v) or "body" in str(v) or "comment" in str(v) for v in env.values()))

    # ---- B-INTK-025: ENGINE_BRANCH
    def test_b_intk_025_engine_branch_unset_or_empty_is_main_and_a_set_value_is_used(self):
        """send() puts `ref` into the dispatch body: `main` when ENGINE_BRANCH is absent or empty, else the value."""
        mod = load_module("intake.py")
        payload = mod.decide(dict(DECIDE))[len("dispatch "):]
        for extra, want in (({}, "main"), ({"ENGINE_BRANCH": ""}, "main"), ({"ENGINE_BRANCH": "x"}, "x")):
            with self.subTest(extra=extra):
                self.reset()
                env = env_for(BIN, FAKE_DIR=self.dir, ENGINE_REPO="eng/forge", DISPATCH_TOKEN="t")
                env.update(extra)
                mod.send(payload, env)
                self.assertEqual(self.dispatched()["body"]["ref"], want)

    # ---- B-INTK-031: main forces BOT_LOGIN
    def test_b_intk_031_main_ignores_bot_login_and_still_ignores_bracketed_bots(self):
        """main sets BOT_LOGIN to empty, whatever the environment says. So a sender equal to a BOT_LOGIN value is not
        ignored as a bot; a sender ending in `[bot]` is (the suffix rule)."""
        r = self.run_main(BOT_LOGIN="forge-app", SENDER="forge-app")
        self.assertEqual(r.stdout.splitlines()[0].split(" ", 1)[0], "dispatch")
        r = self.run_main(SENDER="my-bot[bot]", SENDER_TYPE="User")
        self.assertEqual(r.stdout.strip(), "ignore sender is a bot")

    # ---- B-INTK-032: LABELS_JSON
    def test_b_intk_032_labels_json_names_the_request_labels(self):
        """LABELS_JSON is a JSON list of names; main joins them into ISSUE_LABELS. `retry` on an issue whose labels
        include `forge` is dispatched; with no labels, or with only a look-alike name, it is ignored. Any
        ISSUE_LABELS in the environment is overwritten."""
        r = self.run_main(labels_json='["forge","bug"]', LABEL="retry")
        self.assertTrue(r.stdout.startswith("dispatch "), r.stdout)
        r = self.run_main(labels_json="", LABEL="retry")
        self.assertEqual(r.stdout.strip(), "ignore label is not on a request")
        r = self.run_main(labels_json='["forgery"]', LABEL="retry")
        self.assertEqual(r.stdout.strip(), "ignore label is not on a request")
        r = self.run_main(labels_json="[]", LABEL="retry", ISSUE_LABELS="forge")
        self.assertEqual(r.stdout.strip(), "ignore label is not on a request")

    # ---- B-INTK-034: stdout
    def test_b_intk_034_stdout_has_the_decision_first_and_the_payload_for_a_dispatch(self):
        """The decision line is printed first: `ignore <reason>` alone for an ignore; `dispatch <json>` for a
        dispatch, whose json carries event, action, target, issue, sender, delivery and label."""
        r = self.run_main(LABEL="bogus")
        self.assertEqual(r.stdout.splitlines(), ["ignore label not handled"])
        r = self.run_main()
        lines = r.stdout.splitlines()
        self.assertEqual(lines[-1], "dispatched")
        self.assertTrue(lines[0].startswith("dispatch "))
        payload = json.loads(lines[0][len("dispatch "):])
        self.assertEqual(payload, {"event": "issues", "action": "labeled", "target": "o/r", "issue": 12,
                                   "sender": "alice", "delivery": "run-1-1", "label": "forge"})

    # ---- B-INTK-035: ignored events
    def test_b_intk_035_an_ignored_event_exits_0_and_calls_no_gh(self):
        """decision `ignore`: no send, exit 0. A faulty event never turns the target's check red."""
        r = self.run_main(LABEL="bogus")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.read("calls.log"), "")

    # ---- B-INTK-036: a successful dispatch
    def test_b_intk_036_a_successful_dispatch_prints_dispatched_and_exits_0(self):
        """send succeeds: `dispatched` is the last stdout line, exit 0. The fake gh received the workflow_dispatch of
        forge-orchestrator.yml on ENGINE_REPO with the five inputs (no title or body)."""
        r = self.run_main()
        self.assertEqual((r.returncode, r.stdout.splitlines()[-1]), (0, "dispatched"))
        d = self.dispatched()
        self.assertEqual(d["path"], "repos/eng/forge/actions/workflows/forge-orchestrator.yml/dispatches")
        self.assertEqual(d["body"], {"ref": "main", "inputs": {"target": "o/r", "issue": "12", "label": "forge",
                                                             "sender": "alice", "delivery": "run-1-1"}})

    # ---- B-INTK-037: a failed dispatch
    def test_b_intk_037_a_failed_dispatch_prints_the_error_to_stderr_and_exits_1(self):
        """send raises RuntimeError (the fake refuses with HTTP 404, which is not 403, so there is no fallback):
        the message goes to stderr, exit 1. The decision line is still on stdout."""
        r = self.run_main(DISPATCH_FAIL="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("dispatch failed: HTTP 404: Not Found", r.stderr)
        self.assertTrue(r.stdout.startswith("dispatch "))
        self.assertNotIn("dispatched", r.stdout)


if __name__ == "__main__":
    unittest.main()
