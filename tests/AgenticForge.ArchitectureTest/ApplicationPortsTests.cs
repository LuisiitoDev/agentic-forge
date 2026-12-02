using System.Linq;
using NetArchTest.Rules;
using Xunit;

namespace AgenticForge.ArchitectureTest;

/// <summary>ADR-0046: the Application ports are interfaces in one namespace, and Application holds no adapter of them.</summary>
public class ApplicationPortsTests
{
    private const string PortsNamespace = "AgenticForge.Application.Ports";

    [Fact]
    public void PortInterfacesLiveInThePortsNamespace()
    {
        var result = Types.InAssembly(Solution.Load(Solution.Application))
            .That().AreInterfaces()
            .Should().ResideInNamespace(PortsNamespace)
            .GetResult();
        Assert.True(result.IsSuccessful, "Interfaces outside Ports: " + string.Join(", ", result.FailingTypes?.Select(t => t.FullName ?? string.Empty) ?? []));
    }

    [Fact]
    public void ApplicationImplementsNoPort()
    {
        // The adapters belong to Infrastructure.
        var assembly = Solution.Load(Solution.Application);
        var ports = assembly.GetTypes().Where(t => t.IsInterface).ToArray();
        var implementers = assembly.GetTypes()
            .Where(t => t.IsClass && ports.Any(p => p.IsAssignableFrom(t)))
            .Select(t => t.FullName ?? string.Empty)
            .ToArray();
        Assert.True(implementers.Length == 0, "Application implements a port: " + string.Join(", ", implementers));
    }
}
