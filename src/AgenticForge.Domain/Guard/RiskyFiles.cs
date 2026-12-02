using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace AgenticForge.Domain.Guard;

/// <summary>
/// The files whose change deserves a human look whatever the plan said: dependencies, build and CI definitions, hooks and
/// scripts (guard.py `risky_files`, ADR-0026). Matching is case-sensitive, as in the original.
/// </summary>
public static class RiskyFiles
{
    private static readonly TimeSpan Timeout = TimeSpan.FromSeconds(1);

    // Python's `$` also matches before a final newline, and so does .NET's, so the patterns are kept as written.
    private static readonly Regex[] Patterns =
    [
        Make(@"(^|/)(package(-lock)?\.json|yarn\.lock|pnpm-lock\.yaml|npm-shrinkwrap\.json|\.npmrc|\.yarnrc(\.yml)?)$"),
        Make(@"(^|/)(requirements[^/]*\.txt|Pipfile(\.lock)?|pyproject\.toml|poetry\.lock|setup\.py|setup\.cfg|tox\.ini)$"),
        Make(@"(^|/)(NuGet\.config|Directory\.(Build|Packages)\.(props|targets)|global\.json|packages\.lock\.json)$"),
        Make(@"\.(csproj|vbproj|fsproj|sln|props|targets)$"),
        Make(@"(^|/)(Dockerfile[^/]*|docker-compose[^/]*\.ya?ml|Makefile|makefile|Jenkinsfile|\.gitlab-ci\.yml|azure-pipelines\.ya?ml)$"),
        Make(@"(^|/)(go\.(mod|sum)|Cargo\.(toml|lock)|pom\.xml|build\.gradle(\.kts)?|Gemfile(\.lock)?|composer\.(json|lock))$"),
        Make(@"(^|/)(\.husky|\.githooks|\.devcontainer|\.vscode)/"),
        Make(@"(^|/)(CODEOWNERS|\.gitmodules|\.gitattributes)$"),
        Make(@"\.(sh|bash|ps1|bat|cmd)$"),
    ];

    /// <summary>The paths a human should look at twice, in input order. Empty paths are skipped.</summary>
    public static IReadOnlyList<string> Select(IEnumerable<string> paths)
    {
        ArgumentNullException.ThrowIfNull(paths);
        return paths.Where(p => !string.IsNullOrEmpty(p) && Patterns.Any(r => r.IsMatch(p))).ToList();
    }

    private static Regex Make(string pattern) => new(pattern, RegexOptions.CultureInvariant, Timeout);
}
