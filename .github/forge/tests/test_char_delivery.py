#!/usr/bin/env python3
"""Characterisation of the delivery job, the change validator and the guard (claude/deliver.py, validate_changes.py,
guard.py at 470a3f9), SPEC-005, register rows B-DLV-*, B-VAL-* and B-GRD-*.

The functions are called from the reference modules; `deliver.py` is also run as a process (its exit code and what it
posts) with a canned gh that answers the `gh issue comment` call.
"""
import contextlib
import io
import os
import subprocess
import sys
import unittest

from harness import FakeHub
from test_char_snapshot import Canned, env_for, load_module, script

D = load_module("claude/deliver.py")
V = load_module("claude/validate_changes.py")
G = load_module("claude/guard.py")
ANTHROPIC_KEY = "sk-ant-" + "A" * 24
BA_OK = "## BA result: complete\n\n```yaml\nstatus: complete\n```\n\n### Summary\n"


def patch(*lines: str) -> bytes:
    return ("--- a/src/a.cs\n+++ b/src/a.cs\n@@ -1 +1 @@\n" + "\n".join(lines) + "\n").encode("utf-8")


class DeliveryRows(FakeHub):
    def deliver_process(self, canned: Canned, result_text=None, raw=None, **env):
        """Runs deliver.py for a BA result (no patch) with the given result file. Returns the process."""
        art = os.path.join(self.dir, "artifacts")
        os.makedirs(art, exist_ok=True)
        if raw is not None:
            with open(os.path.join(art, "result.md"), "wb") as f:
                f.write(raw)
        elif result_text is not None:
            with open(os.path.join(art, "result.md"), "w", encoding="utf-8") as f:
                f.write(result_text)
        base = dict(AGENT="ba", TARGET="o/r", ISSUE="12", THREAD="12", ART=art, GH_TOKEN="gh-token-value")
        base.update(env)
        r = subprocess.run([sys.executable, script("claude/deliver.py")], env=canned.env(**base),
                           capture_output=True, text=True)
        return r

    # ---- B-DLV-001: log
    def test_b_dlv_001_log_writes_the_deliver_prefix_to_stderr(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()) as out:
            D.log("changes rejected")
        self.assertEqual(err.getvalue(), "[deliver] changes rejected\n")
        self.assertEqual(out.getvalue(), "")

    # ---- B-DLV-002: run
    def test_b_dlv_002_run_returns_stdout_or_raises_with_the_first_three_words_and_the_error(self):
        """With check (the default) a non-zero exit raises RuntimeError: the first three command words, the return
        code and the stripped stderr. With check=False the stdout is returned whatever the exit code."""
        self.assertEqual(D.run("sh", "-c", "echo hi"), "hi\n")
        with self.assertRaises(RuntimeError) as cm:
            D.run("sh", "-c", "echo boom >&2; exit 3")
        self.assertEqual(str(cm.exception), "sh -c echo boom >&2; exit 3 failed (3): boom")
        self.assertEqual(D.run("sh", "-c", "echo x; exit 2", check=False), "x\n")

    # ---- B-DLV-004: status of a result
    def test_b_dlv_004_status_is_the_first_yaml_fence_status_with_comments_and_quotes_stripped(self):
        """The first ```yaml fence's `status:` line; a trailing comment and surrounding quotes removed. An absent status
        gives ''. A fence closed before any status gives ''. An unterminated fence still gives the status if it comes
        before the end of the text (the register's `missing closing fence returns empty` holds only without one)."""
        self.assertEqual(D.yaml_status("```yaml\nstatus: pass # c\n```"), "pass")
        self.assertEqual(D.yaml_status('```yaml\nstatus: "pass"\n```'), "pass")
        self.assertEqual(D.yaml_status("```yaml\ntasks: 1\n```"), "")
        self.assertEqual(D.yaml_status("status: pass\n```yaml\nstatus: x\n```"), "x")  # outside a fence: ignored
        self.assertEqual(D.yaml_status("```yaml\nno\n```\n```yaml\nstatus: x\n```"), "")
        self.assertEqual(D.yaml_status("```yaml\nstatus: pass"), "pass")
        self.assertEqual(D.yaml_status("```yaml\ntasks: 1"), "")

    # ---- B-DLV-018: the result artifact
    def test_b_dlv_018_a_missing_or_unreadable_result_is_an_error_with_no_comment(self):
        """A missing result.md: `::error::` with the OS message on stdout, exit 1, and no gh call (no comment).
        BUG? An invalid UTF-8 result is not an OSError, so it is not reported as `::error::`: the process ends with a
        traceback (UnicodeDecodeError), still exit 1 and still no comment."""
        canned = Canned(self)
        r = self.deliver_process(canned)
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::", r.stdout)
        self.assertIn("result.md", r.stdout)
        self.assertEqual(canned.calls(), [])
        canned = Canned(self)
        r = self.deliver_process(canned, raw=b"\xff\xfe## BA result: complete\n")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("::error::", r.stdout)
        self.assertIn("UnicodeDecodeError", r.stderr)
        self.assertEqual(canned.calls(), [])

    # ---- B-DLV-020: the result size
    def test_b_dlv_020_a_result_of_60000_bytes_is_posted_and_one_more_byte_is_refused(self):
        """The limit is 60,000 UTF-8 bytes, inclusive. At the limit the result is commented; above it `The result is too
        long` and nothing is posted."""
        head = BA_OK.encode("utf-8")
        at_limit = head + b"x" * (60000 - len(head))
        self.assertEqual(len(at_limit), 60000)
        canned = Canned(self)
        r = self.deliver_process(canned, raw=at_limit)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(any(c.startswith("issue comment 12") for c in canned.calls()))
        canned = Canned(self)
        r = self.deliver_process(canned, raw=at_limit + b"x")
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::The result is too long", r.stdout)
        self.assertEqual(canned.calls(), [])


class ValidatorRows(unittest.TestCase):
    # ---- B-VAL-002: added lines only
    def test_b_val_002_only_added_lines_are_scanned_and_the_plus_is_removed(self):
        """added_lines keeps lines starting with `+` (not the `+++` header) and drops that first `+`. Removed and context
        lines are not scanned.
        BUG? A line added with content that starts with `++` (a diff line `+++ ...`) is taken for a header and is
        not scanned: a credential in it is not reported."""
        text = ("--- a/f\n+++ b/f\n@@ -1,2 +1,2 @@\n-removed line\n+added line\n context line\n++plus-prefixed\n"
                f"+++ {ANTHROPIC_KEY}\n-{ANTHROPIC_KEY}")
        self.assertEqual(V.added_lines(text), "added line\n+plus-prefixed")
        self.assertEqual(V.validate("coder", "12", ["src/a.cs"], "src", patch(f"+{ANTHROPIC_KEY}")),
                         [f"the change adds what looks like an Anthropic key or token"])
        self.assertEqual(V.validate("coder", "12", ["src/a.cs"], "src", patch(f"+++ {ANTHROPIC_KEY}")), [])

    # ---- B-VAL-004: empty entries
    def test_b_val_004_empty_path_entries_are_ignored_and_do_not_count(self):
        """Empty entries are skipped before the count: 600 empty entries with 500 valid ones are acceptable; 501 valid
        ones give `too many changed files (501)`."""
        valid = [f".forge/requests/12/f{i}.md" for i in range(500)]
        self.assertEqual(V.validate("planner", "12", ["", ""] * 300 + valid), [])
        self.assertEqual(V.validate("planner", "12", [f".forge/requests/12/g{i}.md" for i in range(501)]),
                         ["too many changed files (501)"])

    # ---- B-VAL-006: .git segment
    def test_b_val_006_a_dot_git_segment_is_refused_and_the_other_checks_for_that_path_are_skipped(self):
        """A path with a `.git` segment gives `touches .git` only, not further reasons. `.gitignore` is not a `.git`
        segment, so it is judged on its own (outside the plan here)."""
        self.assertEqual(V.validate("coder", "12", [".git/config"], "src"), ["touches .git: .git/config"])
        self.assertEqual(V.validate("coder", "12", ["src/x/.git/y"], "src"), ["touches .git: src/x/.git/y"])
        self.assertEqual(V.validate("coder", "12", [".git/.github/x"], "src"), ["touches .git: .git/.github/x"])
        self.assertEqual(V.validate("coder", "12", [".gitignore"], "src"),
                         ["outside the paths the approved plan declares: .gitignore"])

    # ---- B-VAL-017: the command line
    def test_b_val_017_wrong_argument_count_is_usage_on_stderr_with_exit_2(self):
        """validate_changes.py needs exactly three arguments after the program name. Otherwise usage on stderr, exit 2.
        With four, the paths come on stdin: reasons on stdout and exit 1, or nothing and exit 0 (the patch file may be
        missing: then it is read as empty)."""
        script_path = script("claude/validate_changes.py")
        r = subprocess.run([sys.executable, script_path, "coder", "12"], capture_output=True, text=True,
                           env=env_for(""))
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn("usage: validate_changes.py <agent> <issue> <patch>", r.stderr)
        ok = subprocess.run([sys.executable, script_path, "coder", "12", "/nonexistent/patch"], input="src/a.cs\n",
                            capture_output=True, text=True, env=env_for("", ALLOWED="src"))
        self.assertEqual((ok.returncode, ok.stdout), (0, ""))
        bad = subprocess.run([sys.executable, script_path, "coder", "12", "/nonexistent/patch"], input="other/a.cs\n",
                             capture_output=True, text=True, env=env_for("", ALLOWED="src"))
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(bad.stdout, "outside the paths the approved plan declares: other/a.cs\n")


class GuardRows(unittest.TestCase):
    # ---- B-GRD-001: non-string passthrough
    def test_b_grd_001_a_non_string_comes_back_as_the_same_object(self):
        """clean_untrusted returns a non-string unchanged: the same object (identity), not a copy."""
        for value in (None, 5, 2.5, ["x"], {"k": "v"}):
            with self.subTest(value=value):
                self.assertIs(G.clean_untrusted(value), value)
        clean = G.clean_untrusted("a<!-- hidden -->b​c")
        self.assertEqual(clean, "abc")


if __name__ == "__main__":
    unittest.main()
