#!/usr/bin/env python3
"""Characterisation of the legacy and cross-cutting items at 470a3f9 (register rows B-LEG-*, SPEC-005).

B-LEG-001, 007, 017 and 019 are partial rows: the main behaviour is already asserted by an existing test, and these
tests cover the sub-aspect the register lists as a GAP. B-LEG-020 is a GAP row. The workflows are read from the
reference; the scripts run as processes over the fake gh.
"""
import ast
import unittest

from test_char_orchestrator import AWAIT, HUMAN
from test_char_snapshot import RefHub, load_yaml, read_text, reference_root, run_resolve, script, workflow


class LegacyRows(RefHub):
    # ---- B-LEG-001: repository_dispatch through the resolve step
    def test_b_leg_001_a_repository_dispatch_payload_is_validated_like_a_label_event(self):
        """The trigger exists (`repository_dispatch: types: [forge]`). The resolve step turns a valid payload into a
        human event; a bad sender, label or target, or a target off the allowlist, skips the run (valid=false)."""
        trig = load_yaml(workflow("forge-orchestrator.yml"))[True]
        self.assertEqual(trig["repository_dispatch"], {"types": ["forge"]})
        base = dict(EVENT_NAME="repository_dispatch", P_TARGET="o/r", P_ISSUE="12", P_SENDER="alice",
                    P_LABEL="forge", ALLOWED="o/r")
        rc, out, err, o = run_resolve(**base)
        self.assertEqual((o["valid"], o["kind"], o["target"], o["label"]), ("true", "human", "o/r", "forge"))
        self.assertEqual(run_resolve(**dict(base, P_SENDER="bad name"))[1].strip(), "skipped: malformed sender")
        self.assertEqual(run_resolve(**dict(base, P_LABEL="bogus"))[1].strip(), "skipped: label not handled")
        self.assertEqual(run_resolve(**dict(base, P_TARGET="o/r/x"))[1].strip(), "skipped: malformed target")
        self.assertEqual(run_resolve(**dict(base, ALLOWED="other/x"))[1].strip(),
                         "skipped: target is not on the allowlist")

    # ---- B-LEG-007: AWAIT_INTERVAL
    def test_b_leg_007_a_non_numeric_await_interval_exits_1_with_a_value_error_after_the_dispatch(self):
        """AWAIT_INTERVAL is read with float() when the wait starts. `soon` raises ValueError: the run is logged as
        `error: ValueError(...)` and exits 1, after the dispatch it made. (`0`, the existing test's value, works.)"""
        self.orchestrate(**HUMAN, labels="forge", **dict(AWAIT, AWAIT_INTERVAL="soon"))
        self.assertEqual(self.rc, 1)
        self.assertIn("error: ValueError(\"could not convert string to float: 'soon'\")", self.stderr)
        self.assertIn("forge-ba-claude", self.read("dispatch.log"))
        self.orchestrate(**HUMAN, labels="forge", **dict(AWAIT, AWAIT_INTERVAL="0"))
        self.assertNotIn("error:", self.stderr)

    # ---- B-LEG-017: the delivery input
    def test_b_leg_017_the_delivery_input_is_declared_and_never_read_by_the_orchestrator(self):
        """The intake sends `delivery` and the orchestrator workflow declares it as an input (default empty). Nothing in
        the resolve step or in orchestrate.py reads it: no string `delivery` in the script's code, no inputs.delivery
        in the resolve env."""
        wf = load_yaml(workflow("forge-orchestrator.yml"))
        self.assertIn("delivery", wf[True]["workflow_dispatch"]["inputs"])
        resolve_env = [s for s in wf["jobs"]["resolve"]["steps"] if s.get("id") == "r"][0]["env"]
        self.assertFalse([k for k, v in resolve_env.items() if "delivery" in str(v)])
        tree = ast.parse(read_text(script("orchestrate.py")))
        self.assertFalse([n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
                          and isinstance(n.value, str) and "delivery" in n.value])

    # ---- B-LEG-019: the hard-coded engine repository and branch
    def test_b_leg_019_the_intake_workflow_hard_codes_the_engine_repository_and_branch(self):
        """The intake workflow's checkout repository and its ENGINE_REPO and ENGINE_BRANCH are literals. The caller
        template's `uses:` names the same repository (its `@ref` is a placeholder in the template)."""
        intake = load_yaml(workflow("forge-intake.yml"))["jobs"]["intake"]["steps"]
        self.assertEqual(intake[0]["with"]["repository"], "LuisiitoDev/agentic-forge")
        env = intake[1]["env"]
        self.assertEqual((env["ENGINE_REPO"], env["ENGINE_BRANCH"]), ("LuisiitoDev/agentic-forge", "main"))
        caller = read_text(f"{reference_root()}/.github/forge/templates/forge-caller.yml")
        self.assertIn("uses: LuisiitoDev/agentic-forge/.github/workflows/forge-intake.yml@", caller)

    # ---- B-LEG-020: an unknown kind, unset or not one of the three
    def test_b_leg_020_an_unset_or_unknown_kind_exits_1_with_no_gh_call(self):
        """With FORGE_KIND not set at all (not only empty) the run is `unknown kind` and exits 1; a value outside
        human, agent and resume does the same. No gh call either way."""
        self.orchestrate(drop=("FORGE_KIND",))
        self.assertEqual(self.rc, 1)
        self.assertIn("[forge] unknown kind ", self.stderr)
        self.assertEqual(self.gh_calls(), [])
        self.orchestrate(FORGE_KIND="x")
        self.assertEqual(self.rc, 1)
        self.assertIn("[forge] unknown kind x", self.stderr)
        self.assertEqual(self.gh_calls(), [])


if __name__ == "__main__":
    unittest.main()
