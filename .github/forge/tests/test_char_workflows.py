#!/usr/bin/env python3
"""Characterisation of the workflows at 470a3f9, SPEC-005, register rows B-WF-ORCH-*, B-WF-INTK-* and B-WF-DLV-*.

The shell of a workflow step is run, not only read, where the row describes a decision: the `resolve` step of
forge-orchestrator.yml, and `intake.py` through its workflow's env. The rest is read from the workflow YAML of the
reference (PyYAML). B-WF-INTK-002, -008 and -012 are not covered: the register marks them not-verified-here.
"""
import subprocess
import sys
import unittest

from harness import BIN, FakeHub
import ast

from test_char_snapshot import (env_for, load_yaml, read_text, reference_root, run_block, run_resolve, script,
                                workflow)

HUMAN = dict(EVENT_NAME="workflow_dispatch", I_TARGET="o/r", I_ISSUE="12", I_LABEL="forge", I_SENDER="alice",
             ALLOWED="o/r")
RESUME = dict(EVENT_NAME="workflow_dispatch", I_TARGET="o/r", I_ISSUE="12", I_AGENT="coder",
              I_SINCE="2026-11-18T08:59:00Z", I_STAGES="2", I_WAITED="30", ALLOWED="o/r")
PIN = "3d3c42e5aac5ba805825da76410c181273ba90b1"


def orch(name: str) -> dict:
    return load_yaml(workflow(name))


class OrchestratorWorkflow(unittest.TestCase):
    """forge-orchestrator.yml: the resolve step, the route job."""

    # ---- B-WF-ORCH-002: the resolve job
    def test_b_wf_orch_002_resolve_has_no_token_checkout_or_expression_in_its_script(self):
        """The resolve job runs on ubuntu-latest for at most 5 minutes, has no checkout, no secret and no token. Its
        script starts with `set -euo pipefail` and contains no `${{`: event data arrives only through `env:`."""
        job = orch("forge-orchestrator.yml")["jobs"]["resolve"]
        self.assertEqual((job["runs-on"], job["timeout-minutes"]), ("ubuntu-latest", 5))
        self.assertNotIn("permissions", job)
        self.assertFalse(any("uses" in s for s in job["steps"]))
        self.assertNotIn("secrets.", str(job))
        self.assertFalse(any("TOKEN" in k.upper() for k in job["steps"][0]["env"]))
        run = run_block("forge-orchestrator.yml", "resolve", step_id="r")
        self.assertTrue(run.lstrip().startswith("set -euo pipefail"))
        self.assertNotIn("${{", run)

    # ---- B-WF-ORCH-003: the skip helper
    def test_b_wf_orch_003_skip_prints_why_writes_valid_false_and_exits_0(self):
        """An invalid event: `skipped: <reason>` on stdout, `valid=false` as the only output, exit 0 (the run succeeds
        and does nothing more)."""
        rc, out, err, outputs = run_resolve(EVENT_NAME="push")
        self.assertEqual((rc, out.strip()), (0, "skipped: unsupported event"))
        self.assertEqual(outputs, {"valid": "false"})
        self.assertEqual(orch("forge-orchestrator.yml")["jobs"]["route"]["if"], "needs.resolve.outputs.valid == 'true'")

    # ---- B-WF-ORCH-004: repository_dispatch
    def test_b_wf_orch_004_repository_dispatch_is_a_human_event_from_the_payload(self):
        """Kept for callers pinned to an older engine: `kind=human` with target, issue, sender and label read from
        client_payload (the P_* variables)."""
        rc, out, err, o = run_resolve(EVENT_NAME="repository_dispatch", P_TARGET="o/r", P_ISSUE="12",
                                      P_SENDER="alice", P_LABEL="ready-for-dev", ALLOWED="o/r")
        self.assertEqual((rc, o["valid"], o["kind"]), (0, "true", "human"))
        self.assertEqual((o["target"], o["issue"], o["sender"], o["label"]), ("o/r", "12", "alice", "ready-for-dev"))

    # ---- B-WF-ORCH-005: workflow_dispatch with a label
    def test_b_wf_orch_005_a_label_makes_a_human_event_even_with_resume_inputs(self):
        """A non-empty label wins: `kind=human`, and the resume fields are not passed on (agent is empty)."""
        rc, out, err, o = run_resolve(**dict(HUMAN, I_AGENT="coder", I_SINCE="2026-11-18T08:59:00Z",
                                            I_STAGES="2", I_WAITED="3"))
        self.assertEqual((o["valid"], o["kind"], o["agent"], o["since"]), ("true", "human", "", ""))

    # ---- B-WF-ORCH-006: workflow_dispatch without a label
    def test_b_wf_orch_006_an_empty_label_makes_a_resume_with_its_fields(self):
        """`kind=resume` and agent, since, stages and waited from the inputs; the sender and label are empty."""
        rc, out, err, o = run_resolve(**RESUME)
        self.assertEqual((o["valid"], o["kind"]), ("true", "resume"))
        self.assertEqual((o["agent"], o["since"], o["stages"], o["waited"]),
                         ("coder", "2026-11-18T08:59:00Z", "2", "30"))
        self.assertEqual((o["sender"], o["label"]), ("", ""))

    # ---- B-WF-ORCH-007: resume values
    def test_b_wf_orch_007_each_malformed_resume_value_is_skipped_with_its_name(self):
        """agent must be ba, planner, coder or reviewer; since the ISO UTC `Z` form; stages and waited digits only.
        Each failure skips with `malformed <field>`."""
        bad = {"I_AGENT": ["BA", "ba2", ""], "I_SINCE": ["2026-11-18 08:59:00", "2026-11-18T08:59:00"],
               "I_STAGES": ["x", "-1", ""], "I_WAITED": ["1.5", ""]}
        for var, values in bad.items():
            for v in values:
                with self.subTest(var=var, value=v):
                    rc, out, err, o = run_resolve(**dict(RESUME, **{var: v}))
                    field = {"I_AGENT": "agent", "I_SINCE": "since", "I_STAGES": "stages", "I_WAITED": "waited"}[var]
                    self.assertEqual((rc, out.strip(), o["valid"]), (0, f"skipped: malformed {field}", "false"))

    # ---- B-WF-ORCH-008: other events
    def test_b_wf_orch_008_other_event_names_are_skipped_as_unsupported(self):
        for name in ("schedule", "push", "pull_request"):
            with self.subTest(event=name):
                rc, out, err, o = run_resolve(EVENT_NAME=name)
                self.assertEqual((rc, out.strip(), o), (0, "skipped: unsupported event", {"valid": "false"}))

    # ---- B-WF-ORCH-009: human sender and label
    def test_b_wf_orch_009_a_human_sender_must_match_the_login_pattern_and_the_label_be_one_of_four(self):
        """sender: letters, digits and hyphens, optionally a `[bot]` suffix. label: forge, ready-for-dev, clarified or
        retry. Otherwise `malformed sender` or `label not handled`."""
        ok, _, _, o = run_resolve(**dict(HUMAN, I_SENDER="forge[bot]"))
        self.assertEqual(o["valid"], "true")
        self.assertEqual(run_resolve(**dict(HUMAN, I_SENDER="bad name"))[1].strip(), "skipped: malformed sender")
        self.assertEqual(run_resolve(**dict(HUMAN, I_SENDER="a_b"))[1].strip(), "skipped: malformed sender")
        self.assertEqual(run_resolve(**dict(HUMAN, I_LABEL="bogus"))[1].strip(), "skipped: label not handled")
        self.assertEqual(run_resolve(**dict(HUMAN, I_LABEL="retry"))[3]["valid"], "true")

    # ---- B-WF-ORCH-010: target and issue
    def test_b_wf_orch_010_target_and_issue_are_checked_for_every_kind(self):
        """target matches owner/name of safe characters; issue is digits. Otherwise skip."""
        self.assertEqual(run_resolve(**dict(HUMAN, I_TARGET="o/r/x"))[1].strip(), "skipped: malformed target")
        self.assertEqual(run_resolve(**dict(HUMAN, I_TARGET="o r"))[1].strip(), "skipped: malformed target")
        self.assertEqual(run_resolve(**dict(HUMAN, I_ISSUE="12a"))[1].strip(), "skipped: malformed issue number")
        self.assertEqual(run_resolve(**dict(RESUME, I_TARGET="o/r/x"))[1].strip(), "skipped: malformed target")

    # ---- B-WF-ORCH-011: the allowlist
    def test_b_wf_orch_011_the_allowlist_is_split_trimmed_and_compared_without_case(self):
        """FORGE_ALLOWED_TARGETS is split on commas and newlines, spaces removed, compared case-insensitively. An empty
        value, or no match, skips before any credential exists."""
        cases = {"O/R": "true", "a/b, o/r": "true", "a/b\no/r": "true", " o/r ": "true", "": "skip",
                 "other/x": "skip", "o/rr": "skip"}
        for allowed, want in cases.items():
            with self.subTest(allowed=allowed):
                rc, out, err, o = run_resolve(**dict(HUMAN, ALLOWED=allowed))
                if want == "true":
                    self.assertEqual(o["valid"], "true")
                else:
                    self.assertEqual(out.strip(), "skipped: target is not on the allowlist")

    # ---- B-WF-ORCH-012: the outputs of a valid event
    def test_b_wf_orch_012_a_valid_event_outputs_all_twelve_fields_with_owner_and_repo_split(self):
        """valid=true and kind, target, owner, repo, issue, sender, label, agent, since, stages, waited. owner is the
        part before the first `/`, repo the part after the last."""
        rc, out, err, o = run_resolve(**dict(HUMAN, I_TARGET="my-org/my.repo_1", ALLOWED="my-org/my.repo_1"))
        self.assertEqual(set(o), {"valid", "kind", "target", "owner", "repo", "issue", "sender", "label", "agent",
                                  "since", "stages", "waited"})
        self.assertEqual((o["owner"], o["repo"]), ("my-org", "my.repo_1"))

    # ---- B-WF-ORCH-013: the route job's condition
    def test_b_wf_orch_013_route_runs_only_when_resolve_is_valid(self):
        job = orch("forge-orchestrator.yml")["jobs"]["route"]
        self.assertEqual(job["needs"], "resolve")
        self.assertEqual(job["if"], "needs.resolve.outputs.valid == 'true'")

    # ---- B-WF-ORCH-016: the checkout of the route job
    def test_b_wf_orch_016_the_route_checkout_is_pinned_sparse_and_without_credentials(self):
        """actions/checkout pinned by a full SHA, sparse to .github/forge, persist-credentials false."""
        step = orch("forge-orchestrator.yml")["jobs"]["route"]["steps"][0]
        self.assertTrue(step["uses"].startswith("actions/checkout@"))
        self.assertTrue(step["uses"].endswith(PIN))
        self.assertEqual(step["with"], {"sparse-checkout": ".github/forge", "persist-credentials": False})


class IntakeWorkflow(FakeHub):
    """forge-intake.yml and the caller template."""

    def setUp(self):
        super().setUp()
        self.w = orch("forge-intake.yml")

    # ---- B-WF-INTK-004: the job
    def test_b_wf_intk_004_the_intake_job_has_no_concurrency_condition_or_dependency(self):
        job = self.w["jobs"]["intake"]
        self.assertEqual((job["runs-on"], job["timeout-minutes"]), ("ubuntu-latest", 5))
        self.assertNotIn("concurrency", job)
        self.assertNotIn("if", job)
        self.assertNotIn("needs", job)

    # ---- B-WF-INTK-006: the script's environment
    def test_b_wf_intk_006_the_script_environment_maps_event_fields_and_no_text(self):
        """The step's env: the event fields from github.*, the constants of the engine, and the dispatch secret. No
        title, body or comment text is mapped."""
        env = self.w["jobs"]["intake"]["steps"][1]["env"]
        self.assertEqual(set(env), {"EVENT_NAME", "ACTION", "REPO", "SENDER", "SENDER_TYPE", "ISSUE", "IS_PR", "LABEL",
                                    "LABELS_JSON", "DELIVERY", "ENGINE_REPO", "ENGINE_BRANCH", "DISPATCH_TOKEN"})
        self.assertEqual(env["EVENT_NAME"], "${{ github.event_name }}")
        self.assertEqual(env["IS_PR"], "${{ github.event.issue.pull_request != null }}")
        self.assertEqual(env["LABELS_JSON"], "${{ toJSON(github.event.issue.labels.*.name) }}")
        self.assertEqual(env["DELIVERY"], "run-${{ github.run_id }}-${{ github.run_attempt }}")
        self.assertEqual((env["ENGINE_REPO"], env["ENGINE_BRANCH"]), ("LuisiitoDev/agentic-forge", "main"))
        self.assertEqual(env["DISPATCH_TOKEN"], "${{ secrets.dispatch-token }}")
        self.assertFalse(any(w in k.lower() for k in env for w in ("title", "body", "comment")))

    # ---- B-WF-INTK-009: the engine branch and the checkout
    def test_b_wf_intk_009_the_dispatch_targets_main_while_the_script_comes_from_engine_ref(self):
        """The dispatch goes to ENGINE_BRANCH `main`, while the script is checked out at the caller's engine-ref. The
        orchestrator started is the one on main."""
        self.assertEqual(self.w["jobs"]["intake"]["steps"][1]["env"]["ENGINE_BRANCH"], "main")
        checkout = self.w["jobs"]["intake"]["steps"][0]
        self.assertEqual(checkout["with"]["ref"], "${{ inputs.engine-ref }}")

    # ---- B-WF-INTK-010: documentation versus code
    def test_b_wf_intk_010_the_workflow_text_says_repository_dispatch_and_allowlist_the_code_does_not(self):
        """Observation: the header says `one repository_dispatch` and a step says `the allowlist`; the code first sends
        workflow_dispatch and has no allowlist (`FORGE_ALLOWED` is not in intake.py). Recorded, not fixed."""
        text = read_text(workflow("forge-intake.yml"))
        self.assertIn("one repository_dispatch", text)
        self.assertIn("the allowlist", text)
        intake = read_text(script("intake.py"))
        self.assertIn("actions/workflows/forge-orchestrator.yml/dispatches", intake)
        # The module docstring names the orchestrator's allowlist; the code has no allowlist (ADR-0032).
        tree = ast.parse(intake)
        docstring_node = tree.body[0].value
        code_strings = [n.value for n in ast.walk(tree)
                        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n is not docstring_node]
        self.assertFalse([v for v in code_strings if "ALLOWED" in v])

    # ---- B-WF-INTK-017: the caller's secret mapping
    def test_b_wf_intk_017_the_caller_template_passes_the_target_secret_as_the_dispatch_token(self):
        """The caller maps `dispatch-token` to the target's FORGE_DISPATCH_TOKEN. With that secret unset the script
        receives an empty token and refuses (`no dispatch token`, exit 1, no gh call)."""
        caller = load_yaml(f"{reference_root()}/.github/forge/templates/forge-caller.yml")
        job = next(iter(caller["jobs"].values()))
        self.assertEqual(job["secrets"], {"dispatch-token": "${{ secrets.FORGE_DISPATCH_TOKEN }}"})
        self.reset()
        env = env_for(BIN, FAKE_DIR=self.dir, EVENT_NAME="issues", ACTION="labeled", REPO="o/r", SENDER="alice",
                      SENDER_TYPE="User", ISSUE="12", IS_PR="false", LABEL="forge", LABELS_JSON="[]",
                      DELIVERY="run-1-1", ENGINE_REPO="eng/forge", ENGINE_BRANCH="main", DISPATCH_TOKEN="")
        r = subprocess.run([sys.executable, script("intake.py")], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no dispatch token", r.stderr)
        self.assertEqual(self.read("calls.log"), "")


class AgentDeliveryWorkflow(unittest.TestCase):
    """forge-agent-claude.yml, the deliver job."""

    def setUp(self):
        self.job = load_yaml(workflow("forge-agent-claude.yml"))["jobs"]["deliver"]
        self.steps = {s.get("name"): s for s in self.job["steps"] if s.get("name")}

    # ---- B-WF-DLV-003: the target checkout
    def test_b_wf_dlv_003_the_deliver_checkout_keeps_depth_and_credentials_for_the_push(self):
        """The target is checked out at `target` with fetch-depth 0 and persist-credentials true, with the App token,
        so that `git push` from it works."""
        s = self.steps["Checkout the target"]["with"]
        self.assertEqual((s["path"], s["fetch-depth"], s["persist-credentials"]), ("target", 0, True))
        self.assertEqual(s["repository"], "${{ inputs.target }}")
        self.assertEqual(s["token"], "${{ steps.app.outputs.token }}")

    # ---- B-WF-DLV-004: the deliver step
    def test_b_wf_dlv_004_the_deliver_step_gets_the_artifact_and_its_environment(self):
        """The result artifact is downloaded to `artifacts`; the deliver step gets AGENT, TARGET, ISSUE, THREAD, PR,
        REF, the App token as GH_TOKEN, ART=artifacts, ENGINE_DIR=engine and FORGE_BOT_LOGIN, and runs deliver.py."""
        upload = self.steps["Download the result"]
        self.assertEqual(upload["with"], {"name": "agent-result", "path": "artifacts"})
        step = self.steps["Deliver"]
        self.assertEqual(set(step["env"]), {"AGENT", "TARGET", "ISSUE", "THREAD", "PR", "REF", "GH_TOKEN", "ART",
                                            "ENGINE_DIR", "FORGE_BOT_LOGIN"})
        self.assertEqual(step["env"]["GH_TOKEN"], "${{ steps.app.outputs.token }}")
        self.assertEqual((step["env"]["ART"], step["env"]["ENGINE_DIR"]), ("artifacts", "engine"))
        self.assertEqual(step["run"], "python3 engine/.github/forge/claude/deliver.py")


if __name__ == "__main__":
    unittest.main()
