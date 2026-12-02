#!/usr/bin/env python3
"""Delivery job of a Claude agent: validates the result and the changes, publishes them, posts the result.

The agent never writes to GitHub; this is the only place that does, with a token scoped to the target.

Env: AGENT TARGET ISSUE THREAD PR REF   what to deliver and where
     GH_TOKEN                           write token, also used by the git checkout in target/
     FORGE_BOT_LOGIN                    the App's bot: only its Planner result is the approved plan (Coder)
     ART                                dir with result.md, changes.patch, names.txt (default: artifacts)
Run from the workspace: target/ is the checkout of the target (with credentials), ART is relative to it.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from guard import find_secrets, neutralize_result, risky_files  # noqa: E402
from result_block import ResultRejected, canonical_comment, has_json_fence  # noqa: E402
from validate_changes import validate  # noqa: E402

# The engine's Python reader of the agents' YAML; orchestrate.cs reads it the same way (ADR-0034), so the scope
# here is read exactly as the approval read it.
_spec = importlib.util.spec_from_file_location(
    "agent_yaml", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "agent_yaml.py"))
_yaml = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_yaml)

TITLES = {"ba": "BA", "planner": "Planner", "coder": "Coder", "reviewer": "Reviewer"}
WRITERS = ("planner", "coder")
MAX_RESULT_BYTES = 60000
ENGINE_EMAIL = "forge-agent@users.noreply.github.com"   # the identity publish() commits as
_PLAN_COMMIT_LINE = re.compile(r"^Plan commit: ([0-9a-f]{40})$")


class Refused(Exception):
    """A condition under which nothing may be published; the message is shown as the job's error."""


def log(msg: str) -> None:
    print(f"[deliver] {msg}", file=sys.stderr)


def run(*cmd: str, input_text: str = None, check: bool = True) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, input=input_text)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])} failed ({r.returncode}): {r.stderr.strip()}")
    return r.stdout


def git(*args: str) -> str:
    return run("git", "-C", "target", *args)


def yaml_status(result: str) -> str:
    """`status:` of the first ```yaml fence of the result. The result is untrusted text: lines end at "\n" only, as
    agent_yaml.py and orchestrate.cs read them (ME-72). str.splitlines() also splits on \v, \f, \x1c-\x1e, \x85,
    U+2028, U+2029 and a lone \r, so a separator could make this reader see another status than the others."""
    inside = False
    for line in result.split("\n"):
        if not inside:
            inside = line.startswith("```yaml")
            continue
        if line.startswith("```"):
            return ""
        m = re.match(r"status:\s*(.*)$", line)
        if m:
            return re.sub(r"\s+#.*$", "", m.group(1)).strip().strip('"')
    return ""


def comments_of(target: str, number: str) -> list:
    out = run("gh", "api", f"repos/{target}/issues/{number}/comments", "--paginate", "--jq", ".[]")
    dec, i, items = json.JSONDecoder(), 0, []
    while True:
        while i < len(out) and out[i].isspace():
            i += 1
        if i >= len(out):
            return items
        obj, i = dec.raw_decode(out, i)
        items.append(obj)


def latest_plan(target: str, issue: str, pr: str, bot: str):
    """The comment body of the latest Planner result the engine's bot posted (the plan a human approved), or None."""
    if not bot:
        return None
    found = [c for n in (issue, pr) if n for c in comments_of(target, n)
             if (c.get("user") or {}).get("login") == bot and (c.get("body") or "").startswith("## Planner result:")]
    if not found:
        return None
    found.sort(key=lambda c: c.get("created_at", ""))
    return found[-1]["body"]


def plan_paths(target: str, issue: str, pr: str, bot: str) -> str:
    """The Coder's scope (ADR-0030): the `paths` of the latest Planner result the engine's bot posted, which is the
    plan a human approved. A newline list; empty when there is no such result or its list cannot be read, so the
    Coder may change nothing."""
    body = latest_plan(target, issue, pr, bot)
    if body is None:
        return ""
    paths = _yaml.yaml_list(_yaml.yaml_block(body), "paths")
    return "\n".join(paths or [])


def has_plan_commit_line(text: str) -> bool:
    """True when any line of an agent's text looks like the engine's `Plan commit:` line (ADR-0047 decision 7)."""
    # Deliberately the STRICTER of two cuts: the lines on "\n" (how every other reader sees the text) AND the lines
    # str.splitlines() makes (\v, \f, \x1c-\x1e, \x85, U+2028, U+2029, a lone \r). A refusal must not be dodged by
    # a separator, so a `Plan commit:` line at the start of either kind of line is refused; a false positive only
    # makes delivery fail closed.
    lines = text.split("\n") + text.splitlines()
    return any(re.match(r"\s*plan\s+commit\s*:", line, re.I) for line in lines)


def plan_commit_of(body: str):
    """The commit named by the line directly under the heading of an engine-posted Planner result, or None."""
    lines = body.split("\n", 2)
    m = _PLAN_COMMIT_LINE.match(lines[1]) if len(lines) > 1 else None
    return m.group(1) if m else None


def git_ok(*args: str) -> bool:
    return subprocess.run(["git", "-C", "target", *args], capture_output=True).returncode == 0


def plan_binding_reasons(target: str, issue: str, pr: str, ref: str, bot: str) -> list:
    """ADR-0047 decision 7: the Coder's patch applies only on the plan a human approved. The head of the plan branch
    must be the plan commit named in the approved Planner result, or descend from it by commits this engine made
    (earlier Coder passes). A commit by anyone else after the approval means the approved plan may no longer be the plan
    on the branch. Author and committer emails can be forged by someone who can push, so this narrows the gap and does
    not close it; the approval and review gates close it in the layered use case. A Planner result without the line
    (posted before this check existed) is read as before."""
    body = latest_plan(target, issue, pr, bot)
    if body is None or not ref:
        return []
    plan = plan_commit_of(body)
    if plan is None:
        log("the approved plan names no plan commit (posted before this check): not checked")
        return []
    git("fetch", "-q", "origin", ref)
    head = git("rev-parse", f"origin/{ref}").strip()
    if head == plan:
        return []
    if not git_ok("merge-base", "--is-ancestor", plan, head):
        return [f"the plan branch no longer contains the approved plan commit {plan[:12]}"]
    others = sorted({e for e in git("log", "--format=%ae%n%ce", f"{plan}..{head}").split() if e != ENGINE_EMAIL})
    if others:
        return [f"the plan branch has commits after the approved plan commit {plan[:12]} that the engine did not make"]
    return []


def rejected_result(title: str, agent: str, reasons) -> str:
    bullets = "\n".join(f"- {r}" for r in reasons)
    return (f"## {title} result: blocked\n\n```yaml\nstatus: blocked\n```\n\n"
            f"The engine did not publish the changes of the {agent} agent:\n\n{bullets}\n")


def publish(agent, target, issue, pr, ref, default, patch, art):
    """Applies the patch and pushes it. Returns the head commit of the plan branch for a Planner, else None."""
    git("config", "user.name", "forge-agent")
    git("config", "user.email", "forge-agent@users.noreply.github.com")
    msg = f"[forge] {agent} changes for #{issue}"
    patch_abs = os.path.abspath(patch)
    if agent == "planner" and not pr:
        branch = f"forge/issue-{issue}"
        existing = run("gh", "pr", "list", "--repo", target, "--head", branch, "--state", "open",
                       "--json", "number", "--jq", ".[0].number // empty").strip()
        if existing:
            log(f"plan pull request #{existing} already exists: updating its branch (idempotent rerun)")
            git("fetch", "-q", "origin", branch)
            git("checkout", "-q", "-B", branch, f"origin/{branch}")
            # A first-pass planner ran on the default branch, so its patch creates the plan folder from nothing. The
            # new plan replaces the old one: clear the folder (the only one it may touch) before applying.
            git("rm", "-r", "-q", "--ignore-unmatch", "--", f".forge/requests/{issue}")
        else:
            git("checkout", "-q", "-B", branch, f"origin/{default}")
        git("apply", "--index", "--whitespace=nowarn", "-p2", patch_abs)
        git("commit", "-q", "-m", msg)
        git("push", "-q", "origin", f"HEAD:refs/heads/{branch}")
        if not existing:
            title = run("gh", "issue", "view", issue, "--repo", target, "--json", "title", "--jq", ".title")
            title = re.sub(r"[\r\n]", "", title)[:200]
            run("gh", "pr", "create", "--repo", target, "--draft", "--base", default, "--head", branch,
                "--title", f"[forge] {title}", "--body", f"Plan for #{issue}, prepared by the Forge planner. Closes #{issue}")
        return git("rev-parse", "HEAD").strip()
    if not pr:
        raise Refused(f"A pull request is required to publish {agent} changes")
    info = json.loads(run("gh", "pr", "view", pr, "--repo", target,
                          "--json", "headRefName,title,state,isCrossRepository"))
    if info.get("headRefName") != ref:
        raise Refused(f"The pull request head is not {ref}")
    if info.get("state") != "OPEN":
        raise Refused("The pull request is not open")
    if info.get("isCrossRepository") is not False:
        raise Refused("The pull request comes from a fork")
    if not str(info.get("title", "")).startswith("[forge] "):
        raise Refused("The pull request title does not start with [forge]")
    git("fetch", "-q", "origin", ref)
    git("checkout", "-q", "-B", ref, f"origin/{ref}")
    git("apply", "--index", "--whitespace=nowarn", "-p2", patch_abs)
    git("commit", "-q", "-m", msg)
    git("push", "-q", "origin", f"HEAD:refs/heads/{ref}")


def deliver(env) -> None:
    agent, target = env["AGENT"], env["TARGET"]
    issue, thread = env["ISSUE"], env["THREAD"]
    pr, ref = env.get("PR", ""), env.get("REF", "")
    art = env.get("ART", "artifacts")
    if agent not in TITLES:
        raise Refused("unknown agent")
    if not (re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", target) and re.fullmatch(r"[0-9]+", issue)
            and re.fullmatch(r"[0-9]+", thread)) or (pr and not re.fullmatch(r"[0-9]+", pr)):
        raise Refused("bad inputs")
    title = TITLES[agent]
    result_path = f"{art}/result.md"
    with open(result_path, encoding="utf-8") as f:
        result = f.read()
    if not re.fullmatch(rf"## {title} result: [a-z-]+", result.split("\n", 1)[0]):
        raise Refused(f"The result does not start with '## {title} result: <status>'")
    if len(result.encode("utf-8")) > MAX_RESULT_BYTES:
        raise Refused("The result is too long")
    result = re.sub(r"<!--.*?-->", "", result, flags=re.S)  # HTML comments are removed when published
    literals = [env.get("GH_TOKEN", "")]
    leaked = find_secrets(result, literals)
    if leaked:
        # Nothing the agent produced is published, not even its text: the result itself carries the credential.
        log("the result contains a credential: not published")
        result = rejected_result(title, agent, [f"the result contained what looks like {k}" for k in leaked])
        patch_allowed = False
    else:
        patch_allowed = True
    if not leaked and has_plan_commit_line(result):
        # Only the engine writes this line, under the heading, after its own push (ADR-0047 decision 7).
        log("the result contains a 'Plan commit:' line")
        result = neutralize_result(rejected_result(title, agent, ["the result contains a 'Plan commit:' line, which only the engine writes"]))
        patch_allowed = False
    elif not leaked and has_json_fence(result):
        # The JSON protocol (ADR-0047): the block is validated and the comment rebuilt by the engine. Without a json
        # fence the legacy YAML passthrough below stays as it was (agents still write YAML until the specs change).
        try:
            result = canonical_comment(result, agent, neutralize_result)
        except ResultRejected as e:
            log("the json result block was refused")
            result = neutralize_result(rejected_result(title, agent, e.reasons))
            patch_allowed = False
    else:
        result = neutralize_result(result)
    status = yaml_status(result)
    log(f"{agent} status: {status or 'unknown'}")

    patch = f"{art}/changes.patch"
    has_patch = os.path.exists(patch) and os.path.getsize(patch) > 0
    default = None
    if agent in WRITERS and has_patch and status != "blocked" and patch_allowed:
        default = run("gh", "repo", "view", target, "--json", "defaultBranchRef",
                      "--jq", ".defaultBranchRef.name").strip()
        allowed = plan_paths(target, issue, pr, env.get("FORGE_BOT_LOGIN", "")) if agent == "coder" else ""
        with open(f"{art}/names.txt", encoding="utf-8", errors="surrogateescape") as f:
            names = f.read().split("\n")
        with open(patch, "rb") as f:
            patch_bytes = f.read()
        reasons = validate(agent, issue, names, allowed, patch_bytes, literals)
        if not reasons and agent == "coder":
            reasons = plan_binding_reasons(target, issue, pr, ref, env.get("FORGE_BOT_LOGIN", ""))
        if reasons:
            log("changes rejected")
            result = rejected_result(title, agent, reasons)
        else:
            head = publish(agent, target, issue, pr, ref, default, patch, art)
            if head:
                first, _, rest = result.partition("\n")
                result = f"{first}\nPlan commit: {head}\n{rest}"
            risky = risky_files(names)
            if risky:
                listing = "\n".join(f"- `{p}`" for p in risky[:30])
                result += ("\n### Files to review closely\n\nThese files change dependencies, builds, CI or scripts, "
                           f"so a change here can run code. Read them before approving:\n\n{listing}\n")
    with open(result_path, "w", encoding="utf-8") as f:
        f.write(result)
    run("gh", "issue", "comment", thread, "--repo", target, "--body-file", result_path)


def main() -> int:
    try:
        deliver(os.environ)
    except Refused as e:
        print(f"::error::{e}")
        return 1
    except (RuntimeError, KeyError, OSError) as e:
        print(f"::error::{e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
