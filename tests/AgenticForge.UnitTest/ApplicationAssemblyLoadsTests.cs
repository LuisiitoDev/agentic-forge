using Xunit;

namespace AgenticForge.UnitTest;

public class ApplicationAssemblyLoadsTests
{
    [Fact]
    public void AssemblyLoads()
    {
        Assert.NotNull(typeof(AgenticForge.Application.AssemblyMarker).Assembly);
    }
}
