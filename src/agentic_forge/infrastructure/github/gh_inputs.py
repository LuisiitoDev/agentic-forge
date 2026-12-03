"""Input guards mirrored from GhInputs.cs:13-48."""

import re
from typing import TypeGuard

_LOGIN = re.compile(r"\A[A-Za-z0-9](?:[A-Za-z0-9_\-]|\[bot\])*\Z", re.ASCII)
_REPOSITORY = re.compile(r"\A[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+\Z", re.ASCII)
_SHA = re.compile(r"\A[0-9a-f]{40,64}\Z", re.ASCII)


def _utf16_length(value: str) -> int:
    return len(value.encode("utf-16-le", errors="surrogatepass")) // 2


def is_login(value: str | None) -> TypeGuard[str]:
    """Validate a login, from GhInputs.cs:18."""
    return value is not None and 0 < _utf16_length(value) <= 100 and _LOGIN.fullmatch(value) is not None


def is_repository(value: str | None) -> TypeGuard[str]:
    """Validate owner/name with one slash, from GhInputs.cs:22."""
    return (
        value is not None
        and 0 < _utf16_length(value) <= 200
        and _REPOSITORY.fullmatch(value) is not None
        and ".." not in value
    )


def is_sha(value: str | None) -> TypeGuard[str]:
    """Validate lower-case 40 to 64 digit hex, from GhInputs.cs:25."""
    return value is not None and _SHA.fullmatch(value) is not None


def is_label(value: str | None) -> TypeGuard[str]:
    """Validate a label without normalizing it, from GhInputs.cs:30-48."""
    if value is None or not value or _utf16_length(value) > 100 or value.isspace() or value in (".", ".."):
        return False
    return not any(ord(char) < 32 or 0x7F <= ord(char) <= 0x9F for char in value)
