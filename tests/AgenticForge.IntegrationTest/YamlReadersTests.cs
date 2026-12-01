using System.Collections.Generic;
using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class YamlReadersTests
{
    private static readonly string[] PlannerPaths = ["src/app", "infra"];
    private static readonly string[] CrLfLines = ["status: ready\r"];
    private static readonly string[] QuotedStatusLines = ["status: \"complete\""];
    private static readonly string[] FlowListLines = ["paths: [\"a,b\", c]"];
    private static readonly string[] FlowListExpected = ["\"a", "b\"", "c"];
    private static readonly string[] MissingLines = ["other: value"];
    private static readonly string[] UnterminatedLines = ["status: pending", "paths:", "  - src/a"];

    [Fact]
    public void PlannerBodyReadsStatusTasksAndBlockPaths()
    {
        string body = "Before\n```yaml\nstatus: ready-for-review\ntasks:\n  app: 1\n  infra: 2\npaths:\n  - src/app\n  - infra\n```\nAfter";

        IReadOnlyList<string> lines = YamlBlock.Lines(body);

        Assert.Equal("ready-for-review", YamlScalars.Field(lines, "status"));
        Assert.Equal("1", YamlScalars.Nested(lines, "tasks", "app"));
        Assert.Equal("2", YamlScalars.Nested(lines, "tasks", "infra"));
        Assert.Equal(PlannerPaths, YamlLists.List(lines, "paths"));
    }

    [Fact]
    public void CrLfBlockKeepsCarriageReturnInFieldValue()
    {
        IReadOnlyList<string> lines = YamlBlock.Lines("```yaml\r\nstatus: ready\r\n```");

        Assert.Equal(CrLfLines, lines);
        Assert.Equal("ready\r", YamlScalars.Field(lines, "status"));
    }

    [Fact]
    public void FieldRemovesQuotesFromQuotedStatus()
    {
        Assert.Equal("complete", YamlScalars.Field(QuotedStatusLines, "status"));
    }

    [Theory]
    [InlineData("tasks:\n  infra: 2   ", "tasks", "infra", "2   ")]
    [InlineData("tasks:\n  app: 3  # note", "tasks", "app", "3")]
    [InlineData("tasks: # c\n  app: 3", "tasks", "app", "")]
    [InlineData("tasks:\n  group:\n    app: first\n  app: second", "tasks", "app", "first")]
    public void NestedMatchesPythonBehavior(string source, string parent, string key, string expected)
    {
        Assert.Equal(expected, YamlScalars.Nested(source.Split('\n'), parent, key));
    }

    [Fact]
    public void FlowListSplitsQuotedComma()
    {
        Assert.Equal(FlowListExpected, YamlLists.List(FlowListLines, "paths"));
    }

    [Theory]
    [InlineData("paths: src/a")]
    [InlineData("paths:\n  child: value")]
    public void ListReturnsNullForNonListValues(string source)
    {
        Assert.Null(YamlLists.List(source.Split('\n'), "paths"));
    }

    [Fact]
    public void AbsentKeysReturnEmptyValues()
    {
        IReadOnlyList<string> lines = MissingLines;

        Assert.Equal("", YamlScalars.Field(lines, "missing"));
        Assert.Equal("", YamlScalars.Nested(lines, "tasks", "app"));
        Assert.Empty(YamlLists.List(lines, "missing")!);
    }

    [Fact]
    public void UnterminatedFenceRunsToEnd()
    {
        Assert.Equal(
            UnterminatedLines,
            YamlBlock.Lines("intro\n```yaml\nstatus: pending\npaths:\n  - src/a"));
    }

    [Fact]
    public void NullBodyReturnsEmptyLines()
    {
        Assert.Empty(YamlBlock.Lines(null));
    }
}
