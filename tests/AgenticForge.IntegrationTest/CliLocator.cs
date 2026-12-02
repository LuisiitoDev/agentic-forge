using System;
using System.IO;
using System.Linq;
using System.Reflection;

namespace AgenticForge.IntegrationTest;

/// <summary>Locates the Cli build of the same configuration and target framework as this test assembly.</summary>
internal static class CliLocator
{
    public static string AssemblyPath
    {
        get
        {
            string configuration = Metadata("CliBuildConfiguration");
            string framework = Metadata("CliTargetFramework");
            return Path.GetFullPath(Path.Combine(
                AppContext.BaseDirectory,
                "../../../../../src/AgenticForge.Cli/bin",
                configuration,
                framework,
                "agentic-forge.dll"));
        }
    }

    private static string Metadata(string key) =>
        typeof(CliLocator).Assembly
            .GetCustomAttributes<AssemblyMetadataAttribute>()
            .Single(attribute => attribute.Key == key)
            .Value ?? throw new InvalidOperationException($"Assembly metadata '{key}' has no value.");
}
