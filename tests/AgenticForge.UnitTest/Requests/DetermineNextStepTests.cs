using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Application.Requests;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// The first use case: the next step of a request, read through in-memory ports. Parity with the `retry` decision of
/// orchestrate.py:597-622 and the characterisation tests B-ORCH-102 and B-ORCH-107.
/// </summary>
public class DetermineNextStepTests
{
    private const string Bot = "forge[bot]";
    private const int Issue = 12;
    private const int PlanPr = 7;
    private static readonly RequestRef Request = new("o/r", Issue);

    private readonly FakeGitHubReader _github = new();
    private readonly FakeResultReader _reader = new();

    private static IssueComment Result(string role, string status, string time, string? author = Bot) =>
        new(author, $"2026-12-01T{time}:00Z", $"## {role} result: {status}\n\n```json\n{{}}\n```\n");

    private void OnIssue(params IssueComment[] comments) => _github.Comments[Issue] = [.. comments];

    private void OnPlanPr(params IssueComment[] comments) => _github.Comments[PlanPr] = [.. comments];

    private void WithPlanPr() => _github.PlanPullRequest = new PullRequestInfo(PlanPr, "abc123");

    private void Labels(params string[] labels) => _github.Labels.UnionWith(labels);

    private async Task<NextStepDecision> Decide() =>
        await new DetermineNextStep(_github, _reader, Bot).ExecuteAsync(Request, CancellationToken.None);

    private static Transition Send(Stage stage, ResultThread thread, StateEffect state, bool removeReadyForDev = false) =>
        Transition.Send(stage, thread, state, removeReadyForDev);

    // ---- stage progression of a blocked request: the newest trusted result says which agent runs next

    public static TheoryData<string, string, bool, bool, Outcome, Stage?> Progression()
    {
        var d = new TheoryData<string, string, bool, bool, Outcome, Stage?>
        {
            // orchestrate.py:606: no result at all starts at BA
            { "", "", false, false, Outcome.Dispatch, Stage.Ba },

            // 611: ba/complete -> planner, on the issue while there is no plan PR
            { "BA", "complete", false, false, Outcome.Dispatch, Stage.Planner },

            // 611: planner/ready-for-review -> coder, when the plan is approved (ready-for-dev on) and the PR exists
            { "Planner", "ready-for-review", true, true, Outcome.Dispatch, Stage.Coder },

            // 584-587: the coder never runs for an unapproved plan; the request waits in spec-review
            { "Planner", "ready-for-review", true, false, Outcome.Hold, null },

            // 611-612: coder/ready-for-review -> the review gate; reviewer/changes-requested -> planner
            { "Coder", "ready-for-review", true, true, Outcome.Review, null },
            { "Reviewer", "changes-requested", true, true, Outcome.Dispatch, Stage.Planner },

            // 617-618, 619-620: a pass or a question holds the request
            { "Reviewer", "pass", true, true, Outcome.Hold, null },
            { "Planner", "needs-clarification", true, false, Outcome.Hold, null },

            // 613: a blocked result runs the same stage again
            { "Coder", "blocked", true, true, Outcome.Dispatch, Stage.Coder },
        };
        return d;
    }

    [Theory]
    [MemberData(nameof(Progression))]
    public async Task ABlockedRequestContinuesFromTheNewestTrustedResult(
        string role, string status, bool planPr, bool readyForDev, Outcome outcome, Stage? dispatch)
    {
        Labels("forge", "blocked");
        if (readyForDev)
        {
            Labels("ready-for-dev");
        }

        if (planPr)
        {
            WithPlanPr();
        }

        if (role.Length > 0)
        {
            OnIssue(Result(role, status, "09:00"));
        }

        var decision = await Decide();

        Assert.Equal(outcome, decision.Transition.Outcome);
        Assert.Equal(dispatch, decision.Transition.Dispatch);
        Assert.Equal(planPr, decision.Facts.PlanPrExists);
        Assert.Equal(readyForDev, decision.Facts.ReadyForDevPresent);
    }

    [Fact]
    public async Task ThePlannerRunsOnThePlanPullRequestOnceItExists()
    {
        Labels("blocked", "ready-for-dev");
        WithPlanPr();
        OnIssue(Result("BA", "complete", "08:00"));
        OnPlanPr(Result("Planner", "ready-for-review", "08:10"), Result("Coder", "ready-for-review", "08:20"), Result("Reviewer", "changes-requested", "08:30"));

        var decision = await Decide();

        // The newest result is on the PR thread: reviewer/changes-requested -> planner, a new plan needs a new approval.
        Assert.Equal(Send(Stage.Planner, ResultThread.PlanPullRequest, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true), decision.Transition);
    }

    [Fact]
    public async Task ResultsOnTheIssueAndThePullRequestAreOrderedByTime()
    {
        Labels("blocked");
        WithPlanPr();
        OnIssue(Result("Planner", "ready-for-review", "10:00"));
        OnPlanPr(Result("BA", "complete", "09:00"));

        var decision = await Decide();

        // The issue's result is newer than the PR's: planner/ready-for-review, no ready-for-dev -> hold in spec-review.
        Assert.Equal(Transition.Hold(StateEffect.Set(StateLabel.SpecReview)), decision.Transition);
    }

    // ---- not blocked: nothing to continue

    [Theory]
    [InlineData("forge")]
    [InlineData("forge", "planning")]
    [InlineData("forge", "spec-review", "ready-for-dev")]
    public async Task ARequestThatIsNotBlockedIsIgnored(params string[] labels)
    {
        Labels(labels);
        OnIssue(Result("BA", "complete", "09:00"));

        var decision = await Decide();

        Assert.Equal(Transition.Ignore(Reason.NotBlocked), decision.Transition);
    }

    [Fact]
    public async Task StateLabelsAreReadFromTheLabelNames()
    {
        Labels("blocked", "needs-review", "unrelated");

        var decision = await Decide();

        Assert.Equal(new HashSet<StateLabel> { StateLabel.Blocked, StateLabel.NeedsReview }, decision.Facts.PresentStateLabels);
    }

    // ---- trust: comments by anyone but the bot are untrusted data

    [Theory]
    [InlineData("alice")]
    [InlineData("forge[bot]-impostor")]
    [InlineData("FORGE[BOT]")]
    [InlineData(null)]
    public async Task AResultByAnotherAuthorIsIgnoredAndNeverRead(string? author)
    {
        Labels("blocked");
        OnIssue(Result("BA", "complete", "09:00", author));

        var decision = await Decide();

        // No trusted result: the request starts again at BA (B-ORCH-023 and 024).
        Assert.Equal(Send(Stage.Ba, ResultThread.Issue, StateEffect.Clear), decision.Transition);
        Assert.Null(decision.Facts.Newest);
        Assert.Empty(_reader.Reads);
    }

    [Fact]
    public async Task AnImpostorCannotOutrankTheBotsResultByBeingNewer()
    {
        Labels("blocked");
        OnIssue(Result("BA", "complete", "09:00"), Result("Reviewer", "pass", "11:00", "mallory"));

        var decision = await Decide();

        Assert.Equal(Send(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true), decision.Transition);
    }

    [Fact]
    public async Task ABotCommentWithoutAStageHeadingIsNotAResultAndNotRead()
    {
        Labels("blocked");
        OnIssue(new IssueComment(Bot, "2026-12-01T09:00:00Z", "Questions above. Answer them in a comment."));

        var decision = await Decide();

        Assert.Null(decision.Facts.Newest);
        Assert.Empty(_reader.Reads);
    }

    // ---- idempotency

    [Fact]
    public async Task ADuplicateResultGivesTheSameDecisionAsOne()
    {
        Labels("blocked");
        OnIssue(Result("BA", "complete", "09:00"));
        var once = await Decide();

        OnIssue(Result("BA", "complete", "09:00"), Result("BA", "complete", "09:00"));
        var twice = await Decide();

        Assert.Equal(once.Transition, twice.Transition);
        Assert.Equal(Send(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true), twice.Transition);
    }

    [Fact]
    public async Task DecidingTwiceOnTheSameFactsGivesTheSameDecision()
    {
        Labels("blocked");
        WithPlanPr();
        OnIssue(Result("BA", "complete", "09:00"));

        var first = await Decide();
        var second = await Decide();

        Assert.Equal(first.Transition, second.Transition);
    }

    // ---- fail closed

    [Fact]
    public async Task ATrustedResultTheReaderRefusesBlocksTheRequest()
    {
        Labels("blocked");
        OnIssue(Result("BA", "complete", "08:00"), new IssueComment(Bot, "2026-12-01T09:00:00Z", "## Planner result: ready-for-review\nMALFORMED"));

        var decision = await Decide();

        // The newest trusted result has no readable status: unknown, so no stage to continue from (B-ORCH-102).
        Assert.Equal(Transition.Block(Reason.NoStageToContinue), decision.Transition);
        Assert.Equal(AgentStatus.Unknown, decision.Facts.Newest!.Status);
        Assert.Equal(Stage.Planner, decision.Facts.Newest.Stage);
    }

    [Fact]
    public async Task AResultWhoseBlockNamesAnotherAgentThanItsHeadingIsUnknown()
    {
        Labels("blocked");
        OnIssue(Result("Reviewer", "pass", "09:00"));
        _reader.AgentOverride = "coder";

        var decision = await Decide();

        Assert.Equal(Transition.Block(Reason.NoStageToContinue), decision.Transition);
    }

    [Fact]
    public async Task AStatusNoRuleContinuesFromBlocksTheRequest()
    {
        // B-ORCH-102: coder/complete has no row.
        Labels("blocked");
        OnIssue(Result("Coder", "complete", "09:00"));

        var decision = await Decide();

        Assert.Equal(Transition.Block(Reason.NoStageToContinue), decision.Transition);
    }

    [Fact]
    public async Task ACoderResultWithNoPlanPullRequestIsBlockedNotReviewed()
    {
        // B-ORCH-107: the review needs the plan PR.
        Labels("blocked", "ready-for-dev");
        OnIssue(Result("BA", "complete", "08:00"), Result("Planner", "ready-for-review", "08:10"), Result("Coder", "ready-for-review", "08:20"));

        var decision = await Decide();

        Assert.Equal(Transition.Block(Reason.NoPlanPullRequestForReview), decision.Transition);
        Assert.False(decision.Facts.PlanPrExists);
    }

    [Fact]
    public async Task NothingReadableMeansNoActionOnAnUnblockedRequest()
    {
        // Ports report a failed lookup as empty (never guessed); with no `blocked` label the use case does nothing.
        var decision = await Decide();

        Assert.Equal(Transition.Ignore(Reason.NotBlocked), decision.Transition);
        Assert.Empty(decision.Facts.PresentStateLabels);
    }

    [Fact]
    public async Task OnlyBotCandidatesAreGivenToTheReader()
    {
        Labels("blocked");
        OnIssue(Result("BA", "complete", "08:00", "alice"), Result("Planner", "ready-for-review", "09:00"), new IssueComment(Bot, "2026-12-01T09:30:00Z", "plain comment"));

        await Decide();

        Assert.Single(_reader.Reads);
        Assert.StartsWith("## Planner result:", _reader.Reads.Single());
    }
}
