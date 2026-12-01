#!/usr/bin/env python3
"""Characterisation of the pre-flight check (preflight.py at 470a3f9), SPEC-005, register rows B-PRE-*.

Each test runs preflight.py as a process over the fake gh. `healthy()` sets a target whose every check passes, and each
test changes one thing. The workflow forge-preflight.yml is read from the reference (B-PRE-033, B-PRE-036).
"""
import base64
import subprocess
import sys
import unittest

from harness import BIN, FakeHub
from test_char_snapshot import env_for, load_module, load_yaml, run_split, script, workflow

SHA = "a" * 40
OK_ENV = dict(TARGET="o/r", ENGINE_REPO="eng/forge", ENGINE_TOKEN="engine-token-value", TARGET_TOKEN="target-token-value",
              APP_SLUG="forge", ACTOR="alice", ALLOWED="o/r", BOT_LOGIN="forge[bot]", APP_ID="123", HAS_APP_KEY="1",
              HAS_CLAUDE="1")
WORKFLOWS = ["forge-ba-claude", "forge-planner-claude", "forge-coder-claude", "forge-reviewer-claude",
             "forge-orchestrator", "forge-intake"]


def b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def caller(uses: str = f"eng/forge/.github/workflows/forge-intake.yml@{SHA}", engine_ref: str = SHA,
           before: str = "") -> str:
    return (f"name: forge\n{before}on:\n  issues:\n    types: [labeled]\njobs:\n  intake:\n"
            f"    uses: {uses}\n    with:\n      engine-ref: {engine_ref}\n")


class PreflightRows(FakeHub):
    def healthy(self, caller_text: str = None, **fixture):
        """Fixtures of a target where every check passes; `fixture` overrides files by fake-gh path name."""
        self.reset()
        self.write("repo-labels.txt", "forge\nready-for-dev\nclarified\n")
        self.write("workflows.json", {"workflows": [{"name": n, "state": "active"} for n in WORKFLOWS]})
        self.write("contents/.github/workflows/forge.yml", {"content": b64(caller_text or caller())})
        self.write("engine-targets.json", {"content": b64("print('intake')\n")})
        for name, value in fixture.items():
            self.write(name, value)

    def run_pf(self, drop=(), **extra):
        env = env_for(BIN, FAKE_DIR=self.dir, **dict(OK_ENV, **extra))
        for k in drop:
            env.pop(k, None)
        r = subprocess.run([sys.executable, script("preflight.py")], env=env, capture_output=True, text=True)
        self.r = r
        return r

    # ---- B-PRE-002: ENGINE_REPO missing
    def test_b_pre_002_missing_engine_repo_exits_1_after_the_heading_is_printed(self):
        """A valid TARGET but no ENGINE_REPO: the heading and table header are printed, then `missing environment
        variable 'ENGINE_REPO'` on stderr, exit 1."""
        self.healthy()
        r = self.run_pf(drop=("ENGINE_REPO",))
        self.assertEqual(r.returncode, 1)
        self.assertIn("## Forge pre-flight for `o/r`", r.stdout)
        self.assertIn("missing environment variable 'ENGINE_REPO'", r.stderr)

    # ---- B-PRE-011: no App slug
    def test_b_pre_011_an_empty_app_slug_gives_a_warning_and_exit_0(self):
        """With APP_SLUG empty the bot login is not compared: a WARN row, the run still passes (exit 0)."""
        self.healthy()
        r = self.run_pf(APP_SLUG="")
        self.assertEqual(r.returncode, 0)
        self.assertIn("| WARN | bot login | the App slug is unknown, so `FORGE_BOT_LOGIN` was not compared |", r.stdout)
        self.assertIn("**0 failed, 1 warnings.**", r.stdout)

    # ---- B-PRE-015: permission lookup
    def test_b_pre_015_a_bracketed_actor_is_not_looked_up_and_a_failed_or_blank_lookup_fails(self):
        """ACTOR must match letters, digits and hyphens. `x[bot]` is refused without calling the API. A failing lookup
        (the fake answers 403 for the call) and a blank permission are both FAIL `permission lookup`."""
        self.healthy()
        r = self.run_pf(ACTOR="x[bot]")
        self.assertIn("| FAIL | permission lookup | the App token cannot read collaborator permissions of the target |",
                      r.stdout)
        self.assertFalse(any("collaborators" in c for c in self.read("calls.log").splitlines()))
        self.healthy(**{"role.calls": "1"})
        r = self.run_pf(ROLE_FAIL="1")
        self.assertIn("| FAIL | permission lookup |", r.stdout)
        self.healthy()
        r = self.run_pf(PERM="")
        self.assertIn("| FAIL | permission lookup |", r.stdout)
        self.healthy()
        self.assertIn("| PASS | permission lookup | `alice` has `write` on the target", self.run_pf().stdout)

    # ---- B-PRE-018: the caller's uses and engine-ref
    def test_b_pre_018_the_first_uses_and_the_first_engine_ref_are_taken_whatever_they_are(self):
        """The first `uses: x@ref` and the first `engine-ref:` are used. With no engine-ref: `no uses: ...@ref or no
        engine-ref found`. With an unrelated `uses:` above the intake, that action is taken as the caller's."""
        no_ref = caller().replace("      engine-ref: " + SHA + "\n", "")
        self.healthy(caller_text=no_ref)
        r = self.run_pf()
        self.assertIn("| FAIL | caller workflow | no `uses: ...@ref` or no `engine-ref` found |", r.stdout)
        above = caller(before="steps:\n  uses: actions/checkout@v4\n")
        self.healthy(caller_text=above)
        r = self.run_pf()
        self.assertIn("| FAIL | caller workflow | `uses` is pinned to `v4` but `engine-ref` is", r.stdout)

    # ---- B-PRE-021: the engine the caller calls
    def test_b_pre_021_a_caller_of_another_engine_fails_and_the_repository_name_is_case_blind(self):
        """`uses` names a repository other than ENGINE_REPO: `calls <x>, not this engine`. The comparison ignores case,
        so the same engine spelt in capitals passes."""
        self.healthy(caller_text=caller(uses=f"someone/else/.github/workflows/forge-intake.yml@{SHA}"))
        r = self.run_pf()
        self.assertIn("| FAIL | caller workflow | calls `someone/else`, not this engine (`eng/forge`) |", r.stdout)
        self.healthy(caller_text=caller(uses=f"ENG/Forge/.github/workflows/forge-intake.yml@{SHA}"))
        self.assertIn("| PASS | caller workflow | pinned to a full commit SHA, both places equal |", self.run_pf().stdout)

    # ---- B-PRE-029: the gh helper
    def test_b_pre_029_a_failing_gh_returns_none_and_a_passing_one_returns_stdout_unstripped(self):
        """Preflight.gh returns None when gh exits non-zero, never raises. Otherwise the stdout is returned as it is
        (the newline kept, here from a jq filter). The token is given to the child as GH_TOKEN only, not stored in the environment."""
        self.healthy()
        pf = load_module("preflight.py").Preflight(env_for(BIN, FAKE_DIR=self.dir, **OK_ENV))
        self.assertIsNone(pf.gh("tok-one", "api", "repos/o/r/unknown/path"))
        self.assertEqual(pf.gh("tok-two", "api", "repos/o/r", "--jq", ".full_name"), "o/r\n")
        self.assertEqual(self.read("tokens.log").splitlines()[-1], "tok-two")
        self.assertNotIn("GH_TOKEN", pf.e)

    # ---- B-PRE-030: no secret in the output
    def test_b_pre_030_neither_token_value_appears_in_the_output(self):
        """The run prints the table only: the token values (TARGET_TOKEN, ENGINE_TOKEN) never appear in stdout or
        stderr, on a healthy target and on one whose permission lookup fails."""
        self.healthy()
        self.assertTrue(self.run_pf().stdout)
        self.healthy(**{"role.calls": "1"})
        r = self.run_pf(ROLE_FAIL="1")
        self.assertIn("| FAIL | permission lookup |", r.stdout)
        for secret in (OK_ENV["TARGET_TOKEN"], OK_ENV["ENGINE_TOKEN"]):
            self.assertNotIn(secret, r.stdout + r.stderr)

    # ---- B-PRE-033: the split step
    def test_b_pre_033_the_split_step_rejects_a_bad_target_and_writes_owner_and_repo(self):
        """Run from the reference workflow: a target that is not owner/name gives `::error::target must be owner/name`
        and exit 1 (the job stops before any token). A valid one writes owner and repo to GITHUB_OUTPUT."""
        for bad in ("noslash", "o/r/x", "o r", "o/r;ls", ""):
            with self.subTest(target=bad):
                rc, out, err, outputs = run_split(bad)
                self.assertEqual((rc, out.strip()), (1, "::error::target must be owner/name"))
                self.assertEqual(outputs, {})
        rc, out, err, outputs = run_split("my-org/my.repo_1")
        self.assertEqual((rc, outputs), (0, {"owner": "my-org", "repo": "my.repo_1"}))

    # ---- B-PRE-036: the environment of the checks step
    def test_b_pre_036_the_checks_step_maps_each_variable_to_its_documented_source(self):
        """The `Run the checks` step's env maps each variable to the source named in forge-preflight.yml."""
        step = next(s for s in load_yaml(workflow("forge-preflight.yml"))["jobs"]["check"]["steps"]
                    if s.get("name") == "Run the checks")
        self.assertEqual(step["env"], {
            "TARGET": "${{ inputs.target }}", "ENGINE_REPO": "${{ github.repository }}",
            "ENGINE_TOKEN": "${{ github.token }}", "TARGET_TOKEN": "${{ steps.app.outputs.token }}",
            "APP_SLUG": "${{ steps.app.outputs.app-slug }}", "ACTOR": "${{ github.actor }}",
            "ALLOWED": "${{ vars.FORGE_ALLOWED_TARGETS }}", "BOT_LOGIN": "${{ vars.FORGE_BOT_LOGIN }}",
            "APP_ID": "${{ vars.FORGE_APP_ID }}",
            "HAS_APP_KEY": "${{ secrets.FORGE_APP_KEY != '' && '1' || '' }}",
            "HAS_CLAUDE": "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN != '' && '1' || '' }}"})


if __name__ == "__main__":
    unittest.main()
