#!/usr/bin/env python3
"""ME-72: deliver.yaml_status reads an UNTRUSTED agent result, so it must cut lines where agent_yaml.py and
orchestrate.cs do, on "\\n" only. str.splitlines() also splits on \\v, \\f, \\x1c-\\x1e, \\x85, U+2028, U+2029 and a lone
\\r, which let a separator move the status that gates the patch. The refusal of an agent-written `Plan commit:` line
must keep refusing it after any of those separators."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FORGE = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(FORGE, "claude"))
sys.path.insert(0, FORGE)
import agent_yaml  # noqa: E402
import deliver  # noqa: E402

SEPARATORS = ["\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", " ", " ", "\r"]
SHA = "a" * 40


def reference_status(body):
    """The status as agent_yaml.py reads it (orchestrate.cs cuts the same lines), trimmed as deliver trims it."""
    return agent_yaml.yaml_field(agent_yaml.yaml_block(body), "status").strip()


class YamlStatusSplit(unittest.TestCase):
    def cases(self, sep):
        return {
            # the separator hides the first fence's opening line: the readers on "\n" skip it and read the second
            "before the fence": f"x{sep}```yaml\nstatus: blocked\n```\n```yaml\nstatus: complete\n```\n",
            # the separator puts a `status:` line inside an earlier line: the readers on "\n" read the later one
            "before status": f"```yaml\nnote: x{sep}status: blocked\nstatus: complete\n```\n",
            # the separator hides the closing fence
            "before the closing fence": f"```yaml\nnote: x{sep}```\nstatus: complete\n```\n",
        }

    def test_status_agrees_with_agent_yaml_for_each_separator(self):
        for sep in SEPARATORS:
            for name, body in self.cases(sep).items():
                with self.subTest(sep=repr(sep), case=name):
                    self.assertEqual(deliver.yaml_status(body), reference_status(body))

    def test_the_values_the_cases_expect(self):
        for sep in SEPARATORS:
            for name, body in self.cases(sep).items():
                with self.subTest(sep=repr(sep), case=name):
                    self.assertEqual(deliver.yaml_status(body), "complete")

    def test_crlf_still_reads(self):
        body = "## BA result: complete\r\n\r\n```yaml\r\nstatus: complete  # ok\r\nsummary: x\r\n```\r\n"
        self.assertEqual(deliver.yaml_status(body), "complete")
        self.assertEqual(deliver.yaml_status(body.replace("complete  # ok", '"blocked"')), "blocked")

    def test_lf(self):
        self.assertEqual(deliver.yaml_status("```yaml\nstatus: blocked\n```\n"), "blocked")
        self.assertEqual(deliver.yaml_status("```yaml\nsummary: x\n```\n"), "")


class PlanCommitLineStillRefused(unittest.TestCase):
    def test_refused_after_any_separator(self):
        for sep in SEPARATORS:
            for text in (f"x{sep}Plan commit: {SHA}", f"x{sep}  plan  commit : {SHA}\n", f"x\n{sep}Plan commit: {SHA}"):
                with self.subTest(sep=repr(sep), text=text):
                    self.assertTrue(deliver.has_plan_commit_line(text))

    def test_plain_lines(self):
        self.assertTrue(deliver.has_plan_commit_line(f"a\nPlan commit: {SHA}\nb"))
        self.assertTrue(deliver.has_plan_commit_line(f"a\r\nPlan commit: {SHA}\r\n"))
        self.assertFalse(deliver.has_plan_commit_line("a\nthe plan commit is x\n"))


if __name__ == "__main__":
    unittest.main()
