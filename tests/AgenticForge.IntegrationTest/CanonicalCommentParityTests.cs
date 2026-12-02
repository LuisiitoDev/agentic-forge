using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>
/// ME-67: the C# canonical comment against result_block.py. Each case in <c>parity/cases.json</c> was run through the Python
/// (<c>canonical_comment</c> and deliver.py's <c>has_plan_commit_line</c>); the comment must be equal byte for byte, and the
/// reasons equal in text and in order.
/// </summary>
public sealed class CanonicalCommentParityTests
{
    public static TheoryData<ParityCase> Accepted() => Select(c => c.Comment is not null);

    public static TheoryData<ParityCase> Refused() => Select(c => c.Reasons is not null);

    [Fact]
    public void TheCorpusCoversTheAcceptedAndTheRefusedCases()
    {
        Assert.True(Load().Count(c => c.Comment is not null) >= 20);
        Assert.True(Load().Count(c => c.Reasons is not null) >= 100);
    }

    [Theory]
    [MemberData(nameof(Accepted))]
    public void BuildsTheSameCommentAsThePython(ParityCase c)
    {
        CanonicalCommentResult result = CanonicalComment.Build(c.Input, c.Agent);

        Assert.True(result.IsAccepted, string.Join(" | ", result.Reasons));
        Assert.Equal(c.Comment, result.Comment);
        Assert.Empty(result.Reasons);
    }

    [Theory]
    [MemberData(nameof(Accepted))]
    public void NeutralisesTheBodyOnly(ParityCase c)
    {
        CanonicalCommentResult result = CanonicalComment.Build(c.Input, c.Agent, text => text.Replace("@", "@!", StringComparison.Ordinal).ToUpperInvariant());

        Assert.Equal(c.Neutralized, result.Comment);
    }

    [Theory]
    [MemberData(nameof(Refused))]
    public void RefusesForTheSameReasonsAsThePython(ParityCase c)
    {
        CanonicalCommentResult result = CanonicalComment.Build(c.Input, c.Agent);

        Assert.False(result.IsAccepted, "Accepted: " + result.Comment);
        Assert.Null(result.Comment);
        Assert.Equal(c.Reasons, result.Reasons);
    }

    private static TheoryData<ParityCase> Select(Func<ParityCase, bool> keep)
    {
        TheoryData<ParityCase> data = [];
        foreach (ParityCase c in Load().Where(keep))
        {
            data.Add(c);
        }

        return data;
    }

    private static List<ParityCase> Load()
    {
        string json = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "ResultComments", "parity", "cases.json"), Encoding.UTF8);
        using JsonDocument document = JsonDocument.Parse(json);
        return document.RootElement.EnumerateArray().Select(row => new ParityCase(
            row.GetProperty("name").GetString()!,
            row.GetProperty("agent").GetString()!,
            row.GetProperty("input").GetString()!,
            row.TryGetProperty("comment", out JsonElement comment) ? comment.GetString() : null,
            row.TryGetProperty("neutralized", out JsonElement neutralized) ? neutralized.GetString() : null,
            row.TryGetProperty("reasons", out JsonElement reasons) ? reasons.EnumerateArray().Select(r => r.GetString()!).ToList() : null)).ToList();
    }
}
