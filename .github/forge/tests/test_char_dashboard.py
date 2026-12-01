#!/usr/bin/env python3
"""Characterisation of the status page data (dashboard/build_status.py and forge-dashboard.yml at 470a3f9), SPEC-005,
register rows B-DASH-*.

The functions are called from the reference module. The `gh run list` call is answered by a canned gh (the harness's
fake has no route for it); the process tests check the exact command line the script sends.
"""
import json
import re
import subprocess
import sys
import unittest

from test_char_snapshot import Canned, load_module, load_yaml, read_text, script, workflow
from harness import FakeHub

B = load_module("dashboard/build_status.py")
FIELDS = "databaseId,displayTitle,status,conclusion,createdAt,updatedAt,url,event"
T1, T2, T3, T5 = "2026-11-18T08:00:00Z", "2026-11-18T08:10:00Z", "2026-11-18T08:20:00Z", "2026-11-18T08:50:00Z"


def run(title, status="completed", conclusion="success", created=T1, updated=T2, rid=1):
    return {"databaseId": rid, "displayTitle": title, "status": status, "conclusion": conclusion,
            "createdAt": created, "updatedAt": updated, "url": f"https://runs/{rid}", "event": "workflow_dispatch"}


def stage(title_agent: str, target="o/r", issue=12, **kw):
    return run(f"forge-{title_agent}-claude {target}#{issue}", **kw)


class Dashboard(FakeHub):
    def build_file(self, canned: Canned, *, extra=None, argv_out="runs.json"):
        """Runs build_status.py as the workflow does; returns (process, output path, output text or None)."""
        out = f"{self.dir}/{argv_out}"
        r = subprocess.run([sys.executable, script("dashboard/build_status.py"), out], env=canned.env(**(extra or {})),
                           capture_output=True, text=True)
        try:
            text = read_text(out)
        except OSError:
            text = None
        return r, out, text

    # ---- B-DASH-001: the runs listing
    def test_b_dash_001_the_listing_is_gh_run_list_parsed_as_json_and_a_failure_stops_the_build(self):
        """`gh run list --repo <repo> --limit 300 --json <fields>`, parsed with json.loads; empty output is no runs; a
        non-zero exit raises (a traceback) and no file is written."""
        canned = Canned(self)
        canned.answer("run-list", out=json.dumps([run("forge-ba-claude o/r#12")]))
        r, out, text = self.build_file(canned, extra={"GITHUB_REPOSITORY": "o/r"})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(canned.calls(), [f"run list --repo o/r --limit 300 --json {FIELDS}"])
        self.assertEqual(json.loads(text)["requests"][0]["target"], "o/r")
        empty = Canned(self)
        r, out, text = self.build_file(empty, extra={"GITHUB_REPOSITORY": "o/r"})
        self.assertEqual((r.returncode, json.loads(text)["requests"]), (0, []))
        failing = Canned(self)
        failing.answer("run-list", rc=1, err="gh: no access")
        r, out, text = self.build_file(failing, argv_out="failed.json")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("CalledProcessError", r.stderr)
        self.assertIsNone(text)

    # ---- B-DASH-002: the title pattern
    def test_b_dash_002_only_titles_of_the_four_agents_in_the_exact_form_belong_to_a_request(self):
        """`forge-(ba|planner|coder|reviewer)-claude <target>#<issue>`, nothing after the number. The issue is read as
        an integer (`#05` is 5). Other titles are skipped."""
        titles = ["forge-ba-claude o/r#05", "forge-planner-claude o/r#5", "forge-ba-claude o/r#5 ",
                  "forge-ba-claude o/r#5 extra", "forge-orchestrator o/r#5", "forge-intake o/r#5",
                  "forge-ba-claude o/r#x", "forge-reviewer-claude o/r#7"]
        reqs = B.build([run(t) for t in titles])["requests"]
        self.assertEqual(sorted((r["target"], r["issue"]) for r in reqs), [("o/r", 5), ("o/r", 7)])

    # ---- B-DASH-003: several runs of one stage
    def test_b_dash_003_the_first_run_of_a_stage_in_list_order_is_kept_and_older_ones_still_move_updated(self):
        """runs are newest first. The first run of a stage gives its state; a later (older) one is ignored for the
        stage, but its updatedAt still raises the request's `updated` (the maximum of all of them)."""
        newer = stage("ba", status="completed", conclusion="success", updated=T2, rid=2)
        older = stage("ba", status="completed", conclusion="failure", updated=T5, rid=1)
        req = B.build([newer, older])["requests"][0]
        self.assertEqual(req["stages"]["ba"]["state"], "success")
        self.assertEqual(req["stages"]["ba"]["run_url"], "https://runs/2")
        self.assertEqual(req["updated"], T5)

    # ---- B-DASH-004: states of an unfinished run
    def test_b_dash_004_an_unfinished_run_is_running_only_when_in_progress_otherwise_queued(self):
        for status, want in (("in_progress", "running"), ("queued", "queued"), ("waiting", "queued"),
                             ("requested", "queued"), ("pending", "queued")):
            with self.subTest(status=status):
                self.assertEqual(B.stage_state({"status": status, "conclusion": None}), want)

    # ---- B-DASH-005: conclusions of a finished run
    def test_b_dash_005_a_completed_run_maps_three_conclusions_and_every_other_one_to_failed(self):
        """success, failure and cancelled map to success, failed and cancelled. Any other conclusion (timed_out,
        skipped, neutral, action_required, empty, None) is shown as `failed`: an unknown counts as a failure (fail
        closed for the page)."""
        table = {"success": "success", "failure": "failed", "cancelled": "cancelled", "timed_out": "failed",
                 "skipped": "failed", "neutral": "failed", "action_required": "failed", "": "failed", None: "failed"}
        for conclusion, want in table.items():
            with self.subTest(conclusion=conclusion):
                self.assertEqual(B.stage_state({"status": "completed", "conclusion": conclusion}), want)

    # ---- B-DASH-006, 007, 008, 009: the request state
    def test_b_dash_006_any_failed_stage_makes_the_request_failed(self):
        self.assertEqual(B.request_state({"ba": {"state": "success"}, "planner": {"state": "failed"},
                                          "coder": {"state": "running"}}), "failed")

    def test_b_dash_007_no_failed_stage_and_one_running_or_queued_makes_it_running(self):
        self.assertEqual(B.request_state({"ba": {"state": "success"}, "planner": {"state": "queued"}}), "running")
        self.assertEqual(B.request_state({"ba": {"state": "running"}}), "running")

    def test_b_dash_008_a_successful_reviewer_with_nothing_else_running_is_waiting_for_a_human(self):
        full = {s: {"state": "success"} for s in ("ba", "planner", "coder", "reviewer")}
        self.assertEqual(B.request_state(full), "waiting_human")
        self.assertEqual(B.request_state({"ba": {"state": "success"}, "reviewer": {"state": "success"}}),
                         "waiting_human")
        self.assertEqual(B.request_state({"ba": {"state": "success"}, "reviewer": {"state": "cancelled"}}), "done")

    def test_b_dash_009_otherwise_done_so_a_midway_request_can_read_done(self):
        """BUG? (open) The state comes from the runs, not from the labels: a request with only a successful `ba` run,
        or only a cancelled stage, reads `done` although the pipeline is midway. `idle` only for no stages, which
        build() never produces."""
        self.assertEqual(B.request_state({"ba": {"state": "success"}}), "done")
        self.assertEqual(B.request_state({"ba": {"state": "cancelled"}}), "done")
        self.assertEqual(B.request_state({}), "idle")

    # ---- B-DASH-010: output shape and ordering
    def test_b_dash_010_output_shape_orders_stages_and_requests_newest_first(self):
        """Top level: generated (ISO time), stages (the four names), requests. Each request: target, issue, stages in the
        STAGES order, updated, state. Requests are sorted by updated, newest first."""
        runs = [stage("coder", target="o/r", issue=12, updated=T2, rid=3),
                stage("ba", target="o/r", issue=12, updated=T2, rid=2),
                stage("ba", target="o/r", issue=40, updated=T5, rid=4)]
        data = B.build(runs)
        self.assertEqual(data["stages"], ["ba", "planner", "coder", "reviewer"])
        self.assertIn("T", data["generated"])
        self.assertEqual([r["issue"] for r in data["requests"]], [40, 12])
        first = data["requests"][1]
        self.assertEqual(list(first), ["target", "issue", "stages", "updated", "state"])
        self.assertEqual(list(first["stages"]), ["ba", "coder"])
        self.assertEqual(set(first["stages"]["ba"]), {"state", "run_url", "started", "updated"})

    # ---- B-DASH-011: main
    def test_b_dash_011_main_writes_the_file_and_prints_the_count_with_the_default_repository(self):
        """argv[1] is the output file; the line `N requests written to <file>` is printed; exit 0. Without
        GITHUB_REPOSITORY the repository is LuisiitoDev/agentic-forge."""
        canned = Canned(self)
        canned.answer("run-list", out=json.dumps([run("forge-ba-claude o/r#12")]))
        r, out, text = self.build_file(canned)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), f"1 requests written to {out}")
        self.assertEqual(canned.calls(), [f"run list --repo LuisiitoDev/agentic-forge --limit 300 --json {FIELDS}"])

    # ---- B-DASH-013: the triggers
    def test_b_dash_013_the_page_is_rebuilt_on_a_schedule_and_on_changes_under_site_or_the_dashboard(self):
        on = load_yaml(workflow("forge-dashboard.yml"))[True]
        self.assertEqual(on["schedule"], [{"cron": "*/15 * * * *"}])
        self.assertEqual(on["push"]["branches"], ["main"])
        self.assertEqual(on["push"]["paths"], ["site/**", ".github/forge/dashboard/**",
                                               ".github/workflows/forge-dashboard.yml"])
        self.assertIn("workflow_dispatch", on)

    # ---- B-DASH-014: the build job
    def test_b_dash_014_the_build_job_writes_runs_json_and_uploads_site_and_deploy_needs_it(self):
        """The build step runs build_status.py with GH_TOKEN from the workflow's token and the repository name; the
        whole site/ folder is the Pages artifact; the deploy job needs the build."""
        wf = load_yaml(workflow("forge-dashboard.yml"))["jobs"]
        build = wf["build"]["steps"]
        step = next(s for s in build if s.get("name") == "Build runs.json")
        self.assertEqual(step["env"], {"GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}",
                                       "GITHUB_REPOSITORY": "${{ github.repository }}"})
        self.assertEqual(step["run"], "python3 .github/forge/dashboard/build_status.py site/data/runs.json")
        upload = next(s for s in build if s.get("uses", "").startswith("actions/upload-pages-artifact"))
        self.assertEqual(upload["with"], {"path": "site"})
        self.assertEqual(wf["deploy"]["needs"], "build")

    # ---- B-DASH-017: action pinning
    def test_b_dash_017_the_dashboard_actions_are_pinned_by_tag_not_by_sha(self):
        """Observation: checkout@v4, configure-pages@v5, upload-pages-artifact@v3 and deploy-pages@v4 use tags, so a
        moved tag changes the code that runs. The engine's other workflows pin by SHA."""
        uses = [s["uses"] for j in load_yaml(workflow("forge-dashboard.yml"))["jobs"].values()
                for s in j["steps"] if "uses" in s]
        self.assertEqual(sorted(uses), ["actions/checkout@v4", "actions/configure-pages@v5",
                                        "actions/deploy-pages@v4", "actions/upload-pages-artifact@v3"])
        self.assertFalse([u for u in uses if re.search(r"@[0-9a-f]{40}$", u)])

    # ---- B-DASH-018: the listing's scope (checked on the command line in test_b_dash_001 / 011)
    def test_b_dash_018_the_listing_is_not_filtered_to_the_agent_workflows(self):
        """Observation: `gh run list` has no workflow, branch or event filter, so the 300 runs are shared with every
        other run of the repository. Checked on the command the script sends."""
        canned = Canned(self)
        canned.answer("run-list", out="[]")
        self.build_file(canned, extra={"GITHUB_REPOSITORY": "o/r"})
        self.assertEqual(len(canned.calls()), 1)
        self.assertNotIn("--workflow", canned.calls()[0])
        self.assertIn("--limit 300", canned.calls()[0])


if __name__ == "__main__":
    unittest.main()
