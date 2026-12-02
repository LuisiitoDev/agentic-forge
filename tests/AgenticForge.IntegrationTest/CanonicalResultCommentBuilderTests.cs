using System;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Guard;
using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>ME-78: the adapter is a plain mapping of <see cref="CanonicalComment"/> with the body neutralized.</summary>
public sealed class CanonicalResultCommentBuilderTests
{
    private const string Block = "{\"contractVersion\":\"1.0\",\"status\":\"ready-for-review\",\"tasks\":{\"app\":1},\"paths\":[\"src/a.cs\"]}";

    private static string Plan(string body) => $"## Planner result: ready-for-review\n\n```json\n{Block}\n```\n\n{body}\n";

    [Fact]
    public void ARefusedResultGivesItsReasons()
    {
        BuiltResultComment built = new CanonicalResultCommentBuilder().Build("nothing", "planner");

        Assert.False(built.IsAccepted);
        Assert.Null(built.Comment);
        Assert.Equal(["the result does not start with a result heading"], built.Reasons);
    }

    [Fact]
    public void AnAcceptedResultGivesTheCanonicalCommentWithTheBodyNeutralized()
    {
        BuiltResultComment built = new CanonicalResultCommentBuilder().Build(Plan("ping @someone"), "planner");
        CanonicalCommentResult direct = CanonicalComment.Build(Plan("ping @someone"), "planner", ResultNeutralizer.Neutralize);

        Assert.True(built.IsAccepted, string.Join(" | ", built.Reasons));
        Assert.Empty(built.Reasons);
        Assert.Equal(direct.Comment, built.Comment);
        Assert.Contains("@​someone", built.Comment, StringComparison.Ordinal);
    }

    [Fact]
    public void ThePlanCommitLineIsRefusedLikeTheCanonicalComment()
    {
        BuiltResultComment built = new CanonicalResultCommentBuilder().Build(Plan("Plan commit: " + new string('a', 40)), "planner");

        Assert.False(built.IsAccepted);
        Assert.Equal(["the result contains a 'Plan commit:' line, which only the engine writes"], built.Reasons);
    }

    [Fact]
    public void ABuilderRequiresItsArguments()
    {
        var builder = new CanonicalResultCommentBuilder();

        Assert.Throws<ArgumentNullException>(() => builder.Build(null!, "planner"));
        Assert.Throws<ArgumentNullException>(() => builder.Build("x", null!));
    }
}
