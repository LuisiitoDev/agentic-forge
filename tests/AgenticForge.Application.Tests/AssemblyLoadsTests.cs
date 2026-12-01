using Xunit;

namespace AgenticForge.Application.Tests;

public class AssemblyLoadsTests
{
    [Fact]
    public void AssemblyLoads()
    {
        Assert.NotNull(typeof(AgenticForge.Application.AssemblyMarker).Assembly);
    }
}
