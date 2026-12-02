#!/usr/bin/env python3
"""ADR-0047 step 3: the agent specs ask for the JSON result block, and each example in them is a valid result."""
import os
import re
import sys
import unittest

from harness import FORGE

sys.path.insert(0, f"{FORGE}/claude")
import result_block as rb  # noqa: E402

ROLES = ("ba", "planner", "coder", "reviewer")


def examples(agent):
    """The ````markdown fences of the spec that start with a result heading and hold a json block (the examples)."""
    with open(f"{FORGE}/agents/{agent}.md", encoding="utf-8") as f:
        text = f.read()
    found = re.findall(r"^````markdown\n(## \w+ result: [a-z-]+\n.*?)^````$", text, re.S | re.M)
    return [e for e in found if "```json" in e]


class AgentSpecsAskForJson(unittest.TestCase):
    def test_every_example_validates_against_agent_result_1(self):
        for agent in ROLES:
            with self.subTest(agent=agent):
                found = examples(agent)
                self.assertTrue(found, "no example in the spec")
                for example in found:
                    out = rb.canonical_comment(example.rstrip("\n"), agent)
                    self.assertIn("```json\n{", out)

    def test_the_specs_name_no_yaml_result_and_forbid_engine_written_parts(self):
        for agent in ROLES:
            with open(f"{FORGE}/agents/{agent}.md", encoding="utf-8") as f:
                text = f.read()
            self.assertNotIn("```yaml", text, agent)
            for needle in ("`Plan commit:`", "`schema`", "a `yaml` fence"):
                self.assertIn(needle, text, agent)

    def test_the_runtime_context_describes_the_json_block(self):
        with open(f"{FORGE}/runtime/context.md", encoding="utf-8") as f:
            text = f.read()
        self.assertIn("one fenced block labelled\n  `json`", text)
        self.assertNotIn("```yaml", text)


if __name__ == "__main__":
    unittest.main()
