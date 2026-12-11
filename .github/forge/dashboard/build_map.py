"""Build site/data/map.json for the Forge status page: the engine map.

Reads the engine's own files in a checkout, never the network and never a model: the agents (agents/*.md, with
what configure_agent.py lets each one use and the base level of choose_model.py), the skills (skills/index.json and
each SKILL.md, checked with validate_skill.py), the MCP servers declared anywhere in the engine, and the workflows.
The page shows what is on the branch that was deployed, so it changes when main changes.

Usage: python build_map.py <engine root> <output.json>
"""
import importlib.util
import json
import os
import re
import sys
from datetime import datetime, timezone

# Pipeline order; any other agent spec found is listed after these.
ORDER = ("ba", "planner", "coder", "reviewer", "skilltron")
# Where a declared MCP server would live: a .mcp.json, an mcpServers object or a --mcp-config flag.
MCP_FLAG = re.compile(r"--mcp-config|mcpServers|\.mcp\.json")


def _module(root: str, rel: str):
    path = os.path.join(root, ".github", "forge", rel)
    name = "map_" + re.sub(r"\W", "_", rel)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def skills(root: str) -> list:
    """Every skill folder and every index entry: enabled, valid, and the frontmatter the loader reads."""
    validate = _module(root, "claude/validate_skill.py")
    base = os.path.join(root, ".github", "forge", "skills")
    try:
        index = json.loads(_read(os.path.join(base, "index.json"))).get("skills", {})
    except (OSError, ValueError, AttributeError):
        index = {}
    if not isinstance(index, dict):
        index = {}
    names = set(index)
    if os.path.isdir(base):
        names |= {n for n in os.listdir(base) if os.path.isdir(os.path.join(base, n))}
    out = []
    for name in sorted(names):
        entry = index.get(name)
        enabled = isinstance(entry, dict) and entry.get("enabled") is True
        folder = os.path.join(base, name)
        reasons = validate.validate(folder) if os.path.isdir(folder) else ["no skill folder"]
        fields = {}
        if os.path.isfile(os.path.join(folder, "SKILL.md")):
            fields, _, _ = validate.parse_frontmatter(_read(os.path.join(folder, "SKILL.md")))
        out.append({
            "name": name,
            "description": fields.get("description", ""),
            "agents": validate._flow_list(fields.get("agents", "")) or [],
            "scope": fields.get("scope", ""),
            "version": fields.get("version", ""),
            "origin": fields.get("origin", ""),
            "indexed": entry is not None,
            "enabled": enabled,
            "valid": not reasons,
            "problem": reasons[0] if reasons else "",
            "evals": os.path.isfile(os.path.join(folder, "evals", "cases.json")),
        })
    return out


def agents(root: str, skill_list: list) -> list:
    configure = _module(root, "claude/configure_agent.py")
    model = _module(root, "claude/choose_model.py")
    spec_dir = os.path.join(root, ".github", "forge", "agents")
    found = [f[:-3] for f in os.listdir(spec_dir) if f.endswith(".md")] if os.path.isdir(spec_dir) else []
    ids = [a for a in ORDER if a in found] + sorted(a for a in found if a not in ORDER)
    out = []
    for a in ids:
        workflow = f".github/workflows/forge-{a}-claude.yml"
        c = configure.configure(a) if a in configure.AGENTS else None
        split = lambda v: [x for x in v.split(",") if x]
        out.append({
            "id": a,
            "spec": f".github/forge/agents/{a}.md",
            "workflow": workflow if os.path.isfile(os.path.join(root, workflow)) else None,
            "model": model.BASE.get(a),
            "tools": split(c["tools"]) if c else [],
            "denied": split(c["disallowed"]) if c else [],
            "network": split(c["domains"]) if c else [],
            "turns": int(c["turns"]) if c else None,
            "writes": c["writer"] == "true" if c else None,
            "skills": [s["name"] for s in skill_list
                       if s["enabled"] and s["valid"] and a in s["agents"]],
        })
    return out


def mcp(root: str) -> dict:
    """MCP servers the engine declares to its agents. Looks in the engine's code, workflows and actions, and at the
    root, for a .mcp.json, an mcpServers object or a --mcp-config flag. Reports what it finds; invents nothing."""
    servers, files = [], []
    places = [os.path.join(root, ".mcp.json")]
    for top in (".github/forge/claude", ".github/forge/runtime", ".github/workflows", ".github/actions"):
        for dirpath, _, names in os.walk(os.path.join(root, top)):
            places += [os.path.join(dirpath, n) for n in names]
    for path in places:
        if not os.path.isfile(path):
            continue
        try:
            text = _read(path)
        except (OSError, UnicodeDecodeError):
            continue
        rel = os.path.relpath(path, root)
        if os.path.basename(path) == ".mcp.json" or path.endswith(".json"):
            try:
                declared = json.loads(text).get("mcpServers")
            except (ValueError, AttributeError):
                declared = None
            if isinstance(declared, dict):
                servers += [{"name": n, "file": rel} for n in sorted(declared)]
                files.append(rel)
                continue
        if MCP_FLAG.search(text) and not rel.endswith("build_map.py"):
            files.append(rel)
    return {"servers": servers, "files": sorted(set(files))}


def workflows(root: str) -> list:
    """Each workflow's name and the first sentence of its header comment."""
    out = []
    folder = os.path.join(root, ".github", "workflows")
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not f.endswith((".yml", ".yaml")):
            continue
        lines = _read(os.path.join(folder, f)).split("\n")
        name = next((l[5:].strip() for l in lines if l.startswith("name:")), f)
        comment, started = [], False
        for l in lines[1:]:
            if l.startswith("#"):
                comment.append(l.lstrip("# ").strip())
                started = True
            elif started or (l.strip() and not l.startswith("#")):
                break
        text = " ".join(comment)
        out.append({"file": f".github/workflows/{f}", "name": name,
                    "summary": re.split(r"(?<=\.)\s", text, maxsplit=1)[0] if text else ""})
    return out


def build(root: str, env=os.environ) -> dict:
    skill_list = skills(root)
    return {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": env.get("GITHUB_SHA", ""),
        "agents": agents(root, skill_list),
        "skills": skill_list,
        "mcp": mcp(root),
        "workflows": workflows(root),
    }


def main(argv) -> int:
    if len(argv) != 3:
        print("usage: build_map.py <engine root> <output.json>", file=sys.stderr)
        return 2
    data = build(argv[1])
    with open(argv[2], "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(f"{len(data['agents'])} agents, {len(data['skills'])} skills, {len(data['mcp']['servers'])} MCP servers, "
          f"{len(data['workflows'])} workflows written to {argv[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
