using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace AgenticForge.Domain.Guard;

/// <summary>
/// Finds credentials in what an agent produced (guard.py `find_secrets`, ADR-0026). It reports the kind of secret, never
/// the value, so nothing it returns can leak one.
/// </summary>
public static class SecretScanner
{
    /// <summary>The kind reported when one of the engine's own literal values is found.</summary>
    public const string EngineToken = "a token the engine holds";

    private const int MinLiteralLength = 8;

    // Python's \b is Unicode aware: a word character is a letter, a digit or "_". The lookarounds below say the same, so
    // that .NET's \w (which also counts combining marks) cannot change the result.
    private const string NotWordBefore = @"(?<![\p{L}\p{N}_])";
    private const string NotWordAfter = @"(?![\p{L}\p{N}_])";

    private static readonly TimeSpan Timeout = TimeSpan.FromSeconds(1);

    private static readonly (string Kind, Regex Pattern)[] Patterns =
    [
        ("an Anthropic key or token", Make(@"sk-ant-[A-Za-z0-9_-]{20,}")),
        ("a GitHub token", Make(NotWordBefore + @"gh[pousr]_[A-Za-z0-9]{30,}")),
        ("a GitHub token", Make(NotWordBefore + @"github_pat_[A-Za-z0-9_]{30,}")),
        ("a private key", Make(@"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
        ("an AWS access key", Make(NotWordBefore + @"AKIA[0-9A-Z]{16}" + NotWordAfter)),
        ("a Slack token", Make(NotWordBefore + @"xox[abprs]-[A-Za-z0-9-]{20,}")),
    ];

    /// <summary>
    /// The kinds of secret found, in pattern order, each once. <paramref name="literals"/> are exact values the engine itself
    /// holds; one of at least 8 code points found in the text adds <see cref="EngineToken"/>. Null text counts as empty.
    /// </summary>
    public static IReadOnlyList<string> Find(string? text, IEnumerable<string?>? literals = null)
    {
        string haystack = text ?? string.Empty;
        List<string> found = [];
        foreach ((string kind, Regex pattern) in Patterns)
        {
            if (pattern.IsMatch(haystack) && !found.Contains(kind))
            {
                found.Add(kind);
            }
        }

        foreach (string? value in literals ?? [])
        {
            if (!string.IsNullOrEmpty(value)
                && value.EnumerateRunes().Count() >= MinLiteralLength
                && haystack.Contains(value, StringComparison.Ordinal)
                && !found.Contains(EngineToken))
            {
                found.Add(EngineToken);
            }
        }

        return found;
    }

    private static Regex Make(string pattern) => new(pattern, RegexOptions.CultureInvariant, Timeout);
}
