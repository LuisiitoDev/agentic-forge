using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;
using AgenticForge.Domain.Contracts;
using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>
/// ADR-0047 step 1: the canonical result comment. The JSON block completed with schema, agent and body is a valid
/// AgentResult; the engine-written YAML fence says the same thing to the readers that exist today; and those readers
/// stop at the YAML fence, so the JSON fence changes nothing for them.
/// </summary>
public sealed class ResultCommentTests
{
    public static TheoryData<string> Valid() => Data("valid");

    public static TheoryData<string> Invalid() => Data("invalid");

    [Fact]
    public void EachFixtureFolderHasExamples()
    {
        Assert.NotEmpty(ResultCommentFixtures.FileNames("valid"));
        Assert.NotEmpty(ResultCommentFixtures.FileNames("invalid"));
    }

    [Theory]
    [MemberData(nameof(Valid))]
    public void JsonBlockCompletedByTheEngineIsAValidAgentResult(string file)
    {
        string comment = ResultCommentFixtures.Read("valid", file);

        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(ResultCommentFixtures.Payload(comment));

        Assert.True(result.IsValid, string.Join("; ", result.Errors.Select(e => $"{e.Location} [{e.Code}] {e.Message}")));
    }

    [Theory]
    [MemberData(nameof(Valid))]
    public void HeadingStatusEqualsTheJsonStatus(string file)
    {
        string comment = ResultCommentFixtures.Read("valid", file);
        JsonObject block = JsonNode.Parse(ResultCommentFixtures.Fence(comment, "json"))!.AsObject();

        Assert.Equal(ResultCommentFixtures.HeadingStatus(comment), (string?)block["status"]);
    }

    [Theory]
    [MemberData(nameof(Valid))]
    public void YamlFenceAgreesWithTheJsonBlock(string file)
    {
        string comment = ResultCommentFixtures.Read("valid", file);
        JsonObject block = JsonNode.Parse(ResultCommentFixtures.Fence(comment, "json"))!.AsObject();
        IReadOnlyList<string> yaml = YamlBlock.Lines(comment);

        Assert.Equal((string?)block["status"], YamlScalars.Field(yaml, "status"));
        AssertScalar(block, yaml, "type");
        AssertScalar(block, yaml, "plan_dir");
        AssertScalar(block, yaml, "build");
        AssertScalar(block, yaml, "tests");
        AssertScalar(block, yaml, "verdict");
        AssertScalar(block, yaml, "blocking");
        AssertScalar(block, yaml, "advisory");
        if (block["tasks"] is JsonObject tasks)
        {
            foreach (KeyValuePair<string, JsonNode?> task in tasks)
            {
                Assert.Equal(task.Value!.ToString(), YamlScalars.Nested(yaml, "tasks", task.Key));
            }
        }

        if (block["paths"] is JsonArray paths)
        {
            Assert.Equal(paths.Select(p => (string?)p), YamlLists.List(yaml, "paths"));
        }
    }

    [Theory]
    [MemberData(nameof(Valid))]
    public void YamlReaderStopsBeforeTheJsonFence(string file)
    {
        string comment = ResultCommentFixtures.Read("valid", file);

        IReadOnlyList<string> yaml = YamlBlock.Lines(comment);

        Assert.DoesNotContain(yaml, line => line.Contains("contractVersion"));
        Assert.DoesNotContain(yaml, line => line.StartsWith('{'));
    }

    [Theory]
    [MemberData(nameof(Invalid))]
    public void ContractRefusesAnInvalidBlock(string file)
    {
        string comment = ResultCommentFixtures.Read("invalid", file);

        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(ResultCommentFixtures.Payload(comment));

        Assert.False(result.IsValid, $"{file} was accepted.");
    }

    private static void AssertScalar(JsonObject block, IReadOnlyList<string> yaml, string key)
    {
        if (block[key] is { } value)
        {
            Assert.Equal(value.ToString(), YamlScalars.Field(yaml, key));
        }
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
