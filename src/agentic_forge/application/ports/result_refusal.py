"""A reason an agent result was refused."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ResultRefusal:
    location: str
    code: str
    message: str
