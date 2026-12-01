#!/usr/bin/env python3
"""Support for the characterisation tests of SPEC-005 (specs/005-characterisation-tests).

The characterisation tests pin what the Python engine does at commit 470a3f9, the behavioural source of truth
(Principle XII). The working tree differs from that commit (uncommitted edits, and the C# apps), so these tests do
not run the working-tree scripts: `reference_root()` extracts `.github/forge` and `.github/workflows` of 470a3f9 with
`git archive` into a temporary directory, once per run. Scripts run from there; workflow text is read from there.

Helpers here: `script()`, `workflow()`, `load_module()`, `env_for()`, `Canned` (a small `gh` that answers from files,
for the subcommands the harness's fake does not know), and `RefHub` (the fake `gh` of harness.py, aimed at the
reference orchestrator). This module also holds the sanity test of the snapshot.
"""
import atexit
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

from harness import BIN, FakeHub, ORCH_ENV, ROOT

REF = "470a3f9"
_root = None
_modules = {}


def reference_root() -> str:
    """The directory holding `.github/forge` and `.github/workflows` as they were at 470a3f9."""
    global _root
    if _root is None:
        p = subprocess.run(["git", "-C", ROOT, "archive", REF, ".github/forge", ".github/workflows"],
                           capture_output=True)
        if p.returncode != 0:
            raise RuntimeError(f"git archive {REF} failed: {p.stderr.decode(errors='replace')}")
        d = tempfile.mkdtemp(prefix=f"forge-{REF}-")
        atexit.register(shutil.rmtree, d, True)
        with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tar:
            tar.extractall(d)
        _root = d
    return _root


def script(name: str) -> str:
    """A script of the reference engine, by its path under .github/forge (for example `orchestrate.py`)."""
    return os.path.join(reference_root(), ".github", "forge", name)


def workflow(name: str) -> str:
    """A workflow of the reference, by file name (for example `forge-orchestrator.yml`)."""
    return os.path.join(reference_root(), ".github", "workflows", name)


def read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def load_yaml(path: str):
    import yaml
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_module(rel: str):
    """Imports a reference module (path under .github/forge) under a private name. Cached per run."""
    if rel not in _modules:
        name = "ref_" + rel.replace("/", "_").replace(".", "_")
        spec = importlib.util.spec_from_file_location(name, script(rel))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _modules[rel] = mod
    return _modules[rel]


def env_for(bin_dir: str, **extra) -> dict:
    """A minimal environment: only what the scripts need, so the caller's FORGE_*, GITHUB_* and P_* never leak in.
    `bin_dir` (may be empty) goes first on PATH, so a canned or fake `gh` there is the one that runs."""
    path = os.pathsep.join(x for x in (bin_dir, os.environ.get("PATH", "")) if x)
    e = {"PATH": path, "HOME": os.environ.get("HOME", ""), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
         "PYTHONIOENCODING": "utf-8"}
    e.update({k: str(v) for k, v in extra.items()})
    return e


SHIM = """#!{py}
# A canned gh for the characterisation tests: answers from files named after its first two arguments.
import os, sys
d = os.environ["SHIM_DIR"]
args = sys.argv[1:]
with open(os.path.join(d, "calls.log"), "a", encoding="utf-8") as f:
    f.write(" ".join(args) + "\\n")
key = "-".join(args[:2]).replace("/", "_")
rc_file = os.path.join(d, key + ".rc")
rc = int(open(rc_file).read()) if os.path.exists(rc_file) else 0
for suffix, stream in ((".out", sys.stdout), (".err", sys.stderr)):
    p = os.path.join(d, key + suffix)
    if os.path.exists(p):
        stream.write(open(p, encoding="utf-8").read())
sys.exit(rc)
"""


def _step(workflow_name: str, job: str, step_id: str = None, name: str = None) -> dict:
    steps = load_yaml(workflow(workflow_name))["jobs"][job]["steps"]
    found = [s for s in steps if (step_id and s.get("id") == step_id) or (name and s.get("name") == name)]
    if len(found) != 1:
        raise AssertionError(f"{workflow_name}:{job} has {len(found)} matching steps")
    return found[0]


def run_block(workflow_name: str, job: str, step_id: str = None, name: str = None) -> str:
    """The `run:` text of one step of a reference workflow."""
    return _step(workflow_name, job, step_id, name)["run"]


def run_bash(script_text: str, env: dict) -> tuple:
    """Runs a workflow `run:` block the way the runner does (bash -e) with `env`, and a GITHUB_OUTPUT file.
    Returns (exit code, stdout, stderr, outputs), where outputs are the `name=value` lines written to GITHUB_OUTPUT."""
    d = tempfile.mkdtemp(prefix="forge-run-")
    try:
        path = os.path.join(d, "step.sh")
        out = os.path.join(d, "github_output")
        with open(path, "w", encoding="utf-8") as f:
            f.write(script_text)
        with open(out, "w", encoding="utf-8"):
            pass
        r = subprocess.run(["bash", "-e", path], env=dict(env, GITHUB_OUTPUT=out, RUNNER_TEMP=d),
                           capture_output=True, text=True, cwd=d)
        with open(out, encoding="utf-8") as f:
            outputs = dict(line.split("=", 1) for line in f.read().splitlines() if "=" in line)
        return r.returncode, r.stdout, r.stderr, outputs
    finally:
        shutil.rmtree(d, True)


RESOLVE_VARS = ("EVENT_NAME", "P_TARGET", "P_ISSUE", "P_SENDER", "P_LABEL", "I_TARGET", "I_LABEL", "I_SENDER",
                "I_ISSUE", "I_AGENT", "I_SINCE", "I_STAGES", "I_WAITED", "ALLOWED")


def run_resolve(**values) -> tuple:
    """The `resolve` step of forge-orchestrator.yml at 470a3f9, with every event variable empty unless given."""
    env = env_for("", **dict({k: "" for k in RESOLVE_VARS}, **values))
    return run_bash(run_block("forge-orchestrator.yml", "resolve", step_id="r"), env)


def run_split(target: str) -> tuple:
    """The `Split the target` step of forge-preflight.yml at 470a3f9."""
    env = env_for("", TARGET=target)
    return run_bash(run_block("forge-preflight.yml", "check", name="Split the target"), env)


class Canned:
    """A `gh` on PATH. `answer(key, out, rc, err)` sets what `gh <first> <second>` prints and returns; every call is
    recorded in `calls()`. A key not answered prints nothing and exits 0."""

    def __init__(self, test: unittest.TestCase):
        self.dir = tempfile.mkdtemp(prefix="forge-canned-")
        test.addCleanup(shutil.rmtree, self.dir, True)
        self.bin = os.path.join(self.dir, "bin")
        os.makedirs(self.bin)
        self.state = os.path.join(self.dir, "state")
        os.makedirs(self.state)
        path = os.path.join(self.bin, "gh")
        with open(path, "w", encoding="utf-8") as f:
            f.write(SHIM.format(py=sys.executable))
        os.chmod(path, 0o755)

    def answer(self, key: str, out: str = "", rc: int = 0, err: str = ""):
        key = key.replace("/", "_")
        with open(os.path.join(self.state, key + ".out"), "w", encoding="utf-8") as f:
            f.write(out)
        with open(os.path.join(self.state, key + ".rc"), "w", encoding="utf-8") as f:
            f.write(str(rc))
        if err:
            with open(os.path.join(self.state, key + ".err"), "w", encoding="utf-8") as f:
                f.write(err)

    def calls(self) -> list:
        try:
            with open(os.path.join(self.state, "calls.log"), encoding="utf-8") as f:
                return f.read().splitlines()
        except OSError:
            return []

    def env(self, **extra) -> dict:
        return env_for(self.bin, SHIM_DIR=self.state, **extra)


class RefHub(FakeHub):
    """The fake gh of harness.py, aimed at the reference orchestrator. `orchestrate()` runs orchestrate.py from the
    reference snapshot on one scenario and keeps the exit code, stdout and stderr."""

    def orchestrate(self, labels="", comments=None, pulls=None, pr_comments=None, files=None, events=None,
                    setup=None, drop=(), **env):
        """`drop` names required variables to leave out of the environment (for the missing-variable rows)."""
        self.reset()
        self.write("labels.txt", "".join(f"{x}\n" for x in labels.split()))
        self.write("comments.json", comments or [])
        self.write("pulls.json", pulls or [])
        if pr_comments is not None:
            self.write("pr_comments.json", pr_comments)
        self.write("files.json", files or [])
        if events is not None:
            self.write("events.json", events)
        if setup:
            setup()
        fake_env = env_for(BIN, FAKE_DIR=self.dir, **dict(ORCH_ENV, **env))
        for k in drop:
            fake_env.pop(k, None)
        r = subprocess.run([sys.executable, script("orchestrate.py")], env=fake_env, capture_output=True, text=True)
        self.rc, self.stdout, self.stderr = r.returncode, r.stdout, r.stderr
        return r

    def gh_calls(self) -> list:
        return [c for c in self.read("calls.log").splitlines() if c]

    def unit_env(self, **extra) -> dict:
        """The environment of an Orchestrator built in this process: the fake gh first on PATH, the scenario in FAKE_DIR."""
        return env_for(BIN, FAKE_DIR=self.dir, **dict(ORCH_ENV, **extra))


class Sanity(unittest.TestCase):
    """The snapshot is the reference: its scripts are present and the marks of 470a3f9 are in them."""

    def test_snapshot_is_the_reference(self):
        self.assertIn("def yaml_block", open(script("orchestrate.py"), encoding="utf-8").read())
        self.assertIn("def decide", open(script("intake.py"), encoding="utf-8").read())
        self.assertFalse(os.path.exists(script("agent_yaml.py")))  # the reader is orchestrate.py:62-152 at 470a3f9
        self.assertTrue(os.path.isfile(workflow("forge-orchestrator.yml")))


if __name__ == "__main__":
    unittest.main()
