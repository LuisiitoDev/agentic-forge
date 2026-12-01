using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using NetArchTest.Rules;
using Xunit;

namespace AgenticForge.ArchitectureTest;

/// <summary>AR-03 and AR-06: what the Domain and its contracts may depend on, and what the public surface exposes.</summary>
public class PublicSurfaceTests
{
    /// <summary>Namespaces no inner layer may depend on. One list, one place.</summary>
    private static readonly string[] ProviderNamespaces =
    [
        "Octokit",
        "Claude",
        "Anthropic",
        "Newtonsoft",
        "System.Diagnostics.Process",
    ];

    /// <summary>The platform JSON parser. Domain may use it only inside the contracts namespace (ADR-0037).</summary>
    private const string JsonNamespace = "System.Text.Json";

    /// <summary>The Domain's decision namespaces. The contracts must not depend on them (AR-03).</summary>
    private static readonly string[] DecisionNamespaces =
    [
        "AgenticForge.Domain.Workflow",
        "AgenticForge.Domain.Approval",
        "AgenticForge.Domain.Paths",
    ];

    private static readonly string[] OuterLayers = [Solution.Infrastructure, Solution.Cli];

    [Fact]
    public void AR03ContractsDependOnNoDecisionOrOuterLayerType()
    {
        var result = Types.InAssembly(Solution.Load(Solution.Domain))
            .That().ResideInNamespace(Solution.ContractsNamespace)
            .ShouldNot().HaveDependencyOnAny(
                ProviderNamespaces.Concat(DecisionNamespaces).Concat(OuterLayers).Append(Solution.Application).ToArray())
            .GetResult();
        Assert.True(result.IsSuccessful, "AR-03 contracts: " + string.Join(", ", result.FailingTypes?.Select(t => t.FullName ?? string.Empty) ?? []));
    }

    [Fact]
    public void AR06DomainOutsideContractsDependsOnNoProviderOrJsonType()
    {
        var result = Types.InAssembly(Solution.Load(Solution.Domain))
            .That().DoNotResideInNamespace(Solution.ContractsNamespace)
            .ShouldNot().HaveDependencyOnAny(
                ProviderNamespaces.Append(JsonNamespace).Concat(OuterLayers).Append(Solution.Application).ToArray())
            .GetResult();
        Assert.True(result.IsSuccessful, "AR-06 Domain: " + string.Join(", ", result.FailingTypes?.Select(t => t.FullName ?? string.Empty) ?? []));
    }

    [Fact]
    public void AR06ApplicationDependsOnNoProviderTypeOrContracts()
    {
        var result = Types.InAssembly(Solution.Load(Solution.Application))
            .ShouldNot().HaveDependencyOnAny(
                ProviderNamespaces.Append(JsonNamespace).Concat(OuterLayers).Append(Solution.ContractsNamespace).ToArray())
            .GetResult();
        Assert.True(result.IsSuccessful, "AR-06 Application: " + string.Join(", ", result.FailingTypes?.Select(t => t.FullName ?? string.Empty) ?? []));
    }

    [Theory]
    [InlineData(Solution.Domain)]
    [InlineData(Solution.Application)]
    public void AR06PublicSignaturesCarryNoForbiddenType(string project)
    {
        // Domain's public surface may carry its own contract types, but never a JSON type. Application may carry neither.
        string[] forbidden = project == Solution.Application
            ? ProviderNamespaces.Append(JsonNamespace).Concat(OuterLayers).Append(Solution.ContractsNamespace).ToArray()
            : ProviderNamespaces.Append(JsonNamespace).Concat(OuterLayers).ToArray();

        var offenders = new List<string>();
        foreach (var type in Solution.Load(project).GetExportedTypes())
        {
            foreach (var member in type.GetMembers(BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly))
            {
                foreach (var used in TypesInSignature(member))
                {
                    var ns = used.Namespace ?? string.Empty;
                    if (forbidden.Any(f => ns == f || ns.StartsWith(f + ".", StringComparison.Ordinal)))
                    {
                        offenders.Add($"{type.FullName}.{member.Name} uses {used.FullName}");
                    }
                }
            }
        }

        Assert.True(offenders.Count == 0, "AR-06 public surface of " + project + ": " + string.Join("; ", offenders));
    }

    private static IEnumerable<Type> TypesInSignature(MemberInfo member)
    {
        IEnumerable<Type> Expand(Type t) =>
            t.IsGenericType ? t.GetGenericArguments().SelectMany(Expand).Append(t.GetGenericTypeDefinition())
            : t.HasElementType ? Expand(t.GetElementType()!)
            : [t];

        return member switch
        {
            MethodBase m => m.GetParameters().Select(p => p.ParameterType)
                .Concat(m is MethodInfo mi ? [mi.ReturnType] : []).SelectMany(Expand),
            PropertyInfo p => Expand(p.PropertyType),
            FieldInfo f => Expand(f.FieldType),
            EventInfo e when e.EventHandlerType is not null => Expand(e.EventHandlerType),
            _ => [],
        };
    }
}
