"""Text operations matching the layered C# path rules."""

DOTNET_WHITESPACE: frozenset[str] = frozenset(
    [
        *(chr(code) for code in range(0x0009, 0x000E)),
        "\u0020",
        "\u0085",
        "\u00a0",
        "\u1680",
    ]
    + [chr(code) for code in range(0x2000, 0x200B)]
    + ["\u2028", "\u2029", "\u202f", "\u205f", "\u3000"]
)


def dotnet_trim(value: str) -> str:
    """Trim .NET char.IsWhiteSpace characters, as RepoPath.cs:30 does."""
    start = 0
    end = len(value)
    while start < end and value[start] in DOTNET_WHITESPACE:
        start += 1
    while end > start and value[end - 1] in DOTNET_WHITESPACE:
        end -= 1
    return value[start:end]


def remove_dotnet_whitespace(value: str) -> str:
    """Remove .NET char.IsWhiteSpace characters, as SensitivePaths.cs:22 does."""
    return "".join(character for character in value if character not in DOTNET_WHITESPACE)


def invariant_lower(value: str) -> str:
    """Apply per-character simple lowercase, matching RepoPath.cs:41."""
    # U+0130 behavior against .NET InvariantGlobalization is To verify.
    lowered: list[str] = []
    for character in value:
        candidate = character.lower()
        lowered.append(candidate if len(candidate) == 1 else character)
    return "".join(lowered)


def ordinal_key(value: str) -> bytes:
    """Return UTF-16 code-unit order, matching StringComparer.Ordinal (ResultTrust.cs:41)."""
    return value.encode("utf-16-be", "surrogatepass")
