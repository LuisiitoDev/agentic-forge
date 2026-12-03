"""Translated HumanWriter approval tests and checklist coverage."""

import pytest

from agentic_forge.domain.approval.human_writer import is_authorised
from agentic_forge.domain.approval.writer_facts import WriterFacts


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (WriterFacts("bob", "User", "write"), True),
        (WriterFacts("bob", "User", "admin"), True),
        (WriterFacts("bob", "User", "maintain"), False),
        (WriterFacts("bob", "Bot", "write"), False),
        (WriterFacts("bob", "User", "read"), False),
        (WriterFacts("", "User", "write"), False),
        (WriterFacts("bob", None, "write"), False),
        (WriterFacts("bob", "User", None), False),
        (WriterFacts("bob", " User\n", " write\n"), True),
        (WriterFacts("bob", "user", "write"), False),
    ],
    ids=[
        "write",
        "admin",
        "maintain",
        "bot",
        "read",
        "empty-login",
        "failed-account",
        "failed-permission",
        "trim",
        "case-type",
    ],
)
def test_human_writer_requires_exact_human_write_facts(facts: WriterFacts, expected: bool) -> None:
    assert is_authorised(facts) is expected
