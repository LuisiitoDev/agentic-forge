#!/usr/bin/env python3
"""The Python reader of the agents' result YAML, used by the agent workflows' scripts (deliver.py, choose_model.py).

The orchestrator reads the same YAML in C# (orchestrate.cs, ADR-0034). The two readers must give the same answers, so a
plan's scope and task counts are read alike at approval, delivery and model choice: tests/test_orchestrate_parse.py runs
the same cases through both. Change one, change the other.

Python, standard library only.
"""
import re


def yaml_block(body: str) -> list:
    """The lines of the first ```yaml fence of a comment body."""
    out, inside = [], False
    for line in body.split("\n"):
        if line.startswith("```yaml"):
            if inside:
                continue
            inside = True
            continue
        if line.startswith("```"):
            if inside:
                break
            continue
        if inside:
            out.append(line)
    return out


def yaml_field(lines: list, key: str) -> str:
    """Flat `key: value  # comment` scalar. Empty if absent."""
    for line in lines:
        if line.startswith(key + ":"):
            v = re.sub(r"^" + re.escape(key) + r":\s*", "", line)
            v = re.sub(r"\s+#.*$", "", v)
            return re.sub(r'^"|"$', "", v)
    return ""


def yaml_nested(lines: list, parent: str, key: str) -> str:
    """`parent:` then an indented `key: value` scalar."""
    in_parent = False
    for line in lines:
        if re.match(r"^" + re.escape(parent) + r":\s*$", line):
            in_parent = True
            continue
        if in_parent and re.match(r"^[^\s]", line):
            in_parent = False
        if in_parent and re.match(r"^\s+" + re.escape(key) + ":", line):
            v = re.sub(r"^\s+" + re.escape(key) + r":\s*", "", line)
            return re.sub(r"\s+#.*$", "", v)
    return ""


def _scalar(v: str) -> str:
    v = re.sub(r"\s+#.*$", "", v).strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v


def yaml_list(lines: list, key: str):
    """`key:` then a block list (`  - a`), or a flow list (`key: [a, b]`). [] when the key is absent. None when the
    key is there but its value is neither: the caller must treat that as unreadable, never as an empty list."""
    out, inside = [], False
    for line in lines:
        m = re.match(r"^" + re.escape(key) + r":(.*)$", line)
        if m and not inside:
            rest = re.sub(r"\s+#.*$", "", m.group(1)).strip()
            if not rest:
                inside = True
                continue
            if rest.startswith("[") and rest.endswith("]"):
                body = rest[1:-1].strip()
                return [_scalar(x) for x in body.split(",")] if body else []
            return None
        if inside and re.match(r"^\s*-\s", line):
            out.append(_scalar(re.sub(r"^\s*-\s*", "", line)))
            continue
        if inside and re.match(r"^\s*$", line):
            continue
        if inside and re.match(r"^[^\s]", line):
            break
        if inside:
            return None
    return out


def as_count(value: str) -> int:
    return int(value) if re.fullmatch(r"[0-9]+", value or "") else 0
