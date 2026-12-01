using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using NetArchTest.Rules;
using Xunit;

namespace AgenticForge.Architecture.Tests;

/// <summary>AR-06: no provider, GitHub or serialization type in Domain; none in the public surface of Application.</summary>
public class PublicSurfaceTests
{
    /// <summary>Namespaces no inner layer may depend on. One list, one place.</summary>
    private static readonly string[] ProviderNamespaces =
    [
        "Octokit",
        "Claude",
        "Anthropic",
        "System.Text.Json",
        "Newtonsoft",
        "System.Diagnostics.Process",
    ];

    private static readonly string[] OuterLayers = [Solution.Contracts, Solution.Infrastructure, Solution.Cli];

    [Fact]
    public void AR06DomainDependsOnNoProviderOrSerializationType()
    {
        var result = Types.InAssembly(Solution.Load(Solution.Domain))
            .ShouldNot().HaveDependencyOnAny(ProviderNamespaces.Concat(OuterLayers).Append(Solution.Application).ToArray())
            .GetResult();
        Assert.True(result.IsSuccessful, "AR-06 Domain: " + string.Join(", ", result.FailingTypes?.Select(t => t.FullName ?? string.Empty) ?? []));
    }

    [Fact]
    public void AR06ApplicationDependsOnNoProviderType()
    {
        var result = Types.InAssembly(Solution.Load(Solution.Application))
            .ShouldNot().HaveDependencyOnAny(ProviderNamespaces.Concat(OuterLayers).ToArray())
            .GetResult();
        Assert.True(result.IsSuccessful, "AR-06 Application: " + string.Join(", ", result.FailingTypes?.Select(t => t.FullName ?? string.Empty) ?? []));
    }

    [Theory]
    [InlineData(Solution.Domain)]
    [InlineData(Solution.Application)]
    public void AR06PublicSignaturesCarryNoForbiddenType(string project)
    {
        var offenders = new List<string>();
        foreach (var type in Solution.Load(project).GetExportedTypes())
        {
            foreach (var member in type.GetMembers(BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly))
            {
                foreach (var used in TypesInSignature(member))
                {
                    var ns = used.Namespace ?? string.Empty;
                    if (ProviderNamespaces.Concat(OuterLayers).Any(f => ns == f || ns.StartsWith(f + ".", StringComparison.Ordinal)))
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
