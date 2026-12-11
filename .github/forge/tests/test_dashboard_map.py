#!/usr/bin/env python3
"""Tests of dashboard/build_map.py (the engine map on the status page) and of its step in forge-dashboard.yml.

Runs on this work tree, not on the 470a3f9 snapshot: the map is newer than the characterisation register."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SCRIPT = os.path.join(ROOT, ".github", "forge", "dashboard", "build_map.py")
_spec = importlib.util.spec_from_file_location("build_map_worktree", SCRIPT)
build_map = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_map)

SKILL = """---
name: {name}
description: A test skill
agents: [coder]
scope: any
version: 1
origin: manual
---

# Test skill

Use it when testing.
"""


class Engine:
    """A copy of the engine's files the map reads, to change without touching the tree."""

    def __init__(self, test):
        self.dir = tempfile.mkdtemp()
        test.addCleanup(shutil.rmtree, self.dir, True)
        for rel in (".github/forge/agents", ".github/forge/claude", ".github/forge/skills", ".github/workflows",
                    ".github/actions"):
            shutil.copytree(os.path.join(ROOT, rel), os.path.join(self.dir, rel))
        shutil.copy(os.path.join(ROOT, ".github", "forge", "agent_yaml.py"), os.path.join(self.dir, ".github", "forge"))

    def write(self, rel, text):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


class Map(unittest.TestCase):
    def test_the_map_of_this_tree_lists_every_agent_in_pipeline_order_with_its_limits(self):
        m = build_map.build(ROOT, env={})
        ids = [a["id"] for a in m["agents"]]
        self.assertEqual(ids[:5], ["ba", "planner", "coder", "reviewer", "skilltron"])
        sk = next(a for a in m["agents"] if a["id"] == "skilltron")
        self.assertEqual(sk["model"], "sonnet")
        self.assertNotIn("Bash", sk["tools"])
        self.assertEqual(sk["network"], ["api.anthropic.com"])
        self.assertEqual(sk["workflow"], ".github/workflows/forge-skilltron-claude.yml")
        ba = next(a for a in m["agents"] if a["id"] == "ba")
        self.assertFalse(ba["writes"])

    def test_an_enabled_valid_skill_is_shown_on_the_agents_it_names_only(self):
        m = build_map.build(ROOT, env={})
        skill = next(s for s in m["skills"] if s["name"] == "react-test-conventions")
        self.assertTrue(skill["enabled"] and skill["valid"])
        for a in m["agents"]:
            self.assertEqual("react-test-conventions" in a["skills"], a["id"] in skill["agents"])

    def test_a_disabled_or_invalid_skill_is_listed_but_given_to_no_agent(self):
        e = Engine(self)
        e.write(".github/forge/skills/off-skill/SKILL.md", SKILL.format(name="off-skill"))
        e.write(".github/forge/skills/bad-skill/SKILL.md", SKILL.format(name="other-name"))
        e.write(".github/forge/skills/index.json", json.dumps(
            {"skills": {"off-skill": {"enabled": False}, "bad-skill": {"enabled": True}}}))
        m = build_map.build(e.dir, env={})
        by = {s["name"]: s for s in m["skills"]}
        self.assertFalse(by["off-skill"]["enabled"])
        self.assertFalse(by["bad-skill"]["valid"])
        self.assertTrue(by["bad-skill"]["problem"])
        self.assertTrue(by["react-test-conventions"]["indexed"] is False)  # folder kept, index entry removed
        self.assertEqual([a["skills"] for a in m["agents"]], [[]] * len(m["agents"]))

    def test_no_mcp_server_is_reported_while_the_engine_declares_none(self):
        self.assertEqual(build_map.build(ROOT, env={})["mcp"], {"servers": [], "files": []})

    def test_a_declared_mcp_server_is_reported_with_its_file(self):
        e = Engine(self)
        e.write(".mcp.json", json.dumps({"mcpServers": {"github": {"command": "x"}, "atlassian": {"url": "y"}}}))
        e.write(".github/actions/claude-awf/run.sh", "claude --mcp-config mcp.json\n")
        mcp = build_map.build(e.dir, env={})["mcp"]
        self.assertEqual(mcp["servers"], [{"name": "atlassian", "file": ".mcp.json"},
                                          {"name": "github", "file": ".mcp.json"}])
        self.assertEqual(mcp["files"], [".github/actions/claude-awf/run.sh", ".mcp.json"])

    def test_each_workflow_has_its_name_and_the_first_sentence_of_its_header(self):
        wf = {w["name"]: w for w in build_map.build(ROOT, env={})["workflows"]}
        self.assertEqual(wf["forge-dashboard"]["summary"], "Publishes the status page in site/ to GitHub Pages.")
        self.assertIn("forge-skilltron-claude", wf)

    def test_main_writes_the_file_with_the_commit_and_prints_the_counts(self):
        out = os.path.join(tempfile.mkdtemp(), "map.json")
        self.addCleanup(shutil.rmtree, os.path.dirname(out), True)
        r = subprocess.run([sys.executable, SCRIPT, ROOT, out], env=dict(os.environ, GITHUB_SHA="abc1234"),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("agents", r.stdout)
        with open(out, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["commit"], "abc1234")
        self.assertEqual(sorted(data), ["agents", "commit", "generated", "mcp", "skills", "workflows"])

    def test_main_without_two_arguments_is_a_usage_error(self):
        r = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class Workflow(unittest.TestCase):
    def setUp(self):
        import yaml
        with open(os.path.join(ROOT, ".github", "workflows", "forge-dashboard.yml"), encoding="utf-8") as f:
            self.wf = yaml.safe_load(f)

    def test_the_build_job_writes_map_json_into_the_pages_artifact(self):
        steps = self.wf["jobs"]["build"]["steps"]
        names = [s.get("name") for s in steps]
        step = steps[names.index("Build map.json")]
        self.assertEqual(step["run"], "python3 .github/forge/dashboard/build_map.py . site/data/map.json")
        self.assertNotIn("env", step)  # reads files only; no token
        upload = next(i for i, s in enumerate(steps) if s.get("uses", "").startswith("actions/upload-pages-artifact"))
        self.assertLess(names.index("Build map.json"), upload)

    def test_a_change_to_agents_skills_scripts_actions_or_workflows_on_main_redeploys_the_map(self):
        paths = self.wf[True]["push"]["paths"]
        for p in (".github/forge/agents/**", ".github/forge/skills/**", ".github/forge/claude/**",
                  ".github/actions/**", ".github/workflows/**"):
            self.assertIn(p, paths)


if __name__ == "__main__":
    unittest.main()
