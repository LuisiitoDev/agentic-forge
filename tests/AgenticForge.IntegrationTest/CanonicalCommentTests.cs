using System;
using System.Linq;
using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>ME-67: the cases of the canonical comment that the generated parity corpus cannot carry.</summary>
public sealed class CanonicalCommentTests
{
    private static string Plan(string block) => $"## Planner result: ready-for-review\n\n```json\n{block}\n```\n\nBody\n";

    [Fact]
    public void ARejectedResultNeverHasAComment()
    {
        CanonicalCommentResult result = CanonicalComment.Build("nothing", "planner");

        Assert.False(result.IsAccepted);
        Assert.Null(result.Comment);
        Assert.Equal(["the result does not start with a result heading"], result.Reasons);
    }

    [Fact]
    public void TheValidFixturesAreRebuiltWithTheYamlTheLegacyReadersExpect()
    {
        foreach (string file in ResultCommentFixtures.FileNames("valid"))
        {
            string text = ResultCommentFixtures.Read("valid", file).TrimEnd('\n');

            CanonicalCommentResult result = CanonicalComment.Build(text, ResultCommentFixtures.Agent(text));

            Assert.True(result.IsAccepted, file + ": " + string.Join(" | ", result.Reasons));
            Assert.StartsWith(text.Split('\n')[0] + "\n\n```yaml\nstatus: ", result.Comment, StringComparison.Ordinal);
            Assert.EndsWith("\n", result.Comment, StringComparison.Ordinal);
        }
    }

    [Fact]
    public void ALoneSurrogateInAPathIsRefused()
    {
        // Python's json accepts "\ud800" and the safe-character rule refuses it (category Cs); .NET's parser refuses it as
        // invalid JSON. Either way nothing is published, only the reason differs (a documented quirk).
        CanonicalCommentResult result = CanonicalComment.Build(
            Plan("{\"contractVersion\":\"1.0\",\"status\":\"ready-for-review\",\"tasks\":{\"app\":1},\"paths\":[\"src/a\\ud800b\"]}"),
            "planner");

        Assert.False(result.IsAccepted);
        Assert.NotEmpty(result.Reasons);
    }

    [Fact]
    public void AJsonBlockNestedBeyondTheParserDepthIsRefused()
    {
        string deep = new string('[', 200) + new string(']', 200);

        CanonicalCommentResult result = CanonicalComment.Build(Plan(deep), "planner");

        Assert.False(result.IsAccepted);
        Assert.Equal(["the json block is not valid JSON"], result.Reasons);
    }

    [Fact]
    public void ThePlanCommitCheckComesFirstAndIsTheOnlyReason()
    {
        CanonicalCommentResult result = CanonicalComment.Build("not a result\nPlan commit: x", "planner");

        Assert.Equal(["the result contains a 'Plan commit:' line, which only the engine writes"], result.Reasons);
    }

    [Fact]
    public void TheCanonicalJsonHoldsOnlyKnownKeysInSchemaOrder()
    {
        CanonicalCommentResult result = CanonicalComment.Build(
            "## Reviewer result: pass\n\n```json\n{\"advisory\":2,\"blocking\":0,\"verdict\":\"pass\",\"tests\":\"passed\",\"build\":\"passed\",\"status\":\"pass\",\"contractVersion\":\"1.0\"}\n```\n",
            "reviewer");

        string json = result.Comment!.Split('\n').SkipWhile(l => l != "```json").ElementAt(1);
        Assert.Equal("{\"contractVersion\":\"1.0\",\"status\":\"pass\",\"build\":\"passed\",\"tests\":\"passed\",\"verdict\":\"pass\",\"blocking\":0,\"advisory\":2}", json);
    }
}
