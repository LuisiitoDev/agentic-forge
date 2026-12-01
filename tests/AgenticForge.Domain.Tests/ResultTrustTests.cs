using System.Collections.Generic;
using System.Linq;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.Domain.Tests;

/// <summary>DR-002: which result comments count, and the newest (orchestrate.py:319-339, 653-655).</summary>
public class ResultTrustTests
{
    private const string Bot = "forge[bot]";

    private static ResultComment Comment(string? author, string createdAt, string body, string status = "complete") =>
        new(author, createdAt, body, status);

    public static TheoryData<string?, string, AgentStatus, bool> TrustRows()
    {
        var d = new TheoryData<string?, string, AgentStatus, bool>();

        // orchestrate.py:335-337; B-ORCH-023: bot author and a stage heading
        d.Add(Bot, "## Planner result: x", AgentStatus.Complete, true);

        // orchestrate.py:336; B-ORCH-023: a human with the same heading is not trusted
        d.Add("alice", "## Planner result: x", AgentStatus.Complete, false);

        // orchestrate.py:336; B-ORCH-024: a null user is not trusted (None != the bot login)
        d.Add(null, "## Planner result: x", AgentStatus.Complete, false);

        // orchestrate.py:335; B-ORCH-023: a near-miss heading is not a result
        d.Add(Bot, "## Coder results: x", AgentStatus.Complete, false);

        // orchestrate.py:335; B-ORCH-023: the heading must start the body
        d.Add(Bot, "text ## Coder result: x", AgentStatus.Complete, false);

        return d;
    }

    [Theory]
    [MemberData(nameof(TrustRows))]
    public void TrustedNeedsTheBotAuthorAndAStageHeading(string? author, string body, AgentStatus status, bool trusted)
    {
        var found = ResultTrust.Trusted(new[] { Comment(author, "2026-12-01T10:00:00Z", body, "complete") }, Bot);
        Assert.Equal(trusted, found.Count == 1);
        if (trusted)
        {
            Assert.Equal(status, found[0].Status);
        }
    }

    [Fact]
    public void LatestIsTheNewestByCreatedAtNotTheFirstInInput() =>
        // orchestrate.py:338 (sort by created_at), 319-325 (latest_result takes the last); B-ORCH-109
        Assert.Equal(
            AgentStatus.ChangesRequested,
            ResultTrust.Latest(
                new[]
                {
                    Comment(Bot, "2026-12-01T11:00:00Z", "## Reviewer result: x", "changes-requested"),
                    Comment(Bot, "2026-12-01T10:00:00Z", "## Reviewer result: x", "pass"),
                },
                Bot,
                Stage.Reviewer)!.Status);

    [Fact]
    public void LatestOnATieTakesTheLastInInput() =>
        // orchestrate.py:338: Python's list.sort is stable, so the later comment of equal timestamp is the newest
        Assert.Equal(
            AgentStatus.Complete,
            ResultTrust.Latest(
                new[]
                {
                    Comment(Bot, "2026-12-01T10:00:00Z", "## BA result: x", "blocked"),
                    Comment(Bot, "2026-12-01T10:00:00Z", "## BA result: x", "complete"),
                },
                Bot,
                Stage.Ba)!.Status);

    [Fact]
    public void LatestOfAStageIgnoresOtherStages() =>
        // orchestrate.py:319-325; B-ORCH-025
        Assert.Equal(
            Stage.Ba,
            ResultTrust.Latest(
                new[]
                {
                    Comment(Bot, "2026-12-01T10:00:00Z", "## BA result: x"),
                    Comment(Bot, "2026-12-01T11:00:00Z", "## Planner result: x"),
                },
                Bot,
                Stage.Ba)!.Stage);

    [Fact]
    public void LatestIsNullWhenNoTrustedResultExists() =>
        // orchestrate.py:325 (None); B-ORCH-025
        Assert.Null(ResultTrust.Latest(new[] { Comment("alice", "2026-12-01T10:00:00Z", "## Planner result: x") }, Bot, Stage.Planner));

    public static TheoryData<string, AgentStatus> StatusRows()
    {
        var d = new TheoryData<string, AgentStatus>();

        // orchestrate.py:493, 609-610: exact comparison with the YAML text
        d.Add("ready-for-review", AgentStatus.ReadyForReview);
        d.Add("Ready-For-Review", AgentStatus.Unknown);
        d.Add("", AgentStatus.Unknown);
        d.Add("changes-requested", AgentStatus.ChangesRequested);
        d.Add("needs-clarification", AgentStatus.NeedsClarification);
        d.Add("blocked", AgentStatus.Blocked);
        return d;
    }

    [Theory]
    [MemberData(nameof(StatusRows))]
    public void StatusIsAnExactMatchOrUnknown(string text, AgentStatus expected) =>
        Assert.Equal(expected, AgentStatuses.Parse(text));
}
