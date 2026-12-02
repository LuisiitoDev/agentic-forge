using System.Linq;
using AgenticForge.Application.Ports;
using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>ADR-0047: the Application port over the JSON reader, against the example result comments.</summary>
public sealed class JsonAgentResultReaderTests
{
    private readonly JsonAgentResultReader _reader = new();

    public static TheoryData<string> Valid() => Data("valid");

    public static TheoryData<string> Invalid() => Data("invalid");

    [Theory]
    [MemberData(nameof(Valid))]
    public void MapsAValidComment(string file)
    {
        string comment = ResultCommentFixtures.Read("valid", file);

        AgentResultReading reading = _reader.Read(comment);

        Assert.True(reading.IsValid, string.Join("; ", reading.Refusals.Select(r => r.Code)));
        Assert.Equal(ResultCommentFixtures.Agent(comment), reading.Agent);
        Assert.Equal(ResultCommentFixtures.HeadingStatus(comment), reading.Status);
        Assert.NotNull(reading.Payload);
        Assert.Empty(reading.Refusals);
        Assert.Equal(reading.Agent == "planner", reading.Plan is not null);
    }

    [Theory]
    [MemberData(nameof(Invalid))]
    public void MapsAnInvalidComment(string file)
    {
        AgentResultReading reading = _reader.Read(ResultCommentFixtures.Read("invalid", file));

        Assert.False(reading.IsValid);
        Assert.Null(reading.Payload);
        Assert.Null(reading.Plan);
        Assert.All(reading.Refusals, r => Assert.False(string.IsNullOrEmpty(r.Code)));
    }

    [Fact]
    public void BuildsThePlanSummaryOfAPlanner()
    {
        AgentResultReading reading = _reader.Read(ResultCommentFixtures.Read("valid", "planner-ready.md"));

        Assert.NotNull(reading.Plan);
        Assert.Equal(["src/a.cs", "docs/plan"], reading.Plan.Paths);
        Assert.Equal("3", reading.Plan.AppTasks);
        Assert.Equal(string.Empty, reading.Plan.InfraTasks);
    }

    [Fact]
    public void ReadsTheInfraCount()
    {
        AgentResultReading reading = _reader.Read(Planner("\"tasks\":{\"app\":2,\"infra\":1},\"paths\":[\"src/a.cs\"]"));

        Assert.Equal("2", reading.Plan!.AppTasks);
        Assert.Equal("1", reading.Plan.InfraTasks);
    }

    [Fact]
    public void KeepsAnEmptyPathList()
    {
        AgentResultReading reading = _reader.Read(Planner("\"tasks\":{\"app\":0},\"paths\":[]", "needs-clarification"));

        Assert.True(reading.IsValid);
        Assert.Empty(reading.Plan!.Paths!);
    }

    [Fact]
    public void RefusesAPlannerWithoutPaths()
    {
        AgentResultReading reading = _reader.Read(Planner("\"tasks\":{\"app\":0}", "needs-clarification"));

        Assert.False(reading.IsValid);
        Assert.Null(reading.Plan);
    }

    [Theory]
    [InlineData("\"app\":\"3\"")]
    [InlineData("\"app\":3.5")]
    [InlineData("\"app\":-1")]
    [InlineData("\"app\":3.0")]
    public void RefusesNonIntegerCounts(string app)
    {
        AgentResultReading reading = _reader.Read(Planner("\"tasks\":{" + app + "},\"paths\":[\"src/a.cs\"]"));

        Assert.False(reading.IsValid);
        Assert.Null(reading.Payload);
        Assert.Null(reading.Plan);
        Assert.NotEmpty(reading.Refusals);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("not a result")]
    [InlineData("## Planner result: ready-for-review\n\n```json\n{\"a\": \n```\n")]
    public void NeverThrowsOnMalformedInput(string? comment)
    {
        AgentResultReading reading = _reader.Read(comment);

        Assert.False(reading.IsValid);
        Assert.NotEmpty(reading.Refusals);
    }

    private static string Planner(string fields, string status = "ready-for-review") =>
        $"## Planner result: {status}\n\n```json\n{{\"contractVersion\":\"1.0\",\"status\":\"{status}\",\"type\":\"feature\",\"plan_dir\":\".forge/requests/12/\",{fields}}}\n```\n\n### Summary\nx\n";

    private static TheoryData<string> Data(string set)
    {
        TheoryData<string> data = [];
        foreach (string file in ResultCommentFixtures.FileNames(set))
        {
            data.Add(file);
        }

        return data;
    }
}
