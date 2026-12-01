#!/usr/bin/env python3
"""Tests for the intake decision logic (docs/intake-spec.md). No network, no GitHub: `gh` is the fake in tests/bin."""
import json
import unittest

from harness import FakeHub, Hook


class _Intake:
    """Decide and Send of intake.cs, through its test hook. Send's failure is a RuntimeError, as it was in Python."""

    hook = None

    def _call(self, request):
        if _Intake.hook is None:
            _Intake.hook = Hook("intake")
        answer = _Intake.hook.call(request)
        if "error" in answer:
            raise RuntimeError(answer["error"])
        return answer["ok"]

    def decide(self, env):
        return self._call({"fn": "decide", "env": env})

    def send(self, payload, env):
        return self._call({"fn": "send", "payload": payload, "env": env})


intake = _Intake()


def tearDownModule():
    if _Intake.hook:
        _Intake.hook.close()

DEFAULTS = dict(EVENT_NAME="issues", ACTION="labeled", REPO="me/app", SENDER="alice", SENDER_TYPE="User", ISSUE="7",
                IS_PR="false", LABEL="forge", ISSUE_LABELS="", BOT_LOGIN="my-forge[bot]",
                DELIVERY="run-1-1")


def dec(**kw):
    return intake.decide({**DEFAULTS, **kw})


def kind(out):
    return out.split(" ", 1)[0]


def payload(out):
    return json.loads(out[len("dispatch "):])


class Decide(unittest.TestCase):
    def ignored(self, name, **kw):
        with self.subTest(name):
            self.assertEqual(kind(dec(**kw)), "ignore", dec(**kw))

    def dispatched(self, name, **kw):
        with self.subTest(name):
            self.assertEqual(kind(dec(**kw)), "dispatch", dec(**kw))

    def test_labels(self):
        self.dispatched("I-01 label forge", LABEL="forge")
        self.dispatched("I-02 label ready-for-dev", LABEL="ready-for-dev")
        self.dispatched("I-02 label retry", LABEL="retry", ISSUE_LABELS="forge\nblocked")
        self.ignored("I-02 retry without forge", LABEL="retry", ISSUE_LABELS="blocked")
        for l in ("bug", "forge:claude", "not-forge", "forge ", "Forge", ""):
            self.ignored(f"I-03 label [{l}]", LABEL=l)

    def test_events(self):
        self.ignored("I-04 opened", ACTION="opened")
        self.ignored("I-04 unlabeled", ACTION="unlabeled")
        self.ignored("I-04 edited", EVENT_NAME="issue_comment", ACTION="edited", ISSUE_LABELS="forge")
        self.ignored("I-14 push", EVENT_NAME="push")
        self.ignored("I-14 empty", EVENT_NAME="")

    def test_comments_never_trigger(self):
        """ADR-0029: labels are the only trigger, so no comment is forwarded, not even on a request."""
        self.ignored("I-05 comment on a request", EVENT_NAME="issue_comment", ACTION="created", ISSUE_LABELS="forge")

    def test_clarified(self):
        r = dec(LABEL="clarified", ISSUE_LABELS="bug\nforge\nneeds-clarification")
        self.assertEqual(kind(r), "dispatch")
        self.assertEqual(payload(r)["label"], "clarified")
        self.ignored("I-06 no forge label", LABEL="clarified", ISSUE_LABELS="bug")
        self.ignored("I-06 only forge:claude", LABEL="clarified", ISSUE_LABELS="forge:claude")
        self.ignored("I-06 substring", LABEL="clarified", ISSUE_LABELS="not-forge")
        self.ignored("I-07 pull request", LABEL="clarified", ISSUE_LABELS="forge", IS_PR="true")
        self.ignored("I-07 pr on label event", IS_PR="true")

    def test_bots(self):
        self.ignored("I-08 type Bot", SENDER_TYPE="Bot")
        self.ignored("I-08 [bot] suffix", SENDER="someone[bot]")
        self.ignored("I-08 BOT_LOGIN case", SENDER="MY-FORGE[bot]", SENDER_TYPE="User")
        self.ignored("I-08 BOT_LOGIN plain", SENDER="forgebot", BOT_LOGIN="forgebot")

    def test_no_allowlist_here(self):
        """ADR-0032: the orchestrator holds the only allowlist, so the intake forwards any well-formed repository."""
        self.dispatched("I-09 any repository", REPO="other/repo")
        self.dispatched("I-10 other case", REPO="ME/APP")
        for t in ("app", "me/app/extra", "me/a pp", "/app", "me/", "me/app;x", "me/app\n"):
            self.ignored(f"I-11 repo [{t!r}]", REPO=t)

    def test_malformed_values(self):
        for n in ("abc", "0", "007", "-1", "", "1 2", "7.5", "7\n"):
            self.ignored(f"I-12 issue [{n!r}]", ISSUE=n)
        for s in ("a b", 'a"b', "x$(touch /tmp/x)", "x`touch /tmp/x`", "a\nb", "a;b", "", "alice\n"):
            out = dec(SENDER=s)
            with self.subTest(f"I-13 sender [{s!r}]"):
                self.assertEqual(kind(out), "ignore")
                for leak in ("$(", "`", "touch", "a b"):
                    self.assertNotIn(leak, out, "I-17 the reason echoes the input")

    def test_payload(self):
        r = dec(LABEL="forge", DELIVERY="run-9-2")
        self.assertEqual(payload(r), {"action": "labeled", "delivery": "run-9-2", "event": "issues", "issue": 7,
                                      "label": "forge", "sender": "alice", "target": "me/app"})
        self.assertIsInstance(payload(r)["issue"], int)
        r = dec(LABEL="clarified", ISSUE_LABELS="forge", SENDER="bob", REPO="Me/App")
        self.assertEqual(payload(r), {"action": "labeled", "delivery": "run-1-1", "event": "issues", "issue": 7,
                                      "label": "clarified", "sender": "bob", "target": "Me/App"})

    def test_ignore_is_one_line_and_deterministic(self):
        for kw in (dict(ACTION="opened"), dict(SENDER_TYPE="Bot"), dict(ISSUE="x"), dict(SENDER="a\nb")):
            out = dec(**kw)
            with self.subTest(kw):
                self.assertTrue(out.startswith("ignore "))
                self.assertNotIn("\n", out)
        self.assertEqual(dec(), dec())


class Send(FakeHub):
    PAYLOAD = '{"event":"issues","action":"labeled","target":"me/app","issue":7,"sender":"alice","delivery":"run-1-1","label":"forge"}'

    def send(self, **kw):
        self.reset()
        env = self.env(**{"ENGINE_REPO": "eng/forge", "DISPATCH_TOKEN": "dispatch-tok", "GH_TOKEN": "ambient-tok", **kw})
        try:
            intake.send(self.PAYLOAD, env)
            return True
        except RuntimeError:
            return False

    def test_success(self):
        self.assertTrue(self.send())
        event = json.loads(self.read("dispatch_event.json"))
        # ADR-0031: workflow_dispatch of the orchestrator, which needs only Actions: write
        self.assertEqual(event["path"], "repos/eng/forge/actions/workflows/forge-orchestrator.yml/dispatches")
        self.assertEqual(event["body"], {"ref": "main", "inputs": {"target": "me/app", "issue": "7", "label": "forge",
                                                                   "sender": "alice", "delivery": "run-1-1"}})
        self.assertEqual(set(self.read("tokens.log").split()), {"dispatch-tok"})

    def test_failure_is_an_error_that_says_why(self):
        self.reset()
        env = self.env(ENGINE_REPO="eng/forge", DISPATCH_TOKEN="dispatch-tok", DISPATCH_FAIL="1")
        with self.assertRaises(RuntimeError) as e:
            intake.send(self.PAYLOAD, env)
        self.assertIn("HTTP 404", str(e.exception))
        self.assertEqual(self.read("dispatch_event.json"), "")     # a 404 does not fall back

    def test_a_token_without_actions_write_falls_back_to_repository_dispatch(self):
        """A token made for the older intake (Contents: write only) keeps working, with a warning."""
        self.reset()
        env = self.env(ENGINE_REPO="eng/forge", DISPATCH_TOKEN="dispatch-tok", WF_DISPATCH_403="1")
        intake.send(self.PAYLOAD, env)
        event = json.loads(self.read("dispatch_event.json"))
        self.assertEqual(event["path"], "repos/eng/forge/dispatches")
        self.assertEqual(event["body"], {"event_type": "forge", "client_payload": json.loads(self.PAYLOAD)})

    def test_the_error_never_shows_the_token(self):
        self.reset()
        env = self.env(ENGINE_REPO="eng/forge", DISPATCH_TOKEN="dispatch-tok", WF_DISPATCH_403="1", DISPATCH_FAIL="1")
        with self.assertRaises(RuntimeError) as e:
            intake.send(self.PAYLOAD, env)
        self.assertIn("HTTP 403", str(e.exception))
        self.assertNotIn("dispatch-tok", str(e.exception))

    def test_no_token_never_falls_back_to_the_ambient_one(self):
        self.assertFalse(self.send(DISPATCH_TOKEN=""))
        self.assertEqual(self.read("tokens.log"), "")


if __name__ == "__main__":
    unittest.main()
