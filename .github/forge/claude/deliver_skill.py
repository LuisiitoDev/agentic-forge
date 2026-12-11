#!/usr/bin/env python3
"""Delivery job of the Skilltron (ADR-0050): validates its result and its proposal, and opens a draft pull request
in the engine repository. It never merges: a person's merge is the approval.

Env: ART          dir with result.md, changes.patch, names.txt (default: artifacts)
     REPO_DIR     checkout of the engine repository with push credentials (default: repo)
     REPOSITORY   the engine repository, owner/name
     TARGET       the repository the results came from
     GH_TOKEN     write token for the engine repository (contents and pull requests)
Writes what happened to $GITHUB_STEP_SUMMARY when set.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_skill  # noqa: E402
from guard import find_secrets, neutralize_result  # noqa: E402
from validate_changes import _BAD_MODE  # noqa: E402

HEADING = re.compile(r"## Skilltron result: (proposed|none|blocked)")
NAME_PATH = re.compile(r"\.github/forge/skills/_proposed/([a-z0-9]+(?:-[a-z0-9]+)*)/(SKILL\.md|evals/cases\.json)")
MAX_RESULT_BYTES = 60000
MAX_PATCH_BYTES = 64 * 1024
ENGINE_EMAIL = "forge-agent@users.noreply.github.com"


class Refused(Exception):
    """Nothing is published; the message says why."""


def log(msg: str) -> None:
    print(f"[deliver-skill] {msg}", file=sys.stderr)


def run(*cmd: str, cwd=None) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} {cmd[1] if len(cmd) > 1 else ''} failed: {r.stderr.strip()[:500]}")
    return r.stdout


def check_result(text: str, literals=()):
    """(status, cleaned result). Refused when it cannot be published at all."""
    first = text.split("\n", 1)[0]
    m = HEADING.fullmatch(first)
    if not m:
        raise Refused("The result does not start with '## Skilltron result: <proposed|none|blocked>'")
    if len(text.encode("utf-8")) > MAX_RESULT_BYTES:
        raise Refused("The result is too long")
    leaked = find_secrets(text, literals)
    if leaked:
        raise Refused("The result contains what looks like " + ", ".join(leaked))
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    status = re.search(r"^status:\s*([a-z-]+)", text, re.M)
    if not status or status.group(1) != m.group(1):
        raise Refused("The YAML status does not match the heading")
    return m.group(1), neutralize_result(text)


def check_changes(names, patch: bytes):
    """The proposal's name. Refused unless the agent wrote exactly one proposal's two files and nothing else."""
    names = [n for n in names if n]
    if not names:
        raise Refused("The result says proposed, but nothing was written")
    found = [NAME_PATH.fullmatch(n) for n in names]
    if not all(found):
        bad = [n for n, f in zip(names, found) if not f][:5]
        raise Refused("Changes outside one proposal's SKILL.md and evals/cases.json: " + ", ".join(bad))
    proposals = {f.group(1) for f in found}
    if len(proposals) != 1:
        raise Refused("More than one proposal: " + ", ".join(sorted(proposals)))
    if {f.group(2) for f in found} != {"SKILL.md", "evals/cases.json"}:
        raise Refused("A proposal needs both SKILL.md and evals/cases.json")
    if len(patch) > MAX_PATCH_BYTES:
        raise Refused("The change is too large")
    text = patch.decode("utf-8", "replace")
    if _BAD_MODE.search(text) or "\ndeleted file mode" in text or "GIT binary patch" in text:
        raise Refused("The change deletes a file, or adds a link, a submodule or a binary file")
    return proposals.pop()


def stage(repo: str, name: str, patch_path: str) -> dict:
    """Applies the proposal on a fresh branch, validates it, moves it into place and enables it in the index.
    Returns its frontmatter fields."""
    skills = f"{repo}/.github/forge/skills"
    proposed = f"{skills}/_proposed/{name}"
    run("git", "apply", "--index", "--whitespace=nowarn", "-p2", os.path.abspath(patch_path), cwd=repo)
    # names.txt was checked, but the patch is applied whole: what it staged must be the same two files.
    staged = subprocess.run(["git", "diff", "--cached", "--name-only", "-z"], cwd=repo, check=True,
                            capture_output=True).stdout.decode("utf-8", "surrogateescape").split("\0")
    expected = {f".github/forge/skills/_proposed/{name}/SKILL.md",
                f".github/forge/skills/_proposed/{name}/evals/cases.json"}
    if {n for n in staged if n} != expected:
        raise Refused("The change touches files other than the proposal's SKILL.md and evals/cases.json")
    reasons = validate_skill.validate(proposed, skills)
    with open(f"{proposed}/SKILL.md", encoding="utf-8") as f:
        fields, _, _ = validate_skill.parse_frontmatter(f.read())
    if not reasons and fields.get("origin") != "generated":
        reasons = ["origin must be generated"]
    if reasons:
        raise Refused("The proposal failed validation: " + "; ".join(reasons))
    if os.path.isdir(f"{skills}/{name}"):
        run("git", "rm", "-r", "-q", "--", f".github/forge/skills/{name}", cwd=repo)
    run("git", "mv", f".github/forge/skills/_proposed/{name}", f".github/forge/skills/{name}", cwd=repo)
    try:
        os.rmdir(f"{skills}/_proposed")     # left empty by the move
    except OSError:
        pass
    index_path = f"{skills}/index.json"
    try:
        with open(index_path, encoding="utf-8") as f:
            index = json.load(f)
    except (OSError, ValueError):
        index = {}
    if not isinstance(index, dict) or not isinstance(index.get("skills"), dict):
        index = {"skills": {}}
    index["skills"][name] = {"enabled": True}
    index["skills"] = dict(sorted(index["skills"].items()))
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2)
        f.write("\n")
    run("git", "add", "--", ".github/forge/skills/index.json", cwd=repo)
    reasons = validate_skill.validate(f"{skills}/{name}")
    if reasons:
        raise Refused("The skill failed validation in place: " + "; ".join(reasons))
    return fields


def pr_body(result: str, target: str, fields: dict) -> str:
    return (f"Skill `{fields['name']}` version {fields['version']}, proposed by the Skilltron from the engine's results "
            f"in `{target}` (source runs: {fields.get('source_runs', 'not given')}).\n\n"
            "Merging this pull request is the approval: the skill is offered to the agents it names from their next "
            "run. Close it to reject it. To turn the skill off later, set `enabled` to false in the index, or set the "
            "repository variable `FORGE_SKILLS` to `off` for all skills.\n\n---\n\n" + result)


def deliver(env) -> str:
    art, repo = env.get("ART", "artifacts"), env.get("REPO_DIR", "repo")
    repository, target = env["REPOSITORY"], env["TARGET"]
    for value in (repository, target):
        if not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", value):
            raise Refused("bad inputs")
    with open(f"{art}/result.md", encoding="utf-8") as f:
        status, result = check_result(f.read(), [env.get("GH_TOKEN", "")])
    if status != "proposed":
        return f"The Skilltron proposed nothing ({status}).\n\n{result}"
    with open(f"{art}/names.txt", encoding="utf-8", errors="surrogateescape") as f:
        names = f.read().split("\n")
    with open(f"{art}/changes.patch", "rb") as f:
        patch = f.read()
    name = check_changes(names, patch)
    if find_secrets(patch.decode("utf-8", "replace"), [env.get("GH_TOKEN", "")]):
        raise Refused("The proposal contains what looks like a credential")
    branch = f"forge/skill/{name}"
    default = run("gh", "repo", "view", repository, "--json", "defaultBranchRef",
                  "--jq", ".defaultBranchRef.name").strip()
    if run("git", "ls-remote", "--heads", "origin", branch, cwd=repo).strip():
        raise Refused(f"A proposal for {name} is already waiting on branch {branch}")
    run("git", "fetch", "-q", "origin", default, cwd=repo)
    run("git", "checkout", "-q", "-B", branch, f"origin/{default}", cwd=repo)
    fields = stage(repo, name, f"{art}/changes.patch")
    run("git", "-c", "user.name=forge-agent", "-c", f"user.email={ENGINE_EMAIL}", "commit", "-q", "-m",
        f"[forge] skill: {name} version {fields['version']}", cwd=repo)
    run("git", "push", "-q", "origin", f"HEAD:refs/heads/{branch}", cwd=repo)
    body_path = os.path.abspath(f"{art}/pr-body.md")
    with open(body_path, "w", encoding="utf-8") as f:
        f.write(pr_body(result, target, fields))
    url = run("gh", "pr", "create", "--repo", repository, "--draft", "--base", default, "--head", branch,
              "--title", f"[forge] skill: {name} version {fields['version']}", "--body-file", body_path).strip()
    return f"The Skilltron proposed `{name}` version {fields['version']}: {url}\n"


def main() -> int:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    try:
        text, code = deliver(os.environ), 0
    except Refused as e:
        text, code = f"Nothing was published: {e}\n", 1
        print(f"::error::{e}")
    except (RuntimeError, KeyError, OSError) as e:
        text, code = f"The delivery failed: {e}\n", 1
        print(f"::error::{e}")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text)
    log(text.split("\n", 1)[0])
    return code


if __name__ == "__main__":
    sys.exit(main())
