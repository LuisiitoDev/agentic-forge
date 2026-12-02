using System;
using System.Text.RegularExpressions;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// Checks the values that become part of an API path before they do. A login, repository or label comes from GitHub or a
/// request and is untrusted: anything that could change the path (<c>/</c>, <c>?</c>, <c>..</c>, controls) is rejected
/// rather than escaped into something else.
/// </summary>
internal static class GhInputs
{
    private static readonly Regex Login = new(@"\A[A-Za-z0-9](?:[A-Za-z0-9_\-]|\[bot\])*\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));
    private static readonly Regex Repository = new(@"\A[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));
    private static readonly Regex Sha = new(@"\A[0-9a-f]{40,64}\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));

    /// <summary>A GitHub login, including the <c>[bot]</c> suffix of apps.</summary>
    public static bool IsLogin(string? value) => value is { Length: > 0 and <= 100 } && Login.IsMatch(value);

    /// <summary>An <c>owner/name</c> repository with no dot-dot segment.</summary>
    public static bool IsRepository(string? value) =>
        value is { Length: > 0 and <= 200 } && Repository.IsMatch(value) && !value.Contains("..", StringComparison.Ordinal);

    /// <summary>A lower-case hexadecimal commit id of 40 to 64 characters.</summary>
    public static bool IsSha(string? value) => value is not null && Sha.IsMatch(value);

    /// <summary>A label name: not blank, no control characters, bounded.</summary>
    public static bool IsLabel(string? value)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > 100 || value is "." or "..")
        {
            return false;
        }

        foreach (var c in value)
        {
            if (char.IsControl(c))
            {
                return false;
            }
        }

        return true;
    }
}
