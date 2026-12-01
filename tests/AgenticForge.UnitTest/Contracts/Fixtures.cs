using System;
using System.IO;
using System.Linq;
using System.Text;
using AgenticForge.Domain.Contracts;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>Reads the example payloads copied from tests/AgenticForge.UnitTest/Fixtures/examples. No network, no clock.</summary>
internal static class Fixtures
{
    internal static string Read(string contract, string set, string file) =>
        File.ReadAllText(Path.Combine(Root, contract, set, file), Encoding.UTF8);

    internal static string[] FileNames(string contract, string set)
    {
        string folder = Path.Combine(Root, contract, set);
        Assert.True(Directory.Exists(folder), $"The example folder {folder} is missing.");
        return Directory.GetFiles(folder, "*.json")
            .Select(Path.GetFileName)
            .Select(name => name!)
            .OrderBy(name => name, StringComparer.Ordinal)
            .ToArray();
    }

    internal static string Describe(ContractValidation result) =>
        string.Join("; ", result.Errors.Select(error => $"{error.Location} [{error.Code}] {error.Message}"));

    internal static bool HasError(ContractValidation result, string location, string code) =>
        result.Errors.Any(error => error.Location == location && error.Code == code);

    private static string Root => Path.Combine(AppContext.BaseDirectory, "Examples");
}
