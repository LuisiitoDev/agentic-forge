using System.Collections.Generic;
using System.Linq;
using Xunit;

namespace AgenticForge.Architecture.Tests;

/// <summary>AR-01 to AR-04 and AR-07: who may reference whom. Both the declared project references and the used assembly references are checked.</summary>
public class ReferenceRulesTests
{
    private static void AssertOnly(string project, params string[] allowed)
    {
        var declared = Solution.DeclaredReferences()[project];
        var used = Solution.UsedReferences(Solution.Load(project));
        var forbiddenDeclared = declared.Except(allowed).ToList();
        var forbiddenUsed = used.Except(allowed).Except([project]).ToList();
        Assert.True(forbiddenDeclared.Count == 0, $"{project} declares forbidden project references: {string.Join(", ", forbiddenDeclared)}");
        Assert.True(forbiddenUsed.Count == 0, $"{project} uses forbidden assemblies: {string.Join(", ", forbiddenUsed)}");
    }

    [Fact]
    public void AR01DomainReferencesNothingOfOurs() => AssertOnly(Solution.Domain);

    [Fact]
    public void AR02ApplicationReferencesOnlyDomain() => AssertOnly(Solution.Application, Solution.Domain);

    [Fact]
    public void AR03ContractsReferencesNothingOfOurs() => AssertOnly(Solution.Contracts);

    [Fact]
    public void AR04InfrastructureDoesNotReferenceCli() =>
        AssertOnly(Solution.Infrastructure, Solution.Application, Solution.Domain, Solution.Contracts);

    [Fact]
    public void AR07CliReferencesOnlyInfrastructureAndApplication() =>
        AssertOnly(Solution.Cli, Solution.Infrastructure, Solution.Application);

    [Fact]
    public void AR07AllSourceProjectsAreKnown()
    {
        var onDisk = System.IO.Directory.GetDirectories(System.IO.Path.Combine(Solution.Root, "src"))
            .Select(System.IO.Path.GetFileName)
            .OrderBy(n => n, System.StringComparer.Ordinal);
        Assert.Equal(Solution.SourceProjects.OrderBy(n => n, System.StringComparer.Ordinal), onDisk);
    }
}
