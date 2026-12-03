"""Human write-access policy from Approval/HumanWriter.cs:5-28."""

from agentic_forge.domain.approval.writer_facts import WriterFacts
from agentic_forge.domain.text import dotnet_trim


def is_authorised(sender: WriterFacts) -> bool:
    """Require a User with admin or write permission, as HumanWriter.cs:11-27 specifies."""
    if not sender.login or sender.account_type is None or sender.permission is None:
        return False
    if dotnet_trim(sender.account_type) != "User":
        return False
    return dotnet_trim(sender.permission) in ("admin", "write")
