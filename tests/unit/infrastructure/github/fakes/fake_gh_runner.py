"""FakeGhRunner port, from FakeGhRunner.cs:10-29."""

from collections.abc import Callable, Sequence

from agentic_forge.infrastructure.github.gh_result import GhResult


class FakeGhRunner:
    """Records argument lists before invoking the answer, as FakeGhRunner.cs:19-28."""

    def __init__(self, answer: Callable[[Sequence[str]], GhResult]) -> None:
        self.answer = answer
        self.calls: list[Sequence[str]] = []

    @classmethod
    def returning(cls, stdout: str) -> "FakeGhRunner":
        return cls(lambda _: GhResult(0, stdout, ""))

    @classmethod
    def failing(cls, stderr: str = "boom", stdout: str = "") -> "FakeGhRunner":
        return cls(lambda _: GhResult(1, stdout, stderr))

    def run(self, arguments: Sequence[str]) -> GhResult:
        self.calls.append(arguments)
        return self.answer(arguments)
