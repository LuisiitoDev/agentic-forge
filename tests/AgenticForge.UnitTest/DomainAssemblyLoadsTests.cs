using Xunit;

namespace AgenticForge.UnitTest;

public class DomainAssemblyLoadsTests
{
    [Fact]
    public void AssemblyLoads()
    {
        Assert.NotNull(typeof(AgenticForge.Domain.AssemblyMarker).Assembly);
    }
}
