#!/usr/bin/env python3
"""Characterisation of the agents' result YAML readers, SPEC-005, register rows B-YAML-*.

The reader is orchestrate.py:62-152 at 470a3f9 (`yaml_block`, `yaml_field`, `yaml_nested`, `yaml_list`, `as_count`,
`result_status`), called directly. `deliver.yaml_status` is the second reader (B-YAML-030). B-YAML-031 compares the
working-tree `agent_yaml.py` (untracked, the Python reader the owner is moving to) with the reference functions.
Where a result is surprising the docstring says `BUG?`; the assertion records what the code does.
"""
import ast
import os
import unittest

from harness import ROOT
from test_char_snapshot import load_module

O = load_module("orchestrate.py")
D = load_module("claude/deliver.py")

FUNCS = ("yaml_block", "yaml_field", "yaml_nested", "_scalar", "yaml_list", "as_count")


class YamlRows(unittest.TestCase):
    # ---- B-YAML-003: fence recognition by prefix
    def test_b_yaml_003_a_fence_that_starts_with_yaml_counts_and_an_indented_one_does_not(self):
        """BUG? `line.startswith("```yaml")` matches ```` ```yamlfoo ```` and opens a block; an indented fence does not
        open one, so its block is empty."""
        self.assertEqual(O.yaml_block("```yamlfoo\na: 1\n```"), ["a: 1"])
        self.assertEqual(O.yaml_block("  ```yaml\na: 1\n```"), [])

    # ---- B-YAML-004: a yaml fence inside the block
    def test_b_yaml_004_a_yaml_fence_inside_the_block_is_skipped_not_closed(self):
        """A line starting ```yaml while inside the block is skipped; the block is not closed by it."""
        self.assertEqual(O.yaml_block("```yaml\na: 1\n```yaml\nb: 2\n```"), ["a: 1", "b: 2"])

    # ---- B-YAML-005: other fences and longer closers
    def test_b_yaml_005_a_non_yaml_fence_before_the_yaml_one_is_ignored_and_a_longer_closer_closes(self):
        """Before the yaml fence, a plain fence and its contents are ignored. Any line starting with three backticks
        closes the block, four or five included."""
        self.assertEqual(O.yaml_block("```\nx\n```\n```yaml\nstatus: a\n```"), ["status: a"])
        self.assertEqual(O.yaml_block("```yaml\na: 1\n````\nb: 2\n```"), ["a: 1"])

    # ---- B-YAML-006: unterminated fence
    def test_b_yaml_006_an_unterminated_fence_reads_to_the_end_of_the_body(self):
        """BUG? A fence that is never closed is read as complete: every following line is returned."""
        self.assertEqual(O.yaml_block("```yaml\na: 1"), ["a: 1"])

    # ---- B-YAML-008: CRLF
    def test_b_yaml_008_crlf_line_ends_leave_a_carriage_return_on_each_value(self):
        """BUG? The body is split on "\\n" only. Each line keeps its trailing \\r, so a status read through
        result_status is `ready\\r`, which is not `ready-for-review`. A list (yaml_list) is unaffected: it strips."""
        self.assertEqual(O.yaml_block("```yaml\r\na: 1\r\nb: 2\r\n```"), ["a: 1\r", "b: 2\r"])
        self.assertEqual(O.result_status({"body": "```yaml\r\nstatus: ready\r\n```"}), "ready\r")
        self.assertEqual(O.yaml_list(["paths:", "  - a\r"], "paths"), ["a"])

    # ---- B-YAML-010: prefix and colon
    def test_b_yaml_010_a_key_must_be_followed_by_a_colon_and_is_not_a_prefix(self):
        """`statusx:` does not match `status`. `status:ok` (no space after the colon) gives `ok`."""
        self.assertEqual(O.yaml_field(["statusx: 1", "status: 2"], "status"), "2")
        self.assertEqual(O.yaml_field(["statusx: 1"], "status"), "")
        self.assertEqual(O.yaml_field(["status:ok"], "status"), "ok")

    # ---- B-YAML-014: parent line with a comment
    def test_b_yaml_014_a_parent_line_with_a_trailing_comment_is_not_recognised(self):
        """`tasks: # c` is not the parent `tasks:`, so the nested value reads as absent."""
        self.assertEqual(O.yaml_nested(["tasks: # c", "  app: 3"], "tasks", "app"), "")
        self.assertEqual(O.yaml_nested(["tasks:", "  app: 3 # c"], "tasks", "app"), "3")

    # ---- B-YAML-016: depth of the nested key
    def test_b_yaml_016_any_deeper_indent_matches_and_the_first_match_wins(self):
        """BUG? The nested key is searched at any indentation under the parent: a grandchild `app: 3` is returned as
        `app`. The first of two equal keys wins. A tab indent also matches."""
        self.assertEqual(O.yaml_nested(["tasks:", "  sub:", "      app: 3"], "tasks", "app"), "3")
        self.assertEqual(O.yaml_nested(["tasks:", "  app: 1", "  app: 2"], "tasks", "app"), "1")
        self.assertEqual(O.yaml_nested(["tasks:", "\tapp: 3"], "tasks", "app"), "3")

    # ---- B-YAML-017: quotes and prefixes
    def test_b_yaml_017_a_quoted_count_reads_as_zero_and_prefixes_do_not_match(self):
        """BUG? yaml_nested keeps the quotes: `app: "3"` gives `"3"`, which as_count reads as 0. `application:` does not
        match `app`. `app:3` (no space) matches."""
        raw = O.yaml_nested(["tasks:", '  app: "3"'], "tasks", "app")
        self.assertEqual(raw, '"3"')
        self.assertEqual(O.as_count(raw), 0)
        self.assertEqual(O.yaml_nested(["tasks:", "  application: 3"], "tasks", "app"), "")
        self.assertEqual(O.yaml_nested(["tasks:", "  app:3"], "tasks", "app"), "3")

    # ---- B-YAML-021: blank lines in a list
    def test_b_yaml_021_blank_lines_inside_a_block_list_are_skipped(self):
        self.assertEqual(O.yaml_list(["paths:", "  - a", "", "  - b"], "paths"), ["a", "b"])

    # ---- B-YAML-025: repeated keys and lines before the key
    def test_b_yaml_025_only_the_first_top_level_key_counts_and_a_second_key_line_ends_the_block(self):
        """A repeated `paths:` key: only the first counts. A second `key:` line inside a block list ends the block.
        Items above the key are not collected."""
        self.assertEqual(O.yaml_list(["paths: [a]", "paths: [b]"], "paths"), ["a"])
        self.assertEqual(O.yaml_list(["paths:", "  - a", "paths:", "  - c"], "paths"), ["a"])
        self.assertEqual(O.yaml_list(["paths:", "  - a", "tasks: 1", "  - b"], "paths"), ["a"])
        self.assertEqual(O.yaml_list(["  - x", "paths:", "  - a"], "paths"), ["a"])

    # ---- B-YAML-030: the second reader, deliver.yaml_status
    def test_b_yaml_030_deliver_reads_status_differently_from_the_orchestrator_reader(self):
        """BUG? (a divergence) `deliver.yaml_status` is a second reader of `status:`. On these bodies it differs from
        `result_status`: a nested ```yaml fence ends its scan with an empty status, spaces are stripped on one side
        only, and it removes every quote at both ends (result_status removes only a leading or only a trailing quote,
        so a padded quoted value keeps one). Recorded for the divergence file, not fixed."""
        cases = {
            "nested fence": ("```yaml\n```yaml\nstatus: x\n```", "", "x"),
            "padded value": ("```yaml\nstatus:   ready   \n```", "ready", "ready   "),
            "quoted, padded": ('```yaml\nstatus: "ready" \n```', "ready", 'ready" '),
            "doubled quotes": ('```yaml\nstatus: ""ready""\n```', "ready", '"ready"'),
            "single quotes": ("```yaml\nstatus: 'ready'\n```", "'ready'", "'ready'"),
        }
        for name, (body, via_deliver, via_orch) in cases.items():
            with self.subTest(case=name):
                self.assertEqual(D.yaml_status(body), via_deliver)
                self.assertEqual(O.result_status({"body": body}), via_orch)

    # ---- B-YAML-031: working-tree reader equals the reference
    def test_b_yaml_031_the_working_tree_reader_has_the_same_functions_as_the_reference(self):
        """`agent_yaml.py` (working tree, untracked) carries the same six reader functions as orchestrate.py at
        470a3f9: their syntax trees are equal, and they give equal answers on a corpus of bodies. Skipped when the
        untracked file is absent."""
        path = os.path.join(ROOT, ".github", "forge", "agent_yaml.py")
        if not os.path.isfile(path):
            self.skipTest("agent_yaml.py is not in the working tree")
        with open(path, encoding="utf-8") as f:
            new = ast.parse(f.read())
        with open(os.path.join(os.path.dirname(O.__file__), "orchestrate.py"), encoding="utf-8") as f:
            old = ast.parse(f.read())
        import importlib.util
        spec = importlib.util.spec_from_file_location("agent_yaml_wt", path)
        Y = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(Y)
        for name in FUNCS:
            a = next(n for n in new.body if isinstance(n, ast.FunctionDef) and n.name == name)
            b = next(n for n in old.body if isinstance(n, ast.FunctionDef) and n.name == name)
            self.assertEqual(ast.dump(a), ast.dump(b), name)
        corpus = ["```yaml\na: 1\n```", "```yaml\nstatus: x\ntasks:\n  app: 2\npaths:\n  - p\n```", "```yaml\na: 1",
                  "```yaml\nstatus: ok\r\n```", "x", ""]
        for body in corpus:
            lines = O.yaml_block(body)
            self.assertEqual(Y.yaml_block(body), lines)
            self.assertEqual(Y.yaml_field(lines, "status"), O.yaml_field(lines, "status"))
            self.assertEqual(Y.yaml_list(lines, "paths"), O.yaml_list(lines, "paths"))
            self.assertEqual(Y.yaml_nested(lines, "tasks", "app"), O.yaml_nested(lines, "tasks", "app"))


if __name__ == "__main__":
    unittest.main()
