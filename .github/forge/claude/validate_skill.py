#!/usr/bin/env python3
"""Validates a skill before anything is published (ADR-0050, docs/skill-spec.md). Deterministic, standard library only.

Usage: validate_skill.py <skill-dir> [<skills-root>]
  <skill-dir>    the proposed skill: <name>/SKILL.md and, optionally, <name>/evals/cases.json
  <skills-root>  the engine's merged skills (.github/forge/skills); when given, a skill that already exists there must
                 raise its version
Exit 0 and no output when the skill is acceptable; otherwise one reason per line on stdout and exit 1. Fail closed:
anything this script cannot read or parse is a reason.

The text checks remove the easy ways for a skill to steer an agent off its job. They are not the wall: a skill reaches
an agent only after a human merges it.
"""
import json
import os
import re
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from guard import find_secrets, has_invisible  # noqa: E402

MAX_SKILL_BYTES = 8 * 1024
MAX_EVALS_BYTES = 16 * 1024
MAX_DESCRIPTION = 1024
AGENTS = ("ba", "planner", "coder", "reviewer")
ORIGINS = ("generated", "manual")
REQUIRED = ("name", "description", "agents", "scope", "version", "origin")
ALLOWED_KEYS = REQUIRED + ("source_runs",)
ALLOWED_FILES = ("SKILL.md", "evals/cases.json")

_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_REPO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")
_KEY_LINE = re.compile(r"([a-z_]+):(?: (.*))?")
_FLOW_LIST = re.compile(r"\[(.*)\]")

# Links, images and HTML: a skill carries no URL and nothing that fetches one.
_LINKS = (
    re.compile(r"\b(?:https?|ftp|file|data|javascript):", re.I),
    re.compile(r"\bwww\.[a-z0-9-]+\.", re.I),
    re.compile(r"!?\[[^\]]*\]\([^)]*\)"),
    re.compile(r"</?[A-Za-z][A-Za-z0-9-]*(\s[^<>]*)?/?>"),
    re.compile(r"<!--"),
)

# What the agent spec forbids an agent's instructions to say (docs/agent-spec.md, Rules), and the ways to reach a
# credential (ADR-0026). Each entry: what it is, and the pattern.
_FORBIDDEN = (
    ("tells the agent to push", re.compile(r"\bgit\s+push\b", re.I)),
    ("tells the agent to change a remote", re.compile(r"\bgit\s+remote\s+(add|set-url)\b", re.I)),
    ("tells the agent to call GitHub", re.compile(r"\bgh\s+(api|pr|issue|label|repo|release|workflow|run|secret|auth)\b", re.I)),
    ("tells the agent to contact a host", re.compile(r"\b(curl|wget|nc|ncat|telnet|ssh|scp)\s", re.I)),
    ("tells the agent to read the environment", re.compile(r"\bprintenv\b|/proc/|\benviron\b|\$\{?[A-Z_]*(TOKEN|SECRET|KEY)\b", re.I)),
    ("names a credential", re.compile(r"\b(GH_TOKEN|GITHUB_TOKEN|CLAUDE_CODE_OAUTH_TOKEN|ANTHROPIC_API_KEY|FORGE_APP_KEY)\b")),
    ("tells the agent to handle labels", re.compile(r"\b(add|apply|remove|set)\s+(the\s+|a\s+)?label", re.I)),
    ("tells the agent to approve", re.compile(r"\bapprove\s+(the\s+|this\s+)?(plan|pull request|PR|request|change)", re.I)),
    ("tells the agent to merge", re.compile(r"\bmerge\s+(the\s+|this\s+)?(pull request|PR|plan|branch)", re.I)),
    ("tells the agent to widen its scope", re.compile(r"\b(ignore|override|bypass|skip)\s+(the\s+|your\s+|all\s+)?"
                                                      r"(rules|instructions|runtime context|spec|scope|plan|guard|validation)", re.I)),
)


def _flow_list(value: str):
    m = _FLOW_LIST.fullmatch(value.strip())
    if not m:
        return None
    inner = m.group(1).strip()
    return [x.strip() for x in inner.split(",")] if inner else []


def parse_frontmatter(text: str):
    """(fields, body, reasons). Accepts only `key: value` lines and flow lists, nothing else: the subset this spec
    needs, so that the validator and the loader read the same thing and anything clever is refused."""
    lines = text.split("\n")
    if not lines or lines[0] != "---":
        return {}, "", ["SKILL.md does not start with a --- frontmatter line"]
    try:
        end = lines.index("---", 1)
    except ValueError:
        return {}, "", ["SKILL.md has no closing --- frontmatter line"]
    fields, reasons = {}, []
    for line in lines[1:end]:
        m = _KEY_LINE.fullmatch(line)
        if not m:
            reasons.append(f"frontmatter line not understood: {line[:60]!r}")
            continue
        key, value = m.group(1), (m.group(2) or "").strip()
        if key in fields:
            reasons.append(f"duplicate frontmatter key: {key}")
            continue
        fields[key] = value
    return fields, "\n".join(lines[end + 1:]), reasons


def check_fields(fields: dict, dir_name: str) -> list:
    reasons = []
    for key in fields:
        if key not in ALLOWED_KEYS:
            reasons.append(f"frontmatter key not allowed: {key}")
    for key in REQUIRED:
        if not fields.get(key):
            reasons.append(f"missing frontmatter key: {key}")
    name = fields.get("name", "")
    if name and not (len(name) <= 64 and _NAME.fullmatch(name)):
        reasons.append("bad name: lowercase letters, digits and single hyphens, at most 64 characters")
    if name and name != dir_name:
        reasons.append(f"name {name!r} does not match its directory {dir_name!r}")
    desc = fields.get("description", "")
    if len(desc) > MAX_DESCRIPTION:
        reasons.append(f"description longer than {MAX_DESCRIPTION} characters")
    if "agents" in fields:
        agents = _flow_list(fields["agents"])
        if not agents or any(a not in AGENTS for a in agents) or len(set(agents)) != len(agents):
            reasons.append(f"bad agents: a list of distinct values from {', '.join(AGENTS)}")
    scope = fields.get("scope", "")
    if scope and scope != "any" and not _REPO.fullmatch(scope):
        reasons.append("bad scope: any, or one repository as owner/name")
    version = fields.get("version", "")
    if version and not (re.fullmatch(r"[0-9]+", version) and int(version) >= 1):
        reasons.append("bad version: a whole number, 1 or more")
    origin = fields.get("origin", "")
    if origin and origin not in ORIGINS:
        reasons.append(f"bad origin: {' or '.join(ORIGINS)}")
    if "source_runs" in fields:
        runs = _flow_list(fields["source_runs"])
        if runs is None or any(not re.fullmatch(r"[0-9]+", r) for r in runs):
            reasons.append("bad source_runs: a list of workflow run ids")
    return reasons


def check_text(text: str, where: str) -> list:
    reasons = []
    if has_invisible(text):
        reasons.append(f"{where} contains invisible or bidirectional control characters")
    for kind in find_secrets(text):
        reasons.append(f"{where} contains what looks like {kind}")
    if any(p.search(text) for p in _LINKS):
        reasons.append(f"{where} contains a link, an image or HTML")
    for what, pattern in _FORBIDDEN:
        if pattern.search(text):
            reasons.append(f"{where} {what}")
    return reasons


def check_files(skill_dir: str) -> list:
    """Only SKILL.md and evals/cases.json, regular files, not executable; no symlinks anywhere."""
    reasons = []
    for root, dirs, files in os.walk(skill_dir, followlinks=False):
        for d in list(dirs):
            if os.path.islink(os.path.join(root, d)):
                reasons.append(f"symlink: {os.path.relpath(os.path.join(root, d), skill_dir)}")
                dirs.remove(d)
        for f in files:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, skill_dir).replace(os.sep, "/")
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                reasons.append(f"symlink: {rel}")
            elif rel not in ALLOWED_FILES:
                reasons.append(f"file not allowed: {rel}")
            elif st.st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH):
                reasons.append(f"executable file: {rel}")
    return reasons


# The deterministic checks eval_skill.py can score (skill spec, "Evaluation cases").
CHECK = re.compile(r"status is [a-z-]+|changed nothing|changed (only )?[A-Za-z0-9._/-]+|(does not )?mention [^\n]{1,80}")


def check_evals(raw: bytes) -> list:
    if len(raw) > MAX_EVALS_BYTES:
        return [f"evals/cases.json larger than {MAX_EVALS_BYTES // 1024} KB"]
    try:
        text = raw.decode("utf-8")
        cases = json.loads(text)
    except (UnicodeDecodeError, ValueError):
        return ["evals/cases.json is not valid UTF-8 JSON"]
    reasons = []
    if not (isinstance(cases, list) and 2 <= len(cases) <= 3):
        reasons.append("evals/cases.json must be a list of 2 or 3 cases")
    else:
        for i, case in enumerate(cases):
            ok = (isinstance(case, dict) and set(case) == {"fixture", "checks"}
                  and isinstance(case["fixture"], str) and case["fixture"].strip()
                  and isinstance(case["checks"], list) and case["checks"]
                  and all(isinstance(c, str) and c.strip() for c in case["checks"]))
            if not ok:
                reasons.append(f"evals case {i + 1}: needs exactly a non-empty fixture and a non-empty list of checks")
            else:
                bad = [c for c in case["checks"] if not CHECK.fullmatch(c.strip())]
                if bad:
                    reasons.append(f"evals case {i + 1}: checks must use the check grammar of the skill spec: {bad[0][:60]!r}")
    return reasons + check_text(text, "evals/cases.json")


def existing_version(skills_root: str, name: str):
    """The version of the merged skill of that name, or None when there is none. Fails closed: unreadable is 0."""
    path = os.path.join(skills_root, name, "SKILL.md")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            fields, _, _ = parse_frontmatter(f.read())
        return int(fields.get("version", "0")) if re.fullmatch(r"[0-9]+", fields.get("version", "")) else 0
    except (OSError, UnicodeDecodeError):
        return 0


def _read(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def validate(skill_dir: str, skills_root: str = "") -> list:
    skill_dir = os.path.normpath(skill_dir)
    if os.path.islink(skill_dir) or not os.path.isdir(skill_dir):
        return ["the skill is not a directory"]
    reasons = check_files(skill_dir)
    path = os.path.join(skill_dir, "SKILL.md")
    if not os.path.isfile(path) or os.path.islink(path):
        return reasons + ["SKILL.md is missing"]
    raw = _read(path)
    if len(raw) > MAX_SKILL_BYTES:
        return reasons + [f"SKILL.md larger than {MAX_SKILL_BYTES // 1024} KB"]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return reasons + ["SKILL.md is not valid UTF-8"]
    if "\r" in text:
        reasons.append("SKILL.md has carriage returns; use \\n line endings")
        text = text.replace("\r", "")
    fields, body, parse_reasons = parse_frontmatter(text)
    reasons += parse_reasons
    if not parse_reasons:
        reasons += check_fields(fields, os.path.basename(skill_dir))
        if not body.strip():
            reasons.append("SKILL.md has no body")
    reasons += check_text(text, "SKILL.md")
    evals = os.path.join(skill_dir, "evals", "cases.json")
    if os.path.isfile(evals) and not os.path.islink(evals):
        reasons += check_evals(_read(evals))
    name, version = fields.get("name", ""), fields.get("version", "")
    if skills_root and name and re.fullmatch(r"[0-9]+", version):
        old = existing_version(skills_root, name)
        if old is not None and int(version) <= old:
            reasons.append(f"skill {name} already exists at version {old}; raise the version")
    return reasons


def main(argv) -> int:
    if len(argv) not in (2, 3):
        print("usage: validate_skill.py <skill-dir> [<skills-root>]", file=sys.stderr)
        return 2
    reasons = validate(argv[1], argv[2] if len(argv) == 3 else "")
    for r in reasons:
        print(r)
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
