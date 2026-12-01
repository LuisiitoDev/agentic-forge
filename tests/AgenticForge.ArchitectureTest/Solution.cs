using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Xml.Linq;

namespace AgenticForge.ArchitectureTest;

/// <summary>Facts about the solution that the architecture rules read: the repository root and the declared project graph.</summary>
internal static class Solution
{
    public const string Domain = "AgenticForge.Domain";
    public const string Application = "AgenticForge.Application";
    /// <summary>The contracts are a namespace of Domain (ADR-0037), not a project.</summary>
    public const string ContractsNamespace = "AgenticForge.Domain.Contracts";
    public const string Infrastructure = "AgenticForge.Infrastructure";
    public const string Cli = "AgenticForge.Cli";

    public static readonly string[] SourceProjects = [Domain, Application, Infrastructure, Cli];

    public static string Root { get; } = FindRoot();

    private static string FindRoot()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, "AgenticForge.slnx")))
        {
            dir = dir.Parent;
        }

        return dir?.FullName ?? throw new InvalidOperationException("AgenticForge.slnx was not found above the test assembly.");
    }

    /// <summary>Project references declared in each source project's csproj (the graph MSBuild sees).</summary>
    public static IReadOnlyDictionary<string, IReadOnlySet<string>> DeclaredReferences()
    {
        var graph = new Dictionary<string, IReadOnlySet<string>>();
        foreach (var project in SourceProjects)
        {
            var path = Path.Combine(Root, "src", project, project + ".csproj");
            var doc = XDocument.Load(path);
            var refs = doc.Descendants("ProjectReference")
                .Select(e => (string?)e.Attribute("Include") ?? string.Empty)
                .Select(p => Path.GetFileNameWithoutExtension(p.Replace('\\', '/')))
                .Where(n => n.Length > 0)
                .ToHashSet(StringComparer.Ordinal);
            graph[project] = refs;
        }

        return graph;
    }

    /// <summary>Assembly references that compiled code actually uses (the compiler drops unused ones).</summary>
    public static IReadOnlySet<string> UsedReferences(Assembly assembly) =>
        assembly.GetReferencedAssemblies()
            .Select(a => a.Name ?? string.Empty)
            .Where(n => n.StartsWith("AgenticForge.", StringComparison.Ordinal))
            .ToHashSet(StringComparer.Ordinal);

    public static Assembly Load(string project) => project switch
    {
        Domain => typeof(AgenticForge.Domain.AssemblyMarker).Assembly,
        Application => typeof(AgenticForge.Application.AssemblyMarker).Assembly,
        Infrastructure => typeof(AgenticForge.Infrastructure.AssemblyMarker).Assembly,
        Cli => Assembly.Load("agentic-forge"),
        _ => throw new ArgumentOutOfRangeException(nameof(project), project, "unknown project"),
    };
}
