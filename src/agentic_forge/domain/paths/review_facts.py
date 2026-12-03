"""Inputs to the review gate, from Paths/ReviewFacts.cs:5-8."""

from dataclasses import dataclass

from agentic_forge.domain.paths.sensitive_paths import SensitivePaths


@dataclass(frozen=True)
class ReviewFacts:
    """Facts for the review gate; null lists mean they could not be read."""

    changed_files: tuple[str, ...] | None
    approved_paths: tuple[str, ...] | None
    issue: str
    sensitive: SensitivePaths
