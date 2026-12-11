#!/usr/bin/env python3
"""Collects what the Skillsmith reads (ADR-0050), so the agent needs no GitHub token or network for it.

Usage: collect_history.py [out-dir]          (default: history)
Env:   TARGET (owner/name), ISSUES and PRS (space or comma separated numbers, either may be empty),
       FORGE_BOT_LOGIN, ENGINE_DIR (default: engine); GH_TOKEN is read by gh (read-only token).

Writes results.md (only the engine bot's `## <Agent> result:` comments, cleaned), runs.json (where each came from)
and skills.md (the merged skills). Text written by people is never collected.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_skill  # noqa: E402
from fetch_request import trusted_results  # noqa: E402
from guard import clean_tree  # noqa: E402

MAX_ITEMS = 20                  # issues and pull requests per run
MAX_RESULTS_BYTES = 200_000     # results.md, so the prompt stays bounded


def gh_json(*args: str):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:2])} failed: {r.stderr.strip()}")
    return json.loads(r.stdout)


def numbers(value: str):
    items = [v for v in re.split(r"[\s,]+", value or "") if v]
    if any(not re.fullmatch(r"[0-9]+", v) for v in items):
        raise ValueError("ISSUES and PRS must be numbers")
    return list(dict.fromkeys(items))


def skills_index(engine: str) -> str:
    """The merged, enabled skills that still pass validation, one line each."""
    skills = f"{engine}/.github/forge/skills"
    try:
        with open(f"{skills}/index.json", encoding="utf-8") as f:
            index = json.load(f).get("skills", {})
    except (OSError, ValueError, AttributeError):
        index = {}
    lines = []
    for name in sorted(index if isinstance(index, dict) else {}):
        entry = index[name]
        if not (isinstance(entry, dict) and entry.get("enabled") is True):
            continue
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or validate_skill.validate(f"{skills}/{name}"):
            continue
        with open(f"{skills}/{name}/SKILL.md", encoding="utf-8") as f:
            fields, _, _ = validate_skill.parse_frontmatter(f.read())
        lines.append(f"- `{name}` version {fields['version']}, agents {fields['agents']}, scope {fields['scope']}: "
                     f"{fields['description']}\n")
    return "".join(lines) or "No skills are merged yet.\n"


def collect(target: str, issues, prs, bot: str, fetch=gh_json):
    """(results markdown, runs list). `fetch` stands in for gh in tests."""
    parts, runs, size = [], [], 0
    for kind, number in [("issue", n) for n in issues] + [("pr", n) for n in prs]:
        fields = "comments" if kind == "issue" else "comments,reviews"
        data = clean_tree(fetch(kind, "view", number, "--repo", target, "--json", fields))
        comments = data.get("comments", []) + [
            {"author": r.get("author"), "body": r.get("body"), "createdAt": r.get("submittedAt", "")}
            for r in data.get("reviews", [])]
        text = trusted_results(comments, bot)
        if not text:
            continue
        block = f"# {kind} {number} in {target}\n\n{text}\n\n"
        if size + len(block.encode()) > MAX_RESULTS_BYTES:
            break
        parts.append(block)
        size += len(block.encode())
        runs.append({"target": target, "kind": kind, "number": int(number)})
    return "".join(parts), runs


def main(argv) -> int:
    out = argv[1] if len(argv) > 1 else "history"
    target, bot = os.environ["TARGET"], os.environ["FORGE_BOT_LOGIN"]
    if not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", target):
        print("bad TARGET", file=sys.stderr)
        return 1
    try:
        issues, prs = numbers(os.environ.get("ISSUES", "")), numbers(os.environ.get("PRS", ""))
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    if not issues and not prs or len(issues) + len(prs) > MAX_ITEMS:
        print(f"give between 1 and {MAX_ITEMS} issues and pull requests", file=sys.stderr)
        return 1
    results, runs = collect(target, issues, prs, bot)
    os.makedirs(out, exist_ok=True)
    with open(f"{out}/results.md", "w", encoding="utf-8") as f:
        f.write(results or "No engine results were found in the chosen requests.\n")
    with open(f"{out}/runs.json", "w", encoding="utf-8") as f:
        json.dump(runs, f, indent=1)
    with open(f"{out}/skills.md", "w", encoding="utf-8") as f:
        f.write(skills_index(os.environ.get("ENGINE_DIR", "engine")))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (RuntimeError, KeyError) as e:
        print(f"::error::{e}", file=sys.stderr)
        sys.exit(1)
