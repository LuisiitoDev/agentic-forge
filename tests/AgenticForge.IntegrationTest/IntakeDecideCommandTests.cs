using System;
using System.Collections.Generic;
using System.IO;
using AgenticForge.Cli.Intake;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>`intake decide` in process: the same inputs and one-line outputs as the corpus of test_intake.py and test_char_intake.py.</summary>
public sealed class IntakeDecideCommandTests
{
    private static (int Code, string Output) Decide(IReadOnlyDictionary<string, string> env)
    {
        using StringWriter output = new() { NewLine = "\n" };
        int code = IntakeDecideCommand.Run(env, output);
        return (code, output.ToString());
    }

    private static string Line(params (string Key, string Value)[] changes)
    {
        (int code, string text) = Decide(IntakeEnvironmentFixtures.With(changes));
        Assert.Equal(0, code);
        Assert.EndsWith("\n", text, StringComparison.Ordinal);
        string line = text[..^1];
        Assert.DoesNotContain('\n', line);
        return line;
    }

    [Fact]
    public void ForgeLabelDispatchesWithTheContractPayload() =>
        Assert.Equal(
            "dispatch {\"event\":\"issues\",\"action\":\"labeled\",\"target\":\"me/app\",\"issue\":7," +
            "\"sender\":\"alice\",\"delivery\":\"run-9-2\",\"label\":\"forge\"}",
            Line(("DELIVERY", "run-9-2")));

    [Fact]
    public void ClarifiedOnARequestDispatchesWithItsLabel() =>
        Assert.Equal(
            "dispatch {\"event\":\"issues\",\"action\":\"labeled\",\"target\":\"Me/App\",\"issue\":7," +
            "\"sender\":\"bob\",\"delivery\":\"run-1-1\",\"label\":\"clarified\"}",
            Line(("LABEL", "clarified"), ("ISSUE_LABELS", "bug\nforge\nneeds-clarification"), ("SENDER", "bob"), ("REPO", "Me/App")));

    [Fact]
    public void IssueLabelsAreSplitOnNewlineAndMatchedWhole()
    {
        Assert.StartsWith("dispatch ", Line(("LABEL", "retry"), ("ISSUE_LABELS", "forge\nblocked")), StringComparison.Ordinal);
        Assert.Equal("ignore label is not on a request", Line(("LABEL", "retry"), ("ISSUE_LABELS", "forge:claude\nnot-forge")));
    }

    [Fact]
    public void OnlyTheTextTrueMakesItAPullRequest()
    {
        Assert.Equal("ignore pull request", Line(("IS_PR", "true")));
        Assert.StartsWith("dispatch ", Line(("IS_PR", "True")), StringComparison.Ordinal);
        Assert.StartsWith("dispatch ", Line(("IS_PR", "")), StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("EVENT_NAME", "issue_comment", "ignore event not handled")]
    [InlineData("ACTION", "opened", "ignore event not handled")]
    [InlineData("SENDER_TYPE", "Bot", "ignore sender is a bot")]
    [InlineData("SENDER", "someone[bot]", "ignore sender is a bot")]
    [InlineData("SENDER", "MY-FORGE[bot]", "ignore sender is a bot")]
    [InlineData("REPO", "me/app/extra", "ignore malformed target")]
    [InlineData("REPO", "me/app\n", "ignore malformed target")]
    [InlineData("SENDER", "a b", "ignore malformed sender")]
    [InlineData("SENDER", "alice\n", "ignore malformed sender")]
    [InlineData("ISSUE", "007", "ignore malformed issue number")]
    [InlineData("ISSUE", "99999999999999999999", "ignore malformed issue number")]
    [InlineData("LABEL", "Forge", "ignore label not handled")]
    [InlineData("LABEL", "", "ignore label not handled")]
    public void IgnoresPrintTheFixedReason(string key, string value, string expected) =>
        Assert.Equal(expected, Line((key, value)));

    [Fact]
    public void IgnoredLineDoesNotEchoTheInput() =>
        Assert.Equal("ignore malformed sender", Line(("SENDER", "x$(touch /tmp/x)")));

    [Fact]
    public void MissingVariablesReadAsEmptyAndNeverThrow()
    {
        Assert.Equal((0, "ignore event not handled\n"), Decide(new Dictionary<string, string>()));
        Assert.Equal(
            (0, "ignore malformed target\n"),
            Decide(new Dictionary<string, string> { ["EVENT_NAME"] = "issues", ["ACTION"] = "labeled" }));
    }

    [Fact]
    public void TheFirstFailingCheckGivesTheReason()
    {
        Assert.Equal("ignore pull request", Line(("IS_PR", "true"), ("LABEL", "bogus")));
        Assert.Equal("ignore malformed target", Line(("REPO", "not a repo"), ("SENDER", "bad sender")));
    }

    [Fact]
    public void TheJsonEscapesLikeIntakeCs() =>
        // intake.cs writes the payload with JsonObject.ToJsonString(); the delivery is passed through as received.
        Assert.Equal(
            "dispatch {\"event\":\"issues\",\"action\":\"labeled\",\"target\":\"me/app\",\"issue\":7," +
            "\"sender\":\"alice\",\"delivery\":\"a\\u0022b\\u003Cc\\u00E9\",\"label\":\"forge\"}",
            Line(("DELIVERY", "a\"b<cé")));
}
