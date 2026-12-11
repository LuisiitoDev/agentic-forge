#!/usr/bin/env python3
"""Tests of the Skilltron's workflow and scripts (ADR-0050): its prompt, its model, and the delivery that validates a
proposal and stages it for a draft pull request. No GitHub, no network."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLAUDE = os.path.join(ROOT, ".github", "forge", "claude")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "forge-skilltron-claude.yml")
sys.path.insert(0, CLAUDE)
import build_skilltron_prompt  # noqa: E402
import choose_model  # noqa: E402
import collect_changes  # noqa: E402
import deliver_skill  # noqa: E402

EXPR = "$" + "{{"
GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")

SKILL = """---
name: {name}
description: Use it for {name}
agents: [coder]
scope: o/r
version: {version}
origin: {origin}
source_runs: [11, 12]
---

# {name}

1. Do the thing.
"""
EVALS = '[{"fixture": "a", "checks": ["status is done"]}, {"fixture": "b", "checks": ["changed nothing"]}]\n'
RESULT = "## Skilltron result: proposed\n\n```yaml\nstatus: proposed\nskill: one\nversion: 1\n```\n\n### Pattern\n\nSeen twice.\n"


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, check=True, capture_output=True, text=True).stdout


class Model(unittest.TestCase):
    def test_sonnet_unless_pinned(self):
        self.assertEqual(choose_model.choose("skilltron", "", "", {}), "sonnet")
        self.assertEqual(choose_model.choose("skilltron", "", "", {"FORGE_MODEL_SKILLTRON": "opus"}), "opus")


class Prompt(unittest.TestCase):
    def test_spec_without_frontmatter_and_the_inputs(self):
        out = build_skilltron_prompt.build({"ENGINE_DIR": ROOT, "TARGET": "o/r"})
        self.assertIn("# Skilltron", out)
        self.assertNotIn("write_paths:", out)
        self.assertIn("history/results.md", out)
        self.assertIn(f"{ROOT}/.github/forge/skills/_proposed/<name>/", out)
        self.assertTrue(out.rstrip().endswith("then the YAML block and the body."))

    def test_bad_target(self):
        with self.assertRaises(ValueError):
            build_skilltron_prompt.build({"ENGINE_DIR": ROOT, "TARGET": "o/r\nx"})


class Result(unittest.TestCase):
    def test_accepted_and_cleaned(self):
        status, text = deliver_skill.check_result(RESULT + "<!-- hidden -->\n@someone\n")
        self.assertEqual(status, "proposed")
        self.assertNotIn("hidden", text)
        self.assertNotIn("@someone", text)

    def test_refused(self):
        for bad in ("## Coder result: done\n", "## Skilltron result: merged\n",
                    RESULT.replace("status: proposed", "status: none"),
                    RESULT + "ghp_" + "a" * 36 + "\n"):
            with self.subTest(bad[:30]), self.assertRaises(deliver_skill.Refused):
                deliver_skill.check_result(bad)


class Changes(unittest.TestCase):
    P = ".github/forge/skills/_proposed/one/"

    def test_one_proposal(self):
        self.assertEqual(deliver_skill.check_changes([self.P + "SKILL.md", self.P + "evals/cases.json", ""], b""), "one")

    def test_refused(self):
        cases = [
            [],
            [self.P + "SKILL.md"],
            [self.P + "SKILL.md", self.P + "evals/cases.json", ".github/forge/claude/guard.py"],
            [self.P + "SKILL.md", self.P + "evals/cases.json", ".github/forge/skills/_proposed/two/SKILL.md"],
            [self.P + "SKILL.md", self.P + "evals/cases.json", self.P + "run.sh"],
        ]
        for names in cases:
            with self.subTest(names), self.assertRaises(deliver_skill.Refused):
                deliver_skill.check_changes(names, b"")
        with self.assertRaises(deliver_skill.Refused):
            deliver_skill.check_changes([self.P + "SKILL.md", self.P + "evals/cases.json"], b"\nnew file mode 120000\n")


class Stage(unittest.TestCase):
    """A proposal applied to a copy of this repository's skills, as the deliver job does."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.repo = f"{self.dir}/repo"
        shutil.copytree(f"{ROOT}/.github/forge/skills", f"{self.repo}/.github/forge/skills")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")

    def propose(self, name, version=1, origin="generated", extra=None):
        base, work = f"{self.dir}/base", f"{self.dir}/work"
        shutil.copytree(self.repo, base, ignore=shutil.ignore_patterns(".git"))
        shutil.copytree(base, work)
        d = f"{work}/.github/forge/skills/_proposed/{name}"
        os.makedirs(f"{d}/evals")
        with open(f"{d}/SKILL.md", "w") as f:
            f.write(SKILL.format(name=name, version=version, origin=origin))
        with open(f"{d}/evals/cases.json", "w") as f:
            f.write(EVALS)
        if extra:
            os.makedirs(os.path.dirname(f"{work}/{extra}"), exist_ok=True)
            with open(f"{work}/{extra}", "w") as f:
                f.write("x\n")
        patch, names = f"{self.dir}/changes.patch", f"{self.dir}/names.txt"
        collect_changes.collect(base, work, patch, names)
        if extra:       # a names.txt that hides the extra file: only the patch shows it
            return patch
        with open(names) as f, open(patch, "rb") as p:
            self.assertEqual(deliver_skill.check_changes(f.read().split("\n"), p.read()), name)
        return patch

    def test_new_skill_is_moved_and_enabled(self):
        fields = deliver_skill.stage(self.repo, "one", self.propose("one"))
        self.assertEqual(fields["version"], "1")
        self.assertTrue(os.path.isfile(f"{self.repo}/.github/forge/skills/one/SKILL.md"))
        self.assertFalse(os.path.exists(f"{self.repo}/.github/forge/skills/_proposed"))
        with open(f"{self.repo}/.github/forge/skills/index.json") as f:
            index = json.load(f)["skills"]
        self.assertEqual(index["one"], {"enabled": True})
        self.assertIn("react-test-conventions", index)
        staged = git(self.repo, "diff", "--cached", "--name-only").split()
        self.assertEqual(sorted(staged), [".github/forge/skills/index.json", ".github/forge/skills/one/SKILL.md",
                                          ".github/forge/skills/one/evals/cases.json"])

    def test_an_improvement_must_raise_the_version(self):
        with self.assertRaises(deliver_skill.Refused):
            deliver_skill.stage(self.repo, "react-test-conventions", self.propose("react-test-conventions", version=1))

    def test_an_improvement_replaces_the_skill(self):
        deliver_skill.stage(self.repo, "react-test-conventions", self.propose("react-test-conventions", version=2))
        with open(f"{self.repo}/.github/forge/skills/react-test-conventions/SKILL.md") as f:
            self.assertIn("version: 2", f.read())

    def test_a_patch_with_other_files_is_refused(self):
        for extra in (".github/forge/claude/extra.py", ".github/forge/skills/index.json.bak",
                      ".github/forge/skills/_proposed/one/run.sh"):
            with self.subTest(extra):
                shutil.rmtree(f"{self.dir}/base", True)
                shutil.rmtree(f"{self.dir}/work", True)
                git(self.repo, "reset", "-q", "--hard")
                git(self.repo, "clean", "-qfdx")
                with self.assertRaises(deliver_skill.Refused):
                    deliver_skill.stage(self.repo, "one", self.propose("one", extra=extra))

    def test_only_generated_proposals(self):
        with self.assertRaises(deliver_skill.Refused):
            deliver_skill.stage(self.repo, "one", self.propose("one", origin="manual"))

    def test_pr_body_says_the_merge_is_the_approval(self):
        body = deliver_skill.pr_body("R", "o/r", {"name": "one", "version": "1", "source_runs": "[11, 12]"})
        self.assertIn("Merging this pull request is the approval", body)
        self.assertTrue(body.endswith("R"))


class Workflow(unittest.TestCase):
    def setUp(self):
        with open(WORKFLOW) as f:
            self.text = f.read()
        self.w = yaml.safe_load(self.text)

    def tokens(self, job):
        return [s["with"] for s in self.w["jobs"][job]["steps"] if "create-github-app-token" in s.get("uses", "")]

    def test_started_by_hand_with_no_default_permissions(self):
        self.assertEqual(list(self.w[True]), ["workflow_dispatch"])
        self.assertEqual(self.w["permissions"], {})
        self.assertEqual(self.w["jobs"]["agent"]["permissions"], {"contents": "read"})
        self.assertEqual(self.w["jobs"]["deliver"]["permissions"], {})

    def test_the_agent_job_holds_no_write_token(self):
        (t,) = self.tokens("agent")
        self.assertEqual(t["repositories"], "${{ inputs.target_repo_name }}")
        self.assertEqual({k: v for k, v in t.items() if k.startswith("permission-")},
                         {"permission-issues": "read", "permission-pull-requests": "read"})
        claude = [s for s in self.w["jobs"]["agent"]["steps"] if "claude-awf" in s.get("uses", "")][0]
        self.assertEqual(claude["with"]["github-token"], "")

    def test_the_deliver_job_writes_only_to_this_repository(self):
        (t,) = self.tokens("deliver")
        self.assertEqual(t["repositories"], "${{ github.event.repository.name }}")
        self.assertEqual({k: v for k, v in t.items() if k.startswith("permission-")},
                         {"permission-contents": "write", "permission-pull-requests": "write"})

    def test_no_expression_in_run_actions_pinned_and_scripts_exist(self):
        steps = [s for j in self.w["jobs"].values() for s in j["steps"]]
        self.assertEqual([s for s in steps if EXPR in s.get("run", "")], [])
        self.assertEqual([s["uses"] for s in steps if s.get("uses") and not s["uses"].startswith("./")
                          and not re.search(r"@[0-9a-f]{40}$", s["uses"])], [])
        scripts = set(re.findall(r"(?:engine|\.claude-base)/(\.github/forge/claude/[a-z_]+\.py)", self.text))
        self.assertEqual(len(scripts), 6)
        self.assertEqual([p for p in scripts if not os.path.isfile(f"{ROOT}/{p}")], [])

    def test_changes_are_collected_with_the_pristine_script(self):
        self.assertIn("python3 .claude-base/.github/forge/claude/collect_changes.py .claude-base engine", self.text)


if __name__ == "__main__":
    unittest.main()
