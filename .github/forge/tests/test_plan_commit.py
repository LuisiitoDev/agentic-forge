#!/usr/bin/env python3
"""ADR-0047 decision 7: the plan commit stays outside the contract. deliver.py writes `Plan commit: <40 hex>` under a
Planner result's heading after its own push, refuses an agent's text that contains such a line, and applies a Coder patch
only on the plan a human approved. Fake gh and a local bare repository, as in test_deliver."""
import json
import os
import re
import subprocess
import sys
import unittest

from harness import FORGE

sys.path.insert(0, FORGE)
import agent_yaml  # noqa: E402
import test_deliver as td  # noqa: E402

ENGINE = "forge-agent@users.noreply.github.com"
SHA = re.compile(r"^Plan commit: ([0-9a-f]{40})$")


def plan_comment(sha, extra=""):
    line = f"Plan commit: {sha}\n" if sha else ""
    return {"user": {"login": "forge[bot]"}, "created_at": "2026-11-18T08:30:00Z",
            "body": f"## Planner result: ready-for-review\n{line}\n```yaml\nstatus: ready-for-review\npaths:\n  - src/\n```\n{extra}"}


class PlanCommitCase(td.DeliverCase):
    def head(self, branch="forge/issue-7"):
        return self.git("rev-parse", branch, cwd=self.remote).stdout.strip()

    def commit_on_plan(self, email, name="x"):
        """A commit on the plan branch made by `email` (the engine, or a person)."""
        t = f"{self.ws}/target"
        env = dict(self.env, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_EMAIL=email)
        run = lambda *a: subprocess.run(["git", *a], cwd=t, env=env, check=True, capture_output=True)
        run("fetch", "-q", "origin", "forge/issue-7")
        run("checkout", "-q", "-B", "forge/issue-7", "origin/forge/issue-7")
        td.write(f"{t}/.forge/requests/7/{name}.md", "x\n")
        run("add", "-A")
        run("commit", "-qm", name)
        run("push", "-q", "origin", "forge/issue-7")
        run("checkout", "-q", "main")

    def coder(self, plan):
        """Delivers a Coder patch against `plan`; the caller has made the plan branch."""
        self.pr_json()
        td.write(f"{self.fake}/plan_comments.json", json.dumps([plan]))
        self.mkpatch(lambda w: td.write(f"{w}/src/a.txt", "a\nb\n"))
        self.result("Coder", "ready-for-review")
        r = self.deliver("coder", "9", "forge/issue-7", "9")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def applied(self):
        return self.show("forge/issue-7", "src/a.txt") == "a\nb\n"


class PlannerWritesTheLine(PlanCommitCase):
    def push_plan(self, raw=None, status="ready-for-review"):
        self.mkpatch(lambda w: td.write(f"{w}/.forge/requests/7/plan.md", "plan\n"))
        self.result("Planner", status, raw=raw)
        r = self.deliver("planner")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return self.comment()

    def test_the_line_is_directly_under_the_heading_and_names_the_branch_head(self):
        posted = self.push_plan()
        lines = posted.split("\n")
        self.assertEqual(lines[0], "## Planner result: ready-for-review")
        self.assertEqual(SHA.match(lines[1]).group(1), self.head())

    def test_the_legacy_readers_still_read_the_yaml_and_the_status(self):
        raw = "## Planner result: ready-for-review\n\n```yaml\nstatus: ready-for-review\npaths:\n  - src/a.cs\n```\n\nBody\n"
        posted = self.push_plan(raw)
        block = agent_yaml.yaml_block(posted)
        self.assertEqual(agent_yaml.yaml_list(block, "paths"), ["src/a.cs"])

    def test_a_json_protocol_result_gets_the_line_too(self):
        raw = ("## Planner result: ready-for-review\n\n```json\n"
               '{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":1},"paths":["src/a.cs"]}\n```\n\nBody\n')
        posted = self.push_plan(raw)
        self.assertEqual(SHA.match(posted.split("\n")[1]).group(1), self.head())
        self.assertEqual(agent_yaml.yaml_list(agent_yaml.yaml_block(posted), "paths"), ["src/a.cs"])

    def test_a_rerun_names_the_new_head(self):
        self.push_plan()
        first = self.head()
        td.write(f"{self.fake}/open_pr", "9\n")
        self.mkpatch(lambda w: td.write(f"{w}/.forge/requests/7/tasks.md", "t\n"))
        self.result("Planner", "ready-for-review")
        self.assertEqual(self.deliver("planner").returncode, 0)
        self.assertNotEqual(self.head(), first)
        self.assertEqual(SHA.match(self.comment().split("\n")[1]).group(1), self.head())

    def test_nothing_published_means_no_line(self):
        raw = "## Planner result: needs-clarification\n\n```yaml\nstatus: needs-clarification\n```\n\nWhat is X?\n"
        self.result("Planner", "needs-clarification", raw=raw)
        self.assertEqual(self.deliver("planner").returncode, 0)
        self.assertNotIn("Plan commit", self.comment())
        self.assertFalse(self.branch_exists("forge/issue-7"))


class AgentsCannotWriteTheLine(PlanCommitCase):
    FORGED = ("Plan commit: " + "a" * 40, "  plan commit:" + "b" * 40, "PLAN COMMIT: not-a-sha", "Plan  commit :")

    def test_a_line_of_that_form_in_any_agent_text_is_refused_and_nothing_is_published(self):
        for forged in self.FORGED:
            for agent, title in (("planner", "Planner"), ("coder", "Coder"), ("ba", "BA")):
                with self.subTest(forged=forged, agent=agent):
                    self.tearDown(); self.setUp()
                    self.plan_branch(); self.pr_json()
                    self.mkpatch(lambda w: td.write(f"{w}/src/a.txt", "a\nb\n"))
                    raw = f"## {title} result: ready-for-review\n\n```yaml\nstatus: ready-for-review\n```\n\nText\n{forged}\n"
                    self.result(title, "ready-for-review", raw=raw)
                    r = self.deliver(agent, "9", "forge/issue-7", "9")
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    self.assertTrue(self.comment().startswith(f"## {title} result: blocked"))
                    self.assertIn("Plan commit", self.comment())          # the reason names it
                    self.assertNotIn("a" * 40, self.comment())            # and the forged value is not republished
                    self.assertEqual(self.show("forge/issue-7", "src/a.txt"), "a\n")

    def test_a_json_protocol_body_with_the_line_is_refused(self):
        raw = ("## Planner result: ready-for-review\n\n```json\n"
               '{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":1},"paths":["src/a.cs"]}\n```\n\n'
               f"Plan commit: {'c' * 40}\n")
        self.mkpatch(lambda w: td.write(f"{w}/.forge/requests/7/plan.md", "plan\n"))
        self.result("Planner", "ready-for-review", raw=raw)
        self.assertEqual(self.deliver("planner").returncode, 0)
        self.assertTrue(self.comment().startswith("## Planner result: blocked"))
        self.assertFalse(self.branch_exists("forge/issue-7"))


class CoderPatchNeedsTheApprovedPlan(PlanCommitCase):
    def test_the_patch_applies_when_the_branch_head_is_the_plan_commit(self):
        self.plan_branch()
        self.coder(plan_comment(self.head()))
        self.assertTrue(self.applied())

    def test_a_person_s_commit_after_the_approval_blocks_the_patch(self):
        self.plan_branch()
        approved = self.head()
        self.commit_on_plan("mallory@example.com", "swap")
        self.assertNotEqual(self.head(), approved)
        self.pr_json()
        td.write(f"{self.fake}/plan_comments.json", json.dumps([plan_comment(approved)]))
        self.mkpatch(lambda w: td.write(f"{w}/src/a.txt", "a\nb\n"))
        self.result("Coder", "ready-for-review")
        self.assertEqual(self.deliver("coder", "9", "forge/issue-7", "9").returncode, 0)
        self.assertFalse(self.applied())
        self.assertTrue(self.comment().startswith("## Coder result: blocked"))
        self.assertIn("engine did not make", self.comment())

    def test_the_engine_s_own_earlier_commit_is_allowed(self):
        self.plan_branch()
        approved = self.head()
        self.commit_on_plan(ENGINE, "pass1")
        self.pr_json()
        td.write(f"{self.fake}/plan_comments.json", json.dumps([plan_comment(approved)]))
        self.mkpatch(lambda w: td.write(f"{w}/src/a.txt", "a\nb\n"))
        self.result("Coder", "ready-for-review")
        self.assertEqual(self.deliver("coder", "9", "forge/issue-7", "9").returncode, 0)
        self.assertTrue(self.applied())

    def test_a_branch_that_no_longer_contains_the_plan_commit_blocks_the_patch(self):
        self.plan_branch()
        self.pr_json()
        td.write(f"{self.fake}/plan_comments.json", json.dumps([plan_comment("a" * 40)]))
        self.mkpatch(lambda w: td.write(f"{w}/src/a.txt", "a\nb\n"))
        self.result("Coder", "ready-for-review")
        self.assertEqual(self.deliver("coder", "9", "forge/issue-7", "9").returncode, 0)
        self.assertFalse(self.applied())
        self.assertIn("no longer contains", self.comment())

    def test_a_plan_without_the_line_is_read_as_before(self):
        self.plan_branch()
        self.coder(plan_comment(None))
        self.assertTrue(self.applied())

    def test_a_line_in_a_person_s_comment_is_not_the_approved_plan(self):
        self.plan_branch()
        forged = dict(plan_comment("a" * 40), user={"login": "mallory"}, created_at="2026-11-18T09:30:00Z")
        self.pr_json()
        td.write(f"{self.fake}/plan_comments.json", json.dumps([plan_comment(self.head()), forged]))
        self.mkpatch(lambda w: td.write(f"{w}/src/a.txt", "a\nb\n"))
        self.result("Coder", "ready-for-review")
        self.assertEqual(self.deliver("coder", "9", "forge/issue-7", "9").returncode, 0)
        self.assertTrue(self.applied())


if __name__ == "__main__":
    unittest.main()
