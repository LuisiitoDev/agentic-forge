#!/usr/bin/env python3
"""Tests of eval_skill.py (ADR-0050): deterministic scoring of an agent's result against a skill's evaluation case."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLAUDE = os.path.join(ROOT, ".github", "forge", "claude")
sys.path.insert(0, CLAUDE)
import eval_skill  # noqa: E402
import validate_skill  # noqa: E402

RESULT = "## Coder result: ready-for-review\n\n```yaml\nstatus: ready-for-review\n```\n\nAdded Button.test.tsx.\n"
NAMES = ["frontend/src/Button.tsx", "frontend/src/Button.test.tsx", ""]


class Score(unittest.TestCase):
    def test_each_check(self):
        cases = {
            "status is ready-for-review": True, "status is blocked": False,
            "changed frontend/src": True, "changed frontend/src/": True, "changed backend": False,
            "changed only frontend": True, "changed only frontend/src/Button.tsx": False,
            "changed nothing": False,
            "mention button.test.tsx": True, "does not mention Button.test.tsx": False,
            "does not mention snapshot": True,
        }
        for check, expected in cases.items():
            with self.subTest(check):
                self.assertTrue(validate_skill.CHECK.fullmatch(check), check)
                self.assertEqual(eval_skill.score(check, RESULT, NAMES), expected)

    def test_prefix_is_a_path_not_a_string(self):
        self.assertFalse(eval_skill.score("changed front", RESULT, NAMES))

    def test_no_changes(self):
        self.assertTrue(eval_skill.score("changed nothing", RESULT, [""]))
        self.assertTrue(eval_skill.score("changed only src", RESULT, []))

    def test_unknown_check(self):
        with self.assertRaises(ValueError):
            eval_skill.score("looks good", RESULT, NAMES)

    def test_a_missing_run_fails_every_check(self):
        self.assertEqual(eval_skill.check_case({"checks": ["changed nothing"]}, None), [("changed nothing", False)])


class Cli(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.cases = f"{self.d}/cases.json"
        with open(self.cases, "w") as f:
            json.dump([{"fixture": "add a button", "checks": ["status is ready-for-review", "changed frontend/src"]},
                       {"fixture": "a | b", "checks": ["changed nothing"]}], f)

    def write_run(self, base, n, result, names):
        os.makedirs(f"{base}/case-{n}")
        with open(f"{base}/case-{n}/result.md", "w") as f:
            f.write(result)
        with open(f"{base}/case-{n}/names.txt", "w") as f:
            f.write("\n".join(names))

    def cli(self, *args):
        return subprocess.run([sys.executable, f"{CLAUDE}/eval_skill.py", *args], capture_output=True, text=True)

    def test_check(self):
        self.write_run(self.d, 1, RESULT, NAMES)
        r = self.cli("check", self.cases, "1", f"{self.d}/case-1/result.md", f"{self.d}/case-1/names.txt")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(r.stdout, "PASS status is ready-for-review\nPASS changed frontend/src\n")
        r = self.cli("check", self.cases, "2", f"{self.d}/case-1/result.md", f"{self.d}/case-1/names.txt")
        self.assertEqual((r.returncode, r.stdout), (1, "FAIL changed nothing\n"))
        self.assertEqual(self.cli("check", self.cases, "9", "x", "y").returncode, 2)

    def test_report(self):
        self.write_run(f"{self.d}/with", 1, RESULT, NAMES)
        self.write_run(f"{self.d}/with", 2, RESULT, [])
        self.write_run(f"{self.d}/without", 1, RESULT.replace("ready-for-review", "blocked"), [])
        r = self.cli("report", self.cases, f"{self.d}/with", f"{self.d}/without")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("| 1 | add a button | 2/2 | 0/2 |", r.stdout)
        self.assertIn("| 2 | a / b | 1/1 | 0/1 |", r.stdout)


if __name__ == "__main__":
    unittest.main()
