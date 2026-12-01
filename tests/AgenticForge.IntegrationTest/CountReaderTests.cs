using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class CountReaderTests
{
    [Theory]
    [InlineData("0")]
    [InlineData("3")]
    [InlineData("00003")]
    [InlineData("12")]
    public void ReadAcceptsDigitStringsAndPreservesText(string raw)
    {
        CountReading result = CountReader.Read(raw);

        Assert.False(result.IsRefused);
        Assert.Equal(raw, result.Digits);
    }

    [Theory]
    [InlineData("3 ")]
    [InlineData(" 3")]
    [InlineData("\"3\"")]
    [InlineData("-1")]
    [InlineData("x1")]
    [InlineData("3.0")]
    [InlineData("1e3")]
    [InlineData("")]
    public void ReadRefusesAnythingOutsideDigitStrings(string raw)
    {
        CountReading result = CountReader.Read(raw);

        Assert.True(result.IsRefused);
        Assert.Equal(CountReader.CountNotInteger, result.RefusalCode);
    }

    [Fact]
    public void ReadRefusesNull()
    {
        CountReading result = CountReader.Read(null);

        Assert.True(result.IsRefused);
        Assert.Equal(CountReader.CountNotInteger, result.RefusalCode);
    }
}
