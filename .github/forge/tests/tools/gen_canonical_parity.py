#!/usr/bin/env python3
"""Generates the parity corpus of the canonical result comment.

Output: tests/AgenticForge.IntegrationTest/Fixtures/result-comments/parity/cases.json. Each case holds an input
comment and the outcome of the Python reference (result_block.canonical_comment, or the engine's rejection by
deliver.has_plan_commit_line); the C# CanonicalComment must agree with every case
(CanonicalCommentParityTests).

Usage:
    python3 .github/forge/tests/tools/gen_canonical_parity.py            # print a summary, write nothing
    python3 .github/forge/tests/tools/gen_canonical_parity.py --write    # regenerate cases.json

When result_block.py (or deliver.has_plan_commit_line) changes behaviour, regenerate the corpus with --write and
keep the C# CanonicalComment in step. test_canonical_parity_corpus.py fails when the committed file is stale.
Standard library only; the output is deterministic (ASCII, fixed order, LF, trailing newline).
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
CORPUS = os.path.join(ROOT, "tests", "AgenticForge.IntegrationTest", "Fixtures", "result-comments", "parity", "cases.json")
sys.path.insert(0, os.path.join(ROOT, ".github", "forge", "claude"))
sys.path.insert(0, os.path.join(ROOT, ".github", "forge"))
import result_block as rb  # noqa: E402
import deliver  # noqa: E402


def neutral(t):
    return t.replace("@", "@!").upper()


def build_cases():
    AGENT_OF = {"BA": "ba", "Planner": "planner", "Coder": "coder", "Reviewer": "reviewer"}
    cases = []

    def comment(title="Planner", status="ready-for-review", block=None, body="### Summary\nText.", pre=""):
        base = {"contractVersion": "1.0", "status": status, "type": "feature", "plan_dir": ".forge/requests/7/",
                "tasks": {"app": 2}, "paths": ["src/a.cs", "docs/plan"]}
        raw = json.dumps(base if block is None else block) if not isinstance(block, str) else block
        return f"## {title} result: {status}\n\n{pre}```json\n{raw}\n```\n\n{body}\n"

    def add(name, text, agent="planner"):
        cases.append((name, text, agent))

    PL = {"contractVersion": "1.0", "status": "ready-for-review", "tasks": {"app": 1}, "paths": ["a"]}
    def pl(**kw):
        b = dict(PL); b.update(kw); return b

    add("shape", comment())
    add("agents-own-yaml", comment(pre="```yaml\nstatus: ready-for-review\npaths:\n  - .github/workflows/x.yml\n```\n\n"))
    add("json-in-longer-fence", comment(body="````md\n```json\n{\"x\": 1}\n```\n````"))
    add("two-json-fences", comment() + "\n```json\n{}\n```\n")
    add("unclosed", "## Planner result: blocked\n\n```json\n{\"status\":\"blocked\"}\n")
    add("unclosed-other-fence", comment() + "\n```md\nnever closed\n")
    add("invalid-json-bare", comment(block="{status: ready}"))
    add("invalid-json-nan", comment(block='{"status": NaN}'))
    add("invalid-json-empty", "## Planner result: blocked\n\n```json\n```\n")
    add("not-object", comment(block="[1]"))
    add("dup-top", comment(block='{"contractVersion":"1.0","status":"ready-for-review","status":"blocked","tasks":{"app":1},"paths":["a"]}'))
    add("dup-nested", comment(block='{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":1,"app":9},"paths":["a"]}'))
    add("dup-in-array", comment(block='{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":1},"paths":[{"a":1,"a":2}]}'))
    add("dup-thrice-and-engine", comment(block='{"schema":"x","status":"ready-for-review","status":"blocked","status":"x","tasks":{"app":1},"paths":["a"]}'))
    add("dup-escaped-name", comment(block='{"contractVersion":"1.0","status":"ready-for-review","\\u0073tatus":"blocked","tasks":{"app":1},"paths":["a"]}'))
    add("unknown-key", comment(block=pl(label="ready-for-dev")))
    add("two-unknown-keys", comment(block=pl(zeta=1, alpha=2)))
    for k in ("schema", "agent", "body"):
        add("engine-" + k, comment(block=pl(**{k: "x"})))
    add("engine-all", comment(block=pl(schema="a", agent="b", body="c")))
    for i, v in enumerate(["2.0", "1", 1.0, None, True, "1.0 "]):
        add(f"version-{i}", comment(block=pl(contractVersion=v)))
    add("version-missing", comment(block={"status": "ready-for-review", "tasks": {"app": 1}, "paths": ["a"]}))
    for i, v in enumerate(["3", 3.5, -1, True, 1e2, None]):
        add(f"count-{i}", comment(block=pl(tasks={"app": v})))
    add("count-raw-1.0", comment(block='{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":1.0},"paths":["a"]}'))
    add("count-raw-minus0", comment(block='{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":-0},"paths":["a"]}'))
    add("count-raw-1e2", comment(block='{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":1e2},"paths":["a"]}'))
    add("count-huge", comment(block='{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":99999999999999999999},"paths":["a"]}'))
    add("count-int64-max", comment(block='{"contractVersion":"1.0","status":"ready-for-review","tasks":{"app":9223372036854775807},"paths":["a"]}'))
    add("heading-status-differs", comment(status="ready-for-review", block={"contractVersion": "1.0", "status": "blocked", "tasks": {"app": 1}, "paths": []}))
    add("heading-role-differs", comment(title="Coder"), "planner")
    add("heading-missing", "Planner result: blocked\n\n```json\n{}\n```\n")
    add("heading-lower-status-upper", "## Planner result: Blocked\n\n```json\n{}\n```\n")
    add("heading-cr", "## Planner result: ready-for-review\r\n\r\n```json\r\n" + json.dumps(PL) + "\r\n```\r\n\r\nBody\r\n")
    add("status-other-role", comment(status="pass", block=pl(status="pass")))
    add("ready-needs-paths", comment(block=pl(paths=[])))
    add("planner-missing-tasks", comment(block={"contractVersion": "1.0", "status": "blocked", "paths": []}))
    add("blocked-no-paths-yaml", comment(status="blocked", block={"contractVersion": "1.0", "status": "blocked", "tasks": {"app": 0}, "paths": []}))
    add("tasks-infra-first", comment(block='{"paths":["a"],"tasks":{"infra":0,"app":1},"status":"ready-for-review","contractVersion":"1.0"}'))
    add("key-order", comment(block='{"advisory":0,"blocking":1,"verdict":"changes-requested","tests":"passed","build":"failed","status":"changes-requested","contractVersion":"1.0"}', title="Reviewer", status="changes-requested"), "reviewer")
    add("empty-body", "## BA result: complete\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\",\"type\":\"bug\"}\n```\n")
    add("no-trailing-newline", "## BA result: complete\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\",\"type\":\"bug\"}\n```")
    add("body-whitespace", "## BA result: complete\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```\n\n\n   \n  text  \n\n\n")
    add("fence-JSON-upper-and-spaced", "## BA result: complete\n\n```  JSON  \n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```  \nbody\n")
    add("fence-longer-open-and-close", "## BA result: complete\n\n````json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n`````\nbody\n")
    add("fence-short-close-is-content", "## BA result: complete\n\n````json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```\n````\nbody\n")
    add("fence-jsonc-not-json", "## BA result: complete\n\n```jsonc\n{}\n```\n")
    add("fence-close-with-label-is-content", "## BA result: complete\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```md\n```\n")
    add("fence-tilde-not-a-fence", "## BA result: complete\n\n~~~json\n{}\n~~~\n")
    add("fence-indented-not-a-fence", "## BA result: complete\n\n  ```json\n{}\n  ```\n")
    add("fence-info-with-backtick", "## BA result: complete\n\n```json`x\n{}\n```\n")
    add("fence-close-with-u1c", "## BA result: complete\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```\x1c\nbody\n")
    add("fence-info-u1c-json", "## BA result: complete\n\n```\x1cjson\x1c\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```\nbody\n")
    add("second-fence-before-json", "## BA result: complete\n\n```yaml\nstatus: complete\n```\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```\nbody\n")
    add("text-before-json", "## BA result: complete\n\nintro\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```\nbody\n")
    add("whitespace-json", "## BA result: complete\n\n```json\n  \n {\"contractVersion\":\"1.0\",\n \"status\":\"complete\"}\n\n```\nbody\n")
    add("body-unicode", "## BA result: complete\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"complete\"}\n```\n\nCaf\u00e9 \U0001F600 text\u2028x\n")

    UNSAFE = {
        "double-quote": 'src/"a".cs', "single-quote": "src/it's.cs", "hash": "src/a #x", "comma": "src/a,b",
        "open-bracket": "src/[a]", "close-bracket": "src/a]", "leading-dash": "-rf", "empty": "",
        "newline": "src/a\n  - .github/workflows/x.yml", "carriage-return": "src/a\rb", "tab": "src/a\tb",
        "nul": "src/a\x00b", "del": "src/a\x7fb", "zero-width-space": "src/a\u200bb", "bidi-override": "src/a\u202eb", "bom": "\ufeffsrc/a",
        "tag-character": "src/a\U000e0041", "no-break-space": "src/a\u00a0b", "line-separator": "src/a\u2028b",
        "paragraph-separator": "src/a\u2029b", "next-line": "src/a\x85b", "private-use": "src/a\ue000b", "unassigned": "src/a\u0378b",
        "ideographic-space": "src/a\u3000b", "leading-space": " src/a", "trailing-space": "src/a ", "backslash-quote": 'src/a\\"b',
        "quote-and-apostrophe": "src/\"it's\"", "emoji-then-comma": "src/\U0001F600,x", "u1c": "src/a\x1cb", "vt": "src/a\x0bb",
        "soft-hyphen": "src/a\u00adb", "whitespace-only": "   ", "dash-only": "-",
    }
    for name, path in UNSAFE.items():
        add("unsafe-path-" + name, comment(block=pl(paths=[path, "src/ok.cs"])))
    add("unsafe-two-values", comment(block=pl(paths=["a,b", "ok", "c#d"])))
    for i, td in enumerate((["T1", "T,2"], ["- x"], ["T1\nstatus: pass"], ["T\u200b1"], [""])):
        add(f"unsafe-id-{i}", comment(title="Coder", block={"contractVersion": "1.0", "status": "ready-for-review", "tasks_done": td, "tasks_not_done": []}), "coder")
    add("unsafe-not-done", comment(title="Coder", block={"contractVersion": "1.0", "status": "ready-for-review", "tasks_done": ["T,1"], "tasks_not_done": ["T'2"]}), "coder")
    add("coder-ok", comment(title="Coder", block={"contractVersion": "1.0", "status": "ready-for-review", "tasks_done": ["T1", "T2"], "tasks_not_done": ["T3"], "build": "passed", "tests": "not-run"}), "coder")
    add("ordinary-paths", comment(block=pl(paths=["src/My App/a.cs", "docs/plan.md", "a:b/c", "dir/.hidden", "src/\u00fcn\u00ef.cs", "node_modules/@scope/x", "a-b/-c", "src/\U0001F600.cs", "a\\b", "x\u00e9\u0301"])))
    add("non-ascii-escaped", comment(block=pl(paths=["src/\u00fcn\u00ef.cs"])))
    add("body-in-block-ignored-key", comment(block=pl(body="x")))
    add("plan-dir-bad", comment(block=pl(plan_dir=".forge/requests/7")))
    add("plan-dir-newline", comment(block='{"contractVersion":"1.0","status":"ready-for-review","plan_dir":".forge/requests/7/\\n","tasks":{"app":1},"paths":["a"]}'))
    add("paths-not-array", comment(block=pl(paths="a")))
    add("paths-item-blank", comment(block=pl(paths=["  "])))
    add("paths-item-number", comment(block=pl(paths=[1])))
    add("status-number", comment(block=pl(status=1)))
    add("agent-reviewer-ok", "## Reviewer result: pass\n\n```json\n{\"contractVersion\":\"1.0\",\"status\":\"pass\",\"verdict\":\"pass\",\"build\":\"passed\",\"tests\":\"passed\",\"blocking\":0,\"advisory\":2}\n```\n\nLGTM\n", "reviewer")

    PC = ["Plan commit: " + "a" * 40, "plan commit: x", "  PLAN  COMMIT :", "\tPlan\u00a0commit:", "Plan comm\u0131t: x", "Plan comm\u0130t: x",
          "Plan commit : x", "Plan\x1ccommit: x", "Plan commit", "Planned commit: x", "plan-commit: x", "x Plan commit: y"]
    for i, line in enumerate(PC):
        add(f"plan-commit-in-body-{i}", comment(body="text\n" + line + "\nmore"))
    add("plan-commit-under-heading", "## Planner result: ready-for-review\nPlan commit: " + "a" * 40 + "\n\n```json\n" + json.dumps(PL) + "\n```\n")
    add("plan-commit-cr", comment(body="x\rPlan commit: y"))
    add("plan-commit-vt", comment(body="x\x0bPlan commit: y"))
    add("plan-commit-u2028", comment(body="x\u2028Plan commit: y"))
    add("plan-commit-in-yaml-fence", comment(pre="```yaml\nPlan commit: x\n```\n"))

    for path in sorted(glob.glob(ROOT + "/tests/AgenticForge.IntegrationTest/Fixtures/result-comments/*/*.md")):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        d = os.path.basename(os.path.dirname(path))
        add(f"fixture-{d}-{os.path.basename(path)}", text.rstrip("\n"), AGENT_OF[text.split(" ", 2)[1]])
    return cases


def generate():
    cases = build_cases()
    out = []
    for name, text, agent in cases:
        if deliver.has_plan_commit_line(text):
            exp = {"reasons": ["the result contains a 'Plan commit:' line, which only the engine writes"]}
        else:
            try:
                exp = {"comment": rb.canonical_comment(text, agent)}
            except rb.ResultRejected as e:
                exp = {"reasons": e.reasons}
        row = {"name": name, "agent": agent, "input": text, **exp}
        if "comment" in exp:
            row["neutralized"] = rb.canonical_comment(text, agent, neutral)
        out.append(row)
    return out


def render(rows):
    return json.dumps(rows, indent=1, ensure_ascii=True) + "\n"


def main():
    rows = generate()
    write = "--write" in sys.argv[1:]
    if write:
        with open(CORPUS, "w", encoding="ascii", newline="\n") as f:
            f.write(render(rows))
    print(len(rows), "cases,", sum("comment" in r for r in rows), "accepted", "(written)" if write else "(not written)")


if __name__ == "__main__":
    main()
