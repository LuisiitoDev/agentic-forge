"""An issue or pull request comment, as GitHub returns it: the record Comment of orchestrate.cs:64."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Comment:
    """`sealed record Comment(string Body, string CreatedAt, string Login)`, orchestrate.cs:64."""

    body: str
    created_at: str
    login: str
