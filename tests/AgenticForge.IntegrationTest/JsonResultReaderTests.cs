using System.Linq;
using System.Text.Json.Nodes;
using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>ADR-0047 step 4: the production reader of the JSON fence, against the example result comments.</summary>
public sealed class JsonResultReaderTests
{
    public static TheoryData<string> Valid() => Data("valid");

    public static TheoryData<string> Invalid() => Data("invalid");

    [Theory]
    [MemberData(nameof(Valid))]
    public void ReadsAValidComment(string file)
    {
        string comment = ResultCommentFixtures.Read("valid", file);

        JsonResultReading reading = JsonResultReader.Read(comment);

        Assert.True(reading.IsValid, string.Join("; ", reading.Errors.Select(e => $"{e.Location} [{e.Code}]")));
        Assert.Equal(ResultCommentFixtures.Agent(comment), reading.Agent);
        Assert.Equal(ResultCommentFixtures.HeadingStatus(comment), reading.Status);
        Assert.Equal(JsonNode.Parse(ResultCommentFixtures.Payload(comment))!.ToJsonString(), JsonNode.Parse(reading.Payload!)!.ToJsonString());
    }

    [Theory]
    [MemberData(nameof(Invalid))]
    public void RefusesAnInvalidComment(string file)
    {
        JsonResultReading reading = JsonResultReader.Read(ResultCommentFixtures.Read("invalid", file));

        Assert.False(reading.IsValid, $"{file} was accepted.");
        Assert.Null(reading.Payload);
        Assert.NotEmpty(reading.Errors);
    }

    [Fact]
    public void RefusesTwoJsonFences()
    {
        string comment = ResultCommentFixtures.Read("valid", "coder-ready.md");

        AssertRefused(comment + "\n```json\n{}\n```\n", "multiple-json-fences");
    }

    [Fact]
    public void RefusesNoJsonFence()
    {
        string comment = ResultCommentFixtures.Read("valid", "coder-ready.md");

        AssertRefused(comment.Replace("```json", "```text"), "no-json-fence");
    }

    [Fact]
    public void RefusesMalformedJson()
    {
        AssertRefused("## Coder result: ready-for-review\n\n```json\n{\"contractVersion\": \n```\n", "invalid-json");
    }

    [Fact]
    public void RefusesAJsonFenceThatIsNotAnObject()
    {
        AssertRefused("## Coder result: ready-for-review\n\n```json\n[1]\n```\n", "invalid-json");
    }

    [Fact]
    public void RefusesADuplicateKey()
    {
        string comment = ResultCommentFixtures.Read("valid", "coder-ready.md");

        AssertRefused(comment.Replace("\"build\":\"passed\"", "\"build\":\"passed\",\"build\":\"failed\""), "invalid-json");
    }

    [Fact]
    public void RefusesAnUnclosedFence()
    {
        AssertRefused("## Coder result: ready-for-review\n\n```json\n{}\n", "unclosed-fence");
    }

    [Fact]
    public void RefusesABlockThatSetsAnEngineField()
    {
        string comment = ResultCommentFixtures.Read("valid", "coder-ready.md");

        AssertRefused(comment.Replace("{\"contractVersion\":\"1.0\",", "{\"contractVersion\":\"1.0\",\"agent\":\"reviewer\","), "engine-field");
    }

    [Fact]
    public void RefusesAHeadingStatusThatDiffersFromTheBlock()
    {
        string comment = ResultCommentFixtures.Read("valid", "coder-ready.md");

        AssertRefused(comment.Replace("## Coder result: ready-for-review", "## Coder result: blocked"), "status-mismatch");
    }

    [Fact]
    public void RefusesACommentWithoutAHeading()
    {
        AssertRefused("```json\n{}\n```\n", "no-heading");
    }

    [Fact]
    public void RefusesAnEmptyComment()
    {
        AssertRefused(string.Empty, "empty-comment");
        AssertRefused(null, "empty-comment");
    }

    [Fact]
    public void ReadsACommentWithWindowsLineEndings()
    {
        string comment = ResultCommentFixtures.Read("valid", "coder-ready.md").Replace("\n", "\r\n");

        Assert.True(JsonResultReader.Read(comment).IsValid);
    }

    private static void AssertRefused(string? comment, string code)
    {
        JsonResultReading reading = JsonResultReader.Read(comment);

        Assert.False(reading.IsValid);
        Assert.Null(reading.Payload);
        Assert.Contains(reading.Errors, e => e.Code == code);
    }

    private static TheoryData<string> Data(string set)
    {
        TheoryData<string> data = new();
        foreach (string file in ResultCommentFixtures.FileNames(set))
        {
            data.Add(file);
        }

        return data;
    }
}
