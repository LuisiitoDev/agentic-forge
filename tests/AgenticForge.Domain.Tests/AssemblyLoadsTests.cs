using Xunit;

namespace AgenticForge.Domain.Tests;

public class AssemblyLoadsTests
{
    [Fact]
    public void AssemblyLoads()
    {
        Assert.NotNull(typeof(AgenticForge.Domain.AssemblyMarker).Assembly);
    }
}
