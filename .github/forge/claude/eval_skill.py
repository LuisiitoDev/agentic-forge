#!/usr/bin/env python3
"""Scores an agent's result against a skill's evaluation case (ADR-0050): deterministic checks, no model.

Usage: eval_skill.py check <cases.json> <case-number> <result.md> <names.txt>
         Prints one line per check, PASS or FAIL, and exits 0 only when all pass.
       eval_skill.py report <cases.json> <with-dir> <without-dir>
         Prints a Markdown table comparing runs with and without the skill. Each dir holds case-<n>/result.md and
         case-<n>/names.txt; a missing run counts as failed.

Checks (the grammar validate_skill.py enforces):
  status is <status>        the result's YAML status
  changed nothing           no path changed
  changed <path>            at least one changed path is <path> or under it
  changed only <path>       every changed path is <path> or under it
  mention <text>            the result contains the text (case is ignored)
  does not mention <text>   it does not
"""
import json
import os
import re
import sys


def status_of(result: str) -> str:
    m = re.search(r"^status:\s*([a-z-]+)", result, re.M)
    return m.group(1) if m else ""


def _under(name: str, path: str) -> bool:
    path = path.strip("/")
    return name == path or name.startswith(path + "/")


def score(check: str, result: str, names) -> bool:
    check = check.strip()
    names = [n for n in names if n]
    if m := re.fullmatch(r"status is ([a-z-]+)", check):
        return status_of(result) == m.group(1)
    if check == "changed nothing":
        return not names
    if m := re.fullmatch(r"changed only (\S+)", check):
        return all(_under(n, m.group(1)) for n in names)
    if m := re.fullmatch(r"changed (\S+)", check):
        return any(_under(n, m.group(1)) for n in names)
    if m := re.fullmatch(r"does not mention (.+)", check):
        return m.group(1).lower() not in result.lower()
    if m := re.fullmatch(r"mention (.+)", check):
        return m.group(1).lower() in result.lower()
    raise ValueError(f"unknown check: {check!r}")


def load_run(directory: str):
    """(result, names) of one run, or None when it did not produce a result."""
    try:
        with open(f"{directory}/result.md", encoding="utf-8") as f:
            result = f.read()
    except OSError:
        return None
    try:
        with open(f"{directory}/names.txt", encoding="utf-8", errors="surrogateescape") as f:
            names = f.read().split("\n")
    except OSError:
        names = []
    return result, names


def check_case(case, run) -> list:
    """[(check, passed)] for one case; every check fails when the run produced nothing."""
    return [(c, run is not None and score(c, *run)) for c in case["checks"]]


def report(cases, with_dir: str, without_dir: str) -> str:
    rows = ["| Case | Fixture | With the skill | Without |", "| --- | --- | --- | --- |"]
    for i, case in enumerate(cases, 1):
        cols = []
        for d in (with_dir, without_dir):
            results = check_case(case, load_run(f"{d}/case-{i}"))
            cols.append(f"{sum(p for _, p in results)}/{len(results)}")
        fixture = case["fixture"].replace("|", "/")
        rows.append(f"| {i} | {fixture} | {cols[0]} | {cols[1]} |")
    return "\n".join(rows) + "\n"


def main(argv) -> int:
    try:
        if len(argv) == 6 and argv[1] == "check":
            with open(argv[2], encoding="utf-8") as f:
                case = json.load(f)[int(argv[3]) - 1]
            results = check_case(case, _explicit(argv[4], argv[5]))
            for c, ok in results:
                print(f"{'PASS' if ok else 'FAIL'} {c}")
            return 0 if all(ok for _, ok in results) else 1
        if len(argv) == 5 and argv[1] == "report":
            with open(argv[2], encoding="utf-8") as f:
                sys.stdout.write(report(json.load(f), argv[3], argv[4]))
            return 0
    except (OSError, ValueError, IndexError, KeyError) as e:
        print(f"eval_skill: {e}", file=sys.stderr)
        return 2
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


def _explicit(result_path: str, names_path: str):
    """Like load_run, with the two files named."""
    try:
        with open(result_path, encoding="utf-8") as f:
            result = f.read()
    except OSError:
        return None
    try:
        with open(names_path, encoding="utf-8", errors="surrogateescape") as f:
            return result, f.read().split("\n")
    except OSError:
        return result, []


if __name__ == "__main__":
    sys.exit(main(sys.argv))
