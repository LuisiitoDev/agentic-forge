using System;

namespace AgenticForge.Domain.Paths;

/// <summary>
/// A repository path as a changed file or a declared path, with the two normalised forms the orchestrator uses (DR-020)
/// and the traversal rule (DR-021, D-001).
/// </summary>
/// <remarks>
/// The scope form (orchestrate.py:213-217) trims whitespace, removes one leading `./`, then all leading and trailing `/`,
/// and keeps case. The sensitive form (orchestrate.py:160-169) lowercases, removes one leading `./`, one leading `/` and
/// one trailing `/`, and does not trim. The two forms are kept because the Python keeps them (spec Q-2, Q-5).
/// </remarks>
public readonly record struct RepoPath(string Raw)
{
    /// <summary>The scope form, compared case-sensitively against approved paths.</summary>
    public string ScopeForm => ScopeOf(Raw);

    /// <summary>The sensitive form, compared case-insensitively against sensitive prefixes.</summary>
    public string FoldedForm => FoldOf(Raw);

    /// <summary>
    /// True when the path contains `..` anywhere (D-001). The Python checks only a whole `..` segment
    /// (orchestrate.py:185, 202-203); the validator checks any `..` (validate_changes.py:44).
    /// </summary>
    public bool IsTraversal => Raw.Contains("..", StringComparison.Ordinal);

    public static string ScopeOf(string raw)
    {
        var s = raw.Trim();
        if (s.StartsWith("./", StringComparison.Ordinal))
        {
            s = s[2..];
        }

        return s.TrimStart('/').TrimEnd('/');
    }

    public static string FoldOf(string raw)
    {
        var s = raw.ToLowerInvariant();
        if (s.StartsWith("./", StringComparison.Ordinal))
        {
            s = s[2..];
        }

        if (s.StartsWith('/'))
        {
            s = s[1..];
        }

        if (s.EndsWith('/'))
        {
            s = s[..^1];
        }

        return s;
    }
}
