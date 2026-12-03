"""Architecture tests: the import rules of src/agentic_forge (ADR-0049)."""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

PACKAGE = "agentic_forge"
ENTRYPOINTS = "entrypoints"
LAYERS = ("domain", "application", "infrastructure", "entrypoints")
ALLOWED: dict[str, frozenset[str]] = {
    "domain": frozenset({"domain"}),
    "application": frozenset({"domain", "application"}),
    "infrastructure": frozenset({"domain", "application", "infrastructure"}),
    "entrypoints": frozenset(LAYERS),
}
SRC = Path(__file__).resolve().parents[2] / "src"


@dataclass(frozen=True)
class Import:
    where: str  # "agentic_forge/domain/bad.py:1", relative to the src root
    module: tuple[str, ...]  # the importing module, e.g. ("agentic_forge", "domain", "bad")
    target: str  # the imported module, resolved, e.g. "agentic_forge.infrastructure"


@dataclass(frozen=True)
class Violation:
    where: str
    from_layer: str
    to_layer: str
    target: str


def _top(name: str) -> str:
    return name.split(".")[0]


def _module_of(rel: tuple[str, ...]) -> tuple[str, ...]:
    """Module path of a file (rel is its path under src without the suffix); __init__ names its package."""
    return rel[:-1] if rel[-1] == "__init__" else rel


def _layer_of(module: tuple[str, ...]) -> str:
    """Second component of the module path; modules directly in agentic_forge/ are entrypoints."""
    if len(module) >= 3 or (len(module) == 2 and module[1] in LAYERS):
        return module[1]
    return ENTRYPOINTS


def _resolve(node: ast.ImportFrom, package: tuple[str, ...]) -> str:
    """Absolute name of a from-import; a relative import resolves against the importing module's package."""
    if node.level == 0:
        return node.module or ""
    base = list(package[: len(package) - (node.level - 1)])
    if node.module:
        base += node.module.split(".")
    return ".".join(base)


def collect_imports(src: Path) -> list[Import]:
    found: list[Import] = []
    for path in sorted((src / PACKAGE).rglob("*.py")):
        rel = path.relative_to(src).with_suffix("").parts
        module = _module_of(rel)
        package = rel[:-1]
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        file_name = path.relative_to(src).as_posix()
        for node in ast.walk(tree):
            targets: list[str]
            if isinstance(node, ast.Import):
                targets = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                resolved = _resolve(node, package)
                targets = [resolved]
                if resolved == PACKAGE:
                    # "from agentic_forge import domain" imports the layer itself
                    targets += [f"{PACKAGE}.{alias.name}" for alias in node.names if alias.name in LAYERS]
            else:
                continue
            found += [Import(f"{file_name}:{node.lineno}", module, target) for target in targets]
    return found


def find_non_stdlib_imports(src: Path) -> list[Import]:
    return [
        imp
        for imp in collect_imports(src)
        if _top(imp.target) != PACKAGE and _top(imp.target) not in sys.stdlib_module_names
    ]


def find_layer_violations(src: Path) -> list[Violation]:
    violations: list[Violation] = []
    for imp in collect_imports(src):
        target = tuple(imp.target.split("."))
        if target[0] != PACKAGE or target == (PACKAGE,):
            continue  # the root package is importable from anywhere; other packages are not internal
        from_layer = _layer_of(imp.module)
        to_layer = _layer_of(target)
        if to_layer not in ALLOWED.get(from_layer, frozenset()):
            violations.append(Violation(imp.where, from_layer, to_layer, imp.target))
    return violations


def test_runtime_imports_only_the_standard_library() -> None:
    offenders = find_non_stdlib_imports(SRC)
    lines = [f"{imp.where}: {_top(imp.target)}" for imp in offenders]
    assert not offenders, "non-standard-library import(s):\n" + "\n".join(lines)


def test_layers_respect_the_dependency_rule() -> None:
    violations = find_layer_violations(SRC)
    lines = [f"{v.where}: {v.from_layer} may not import {v.to_layer} ({v.target})" for v in violations]
    assert not violations, "forbidden layer import(s):\n" + "\n".join(lines)


def test_the_rule_catches_a_forbidden_import(tmp_path: Path) -> None:
    bad = tmp_path / "agentic_forge" / "domain" / "bad.py"
    bad.parent.mkdir(parents=True)
    bad.write_text("from agentic_forge.infrastructure import x\n", encoding="utf-8")
    violations = find_layer_violations(tmp_path)
    assert [(v.where, v.from_layer, v.to_layer) for v in violations] == [
        ("agentic_forge/domain/bad.py:1", "domain", "infrastructure")
    ]


def test_every_layer_exists() -> None:
    missing = [layer for layer in LAYERS if not (SRC / PACKAGE / layer / "__init__.py").is_file()]
    assert not missing, f"layer package(s) without __init__.py: {missing}"
