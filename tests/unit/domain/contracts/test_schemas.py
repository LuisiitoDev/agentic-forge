"""The package's schema copies stay byte-identical to the .NET Domain's until the .NET code is removed (ADR-0049)."""

from pathlib import Path

import pytest

from agentic_forge.domain.contracts import contract

ROOT = Path(__file__).resolve().parents[4]
DOTNET = ROOT / "src" / "AgenticForge.Domain" / "Contracts" / "Schemas"
PACKAGE = Path(contract.SCHEMA_DIR)
NAMES = ["agent-result.v1.schema.json", "change-set.v1.schema.json"]


@pytest.mark.skipif(not DOTNET.is_dir(), reason="the .NET Domain has been removed")
@pytest.mark.parametrize("name", NAMES)
def test_the_package_schema_is_the_dotnet_schema(name: str) -> None:
    assert (PACKAGE / name).read_bytes() == (DOTNET / name).read_bytes()


@pytest.mark.skipif(not DOTNET.is_dir(), reason="the .NET Domain has been removed")
def test_the_package_has_every_dotnet_schema() -> None:
    assert sorted(p.name for p in DOTNET.glob("*.json")) == sorted(p.name for p in PACKAGE.glob("*.json"))


def test_the_contracts_load_from_the_package() -> None:
    assert contract.agent_result_v1() is not None
    assert contract.change_set_v1() is not None
