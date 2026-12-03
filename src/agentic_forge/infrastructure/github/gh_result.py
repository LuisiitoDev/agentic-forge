"""One gh invocation result, from GhResult.cs:3-7."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GhResult:
    """Captured output and exit status, from GhResult.cs:3-7."""

    exit_code: int
    stdout: str
    stderr: str

    @property
    def succeeded(self) -> bool:
        """Whether gh exited zero, from GhResult.cs:7."""
        return self.exit_code == 0
