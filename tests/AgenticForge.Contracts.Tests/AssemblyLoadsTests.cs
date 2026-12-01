using Xunit;

namespace AgenticForge.Contracts.Tests;

public class AssemblyLoadsTests
{
    [Fact]
    public void AssemblyLoads()
    {
        Assert.NotNull(typeof(AgenticForge.Contracts.AssemblyMarker).Assembly);
    }
}
