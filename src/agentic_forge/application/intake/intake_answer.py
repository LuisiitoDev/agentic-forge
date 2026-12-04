"""Application answer, from IntakeAnswer.cs:3-17."""

from __future__ import annotations

from dataclasses import dataclass

from agentic_forge.application.intake.intake_dispatch import IntakeDispatch


@dataclass(frozen=True)
class IntakeAnswer:
    """A dispatch or ignore text, from IntakeAnswer.cs:3-17."""

    dispatch: IntakeDispatch | None
    ignore_reason: str
