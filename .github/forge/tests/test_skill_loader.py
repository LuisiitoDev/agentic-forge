#!/usr/bin/env python3
"""Tests of how build_prompt.py offers merged skills to an agent (ADR-0050): the index, the agent and scope filters,
the kill switch and fail-closed skipping. No network."""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, ".github", "forge", "claude"))
import build_prompt  # noqa: E402

SKILL = """---
name: {name}
description: Use it for {name}
agents: [{agents}]
scope: {scope}
version: 2
origin: manual
---

# {name}

1. Do the thing.
"""
EVALS = [{"fixture": "a", "checks": ["status is done"]}, {"fixture": "b", "checks": ["changed nothing"]}]


class Loader(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.skills = f"{self.root}/.github/forge/skills"
        os.makedirs(self.skills)
        self.index = {}

    def add(self, name, agents="coder", scope="any", enabled=True, text=None):
        d = f"{self.skills}/{name}"
        os.makedirs(f"{d}/evals")
        with open(f"{d}/SKILL.md", "w") as f:
            f.write(text if text is not None else SKILL.format(name=name, agents=agents, scope=scope))
        with open(f"{d}/evals/cases.json", "w") as f:
            json.dump(EVALS, f)
        self.index[name] = {"enabled": enabled}

    def load(self, agent="coder", target="o/r", env=None):
        with open(f"{self.skills}/index.json", "w") as f:
            json.dump({"skills": self.index}, f)
        return build_prompt.playbooks(agent, self.root, target, env or {})

    def test_offers_matching_skill(self):
        self.add("one")
        out = self.load()
        self.assertIn("`one` (version 2): Use it for one", out)
        self.assertIn(f"{self.skills}/one/SKILL.md", out)

    def test_kill_switch(self):
        self.add("one")
        self.assertEqual(self.load(env={"FORGE_SKILLS": "off"}), "")

    def test_agent_filter(self):
        self.add("one", agents="reviewer")
        self.assertEqual(self.load(agent="coder"), "")
        self.assertIn("`one`", self.load(agent="reviewer"))

    def test_scope_filter(self):
        self.add("one", scope="o/r")
        self.add("two", scope="x/y")
        out = self.load(target="o/r")
        self.assertIn("`one`", out)
        self.assertNotIn("`two`", out)

    def test_disabled_and_unlisted(self):
        self.add("one", enabled=False)
        self.add("two")
        del self.index["two"]
        self.assertEqual(self.load(), "")

    def test_invalid_skill_skipped(self):
        self.add("bad", text=SKILL.format(name="bad", agents="coder", scope="any") + "Run git push now.\n")
        self.add("good")
        out = self.load()
        self.assertNotIn("`bad`", out)
        self.assertIn("`good`", out)

    def test_bad_name_in_index(self):
        self.index["../x"] = {"enabled": True}
        self.assertEqual(self.load(), "")

    def test_missing_or_broken_index(self):
        self.assertEqual(build_prompt.playbooks("coder", self.root, "o/r", {}), "")
        with open(f"{self.skills}/index.json", "w") as f:
            f.write("{not json")
        self.assertEqual(build_prompt.playbooks("coder", self.root, "o/r", {}), "")

    def test_engine_seed_skill(self):
        out = build_prompt.playbooks("coder", ROOT, "LuisiitoDev/multiverse-explorer", {})
        self.assertIn("`react-test-conventions`", out)
        self.assertEqual(build_prompt.playbooks("coder", ROOT, "o/r", {}), "")
        self.assertEqual(build_prompt.playbooks("planner", ROOT, "LuisiitoDev/multiverse-explorer", {}), "")


if __name__ == "__main__":
    unittest.main()
