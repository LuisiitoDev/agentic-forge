using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Paths;

/// <summary>
/// The scope check (DR-023): every changed file must be inside an approved path or under the plan's own folder
/// (orchestrate.py:193-210, ADR-0030). Case-sensitive, on whole segments.
/// </summary>
public sealed class PathScope
{
    private readonly IReadOnlyList<string> _prefixes;
    private readonly string _requestFolder;

    private PathScope(IReadOnlyList<string> prefixes, string requestFolder)
    {
        _prefixes = prefixes;
        _requestFolder = requestFolder;
    }

    /// <summary>The approved paths of the plan, and the request number that names its folder `.forge/requests/<issue>/`.</summary>
    public static PathScope Of(IEnumerable<string> approvedPaths, string issue) =>
        new(
            approvedPaths
                .Where(a => a.Length > 0)
                .Select(RepoPath.ScopeOf)
                .Where(p => p.Length > 0)
                .ToList(),
            $".forge/requests/{issue}/");

    /// <summary>The changed files outside the scope, in input order. An empty path is a violation.</summary>
    public IReadOnlyList<string> Violations(IEnumerable<string> changedFiles)
    {
        var bad = new List<string>();
        foreach (var file in changedFiles)
        {
            var path = new RepoPath(file);
            if (path.IsTraversal)
            {
                bad.Add(file);
                continue;
            }

            var scope = path.ScopeForm;
            if (scope.StartsWith(_requestFolder, System.StringComparison.Ordinal))
            {
                continue;
            }

            if (_prefixes.Any(p => scope == p || scope.StartsWith(p + "/", System.StringComparison.Ordinal)))
            {
                continue;
            }

            bad.Add(file);
        }

        return bad;
    }
}
