using System;
using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Paths;

/// <summary>
/// The sensitive prefixes from `FORGE_SENSITIVE_PATHS` (DR-022), matched on whole segments, case-insensitively, and the
/// post-Coder re-check (DR-024; orchestrate.py:172-190, 220-229).
/// </summary>
public sealed class SensitivePaths
{
    private readonly IReadOnlyList<string> _prefixes;

    /// <summary>Parses comma or newline separated prefixes; whitespace is removed from each, then the sensitive form.</summary>
    public SensitivePaths(string? configured)
    {
        IsConfigured = !string.IsNullOrEmpty(configured);
        _prefixes = (configured ?? string.Empty)
            .Replace(',', '\n')
            .Split('\n')
            .Select(s => RepoPath.FoldOf(new string(s.Where(c => !char.IsWhiteSpace(c)).ToArray())))
            .Where(p => p.Length > 0)
            .ToList();
    }

    /// <summary>
    /// True when the setting is non-empty (orchestrate.py:449, 498). Only then are the approval's path checks made, even
    /// when no prefix survives parsing.
    /// </summary>
    public bool IsConfigured { get; }

    /// <summary>The paths under a sensitive prefix, or with `..` anywhere (D-001). Empty raw paths are skipped.</summary>
    public IReadOnlyList<string> Hits(IEnumerable<string> paths)
    {
        var hits = new List<string>();
        foreach (var raw in paths)
        {
            if (raw.Length == 0)
            {
                continue;
            }

            var path = new RepoPath(raw);
            if (path.IsTraversal || IsUnder(path.FoldedForm, _prefixes))
            {
                hits.Add(raw);
            }
        }

        return hits;
    }

    /// <summary>
    /// The changed sensitive paths that the plan did not declare: not covered by a declared sensitive path (the file itself
    /// or a directory above it), or with `..` anywhere (orchestrate.py:220-229).
    /// </summary>
    public IReadOnlyList<string> Unapproved(IEnumerable<string> changed, IEnumerable<string> declared)
    {
        var covered = Hits(declared).Select(RepoPath.FoldOf).ToList();
        var outList = new List<string>();
        foreach (var file in Hits(changed))
        {
            var path = new RepoPath(file);
            if (path.IsTraversal || !IsUnder(path.FoldedForm, covered))
            {
                outList.Add(file);
            }
        }

        return outList;
    }

    private static bool IsUnder(string folded, IEnumerable<string> prefixes) =>
        prefixes.Any(p => folded == p || folded.StartsWith(p + "/", StringComparison.Ordinal));
}
