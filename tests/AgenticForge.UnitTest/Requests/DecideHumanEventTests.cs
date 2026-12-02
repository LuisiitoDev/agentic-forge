using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Application.Requests;
using AgenticForge.Domain.Approval;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// The third use case: a human `forge` or `clarified` label event, read through in-memory ports. Parity with
/// <c>handle_human</c>, <c>start_request</c> and <c>resume_after_clarification</c> of orchestrate.py:459-469, 537-554 and
/// 624-650, B-ORCH-065 and the human cases of test_flow.py.
/// </summary>
public class DecideHumanEventTests
{
    private const string Bot = "forge[bot]";
    private const string Human = "alice";
    private const int Issue = 12;
    private const int PlanPr = 7;
    private static readonly RequestRef Request = new("o/r", Issue);

    private readonly FakeGitHubReader _github = new();

    public DecideHumanEventTests()
    {
        _github.Writers[Human] = new WriterFacts(Human, "User", "write");
    }

    private void Labels(params string[] labels) => _github.Labels.UnionWith(labels);

    private static IssueComment Result(string role, string status, string time, string? author = Bot) =>
        new(author, $"2026-12-01T{time}:00Z", $"## {role} result: {status}\n\n```json\n{{}}\n```\n");

    private Task<HumanEventOutcome> Decide(string label, string sender = Human, bool confirmed = true, string action = "issues/labeled") =>
        new DecideHumanEvent(_github, Bot).ExecuteAsync(Request, new HumanEvent(action, label, sender, confirmed), CancellationToken.None);

    // ---- the gate (orchestrate.py:624-650)

    [Theory]
    [InlineData("issues/opened", "forge")]
    [InlineData("issue_comment/created", "clarified")]
    [InlineData("issues/labeled", "bug")]
    [InlineData("issues/labeled", "needs-clarification")]
    [InlineData("issues/labeled", "Forge")]
    public async Task AnEventThatIsNotALabeledHumanLabelIsIgnoredAndNothingIsRead(string action, string label)
    {
        Labels("forge");

        var outcome = await Decide(label, action: action);

        Assert.True(outcome.IsIgnored);
        Assert.Equal(Reason.NotAHumanEvent, outcome.IgnoredReason);
        Assert.Null(outcome.Next);
        Assert.Null(outcome.ConsumedLabel);
        Assert.Empty(_github.Calls);
    }

    [Fact]
    public async Task AnUnconfirmedLabelEventIsIgnoredBeforeTheSenderIsRead()
    {
        Labels("forge");

        var outcome = await Decide("forge", confirmed: false);

        Assert.Equal(Reason.LabelNotConfirmed, outcome.IgnoredReason);
        Assert.Null(outcome.Next);
        Assert.Empty(_github.Calls);
    }

    [Theory]
    [InlineData("Bot", "write")]
    [InlineData("User", "read")]
    [InlineData("User", "triage")]
    [InlineData("User", "maintain")]
    [InlineData("User", null)]
    [InlineData(null, "write")]
    public async Task ASenderWhoIsNotAHumanWriterIsIgnoredAndTheRequestIsNotRead(string? accountType, string? permission)
    {
        Labels("forge", "needs-clarification");
        _github.Writers[Human] = new WriterFacts(Human, accountType, permission);

        var outcome = await Decide("clarified");

        Assert.True(outcome.IsIgnored);
        Assert.Equal(Reason.SenderNotAuthorised, outcome.IgnoredReason);
        Assert.Null(outcome.ConsumedLabel);
        Assert.Null(outcome.Next);
        Assert.Equal([nameof(IGitHubReader.GetWriterAsync)], _github.Calls);
    }

    [Fact]
    public async Task ASenderWhoseLookupFailedIsIgnored()
    {
        Labels("forge");

        var outcome = await Decide("forge", sender: "unknown");

        Assert.Equal(Reason.SenderNotAuthorised, outcome.IgnoredReason);
        Assert.Null(outcome.Next);
    }

    [Theory]
    [InlineData("admin")]
    [InlineData("write")]
    public async Task AnAdminOrWriterIsAccepted(string permission)
    {
        Labels("forge");
        _github.Writers[Human] = new WriterFacts(Human, "User", permission);

        var outcome = await Decide("forge");

        Assert.Equal(HumanEventVerdict.Decided, outcome.Verdict);
    }

    [Theory]
    [InlineData("ready-for-dev", HumanRoute.Approve, null)]
    [InlineData("retry", HumanRoute.Retry, "retry")]
    public async Task ApprovalAndRetryAreLeftToTheirOwnUseCases(string label, HumanRoute route, string? consumed)
    {
        Labels("forge", "blocked");

        var outcome = await Decide(label);

        Assert.Equal(HumanEventVerdict.OtherRoute, outcome.Verdict);
        Assert.Equal(route, outcome.Route);
        Assert.Equal(consumed, outcome.ConsumedLabel);
        Assert.Null(outcome.Next);
        Assert.False(outcome.IsIgnored);
    }

    // ---- start (orchestrate.py:459-469, B-ORCH-065)

    [Fact]
    public async Task ForgeOnAFreshRequestDispatchesTheBaAfterClearingStateAndEnsuringLabels()
    {
        Labels("forge");

        var outcome = await Decide("forge");

        Assert.Equal(HumanEventVerdict.Decided, outcome.Verdict);
        Assert.Equal(HumanRoute.StartRequest, outcome.Route);
        Assert.Null(outcome.ConsumedLabel);
        Assert.Equal(Outcome.Dispatch, outcome.Next!.Outcome);
        Assert.Equal(Stage.Ba, outcome.Next.Dispatch);
        Assert.Equal(ResultThread.Issue, outcome.Next.Thread);
        Assert.Equal(StateEffect.Clear, outcome.Next.State);
        Assert.True(outcome.Next.EnsureLabels);
    }

    [Fact]
    public async Task ForgeWithTheLabelGoneIsIgnored()
    {
        var outcome = await Decide("forge");

        Assert.True(outcome.IsIgnored);
        Assert.Equal(Reason.ForgeLabelGone, outcome.IgnoredReason);
        Assert.Null(outcome.Next);
    }

    [Theory]
    [InlineData("needs-clarification")]
    [InlineData("planning")]
    [InlineData("spec-review")]
    [InlineData("needs-review")]
    public async Task ForgeOnARequestInProgressIsIgnoredSoARepeatedEventChangesNothing(string state)
    {
        Labels("forge", state);

        var outcome = await Decide("forge");

        Assert.True(outcome.IsIgnored);
        Assert.Equal(Reason.InProgress, outcome.IgnoredReason);
        Assert.Null(outcome.Next);
    }

    [Fact]
    public async Task ABlockedRequestIsNotInProgressAndIsStartedAgain()
    {
        Labels("forge", "blocked", "ready-for-dev");

        var outcome = await Decide("forge");

        Assert.Equal(Stage.Ba, outcome.Next!.Dispatch);
    }

    // ---- resume (orchestrate.py:537-554, test_flow.py "clarified ...")

    [Fact]
    public async Task ClarifiedAfterABaQuestionResumesTheBaAndConsumesTheSignal()
    {
        Labels("forge", "needs-clarification", "clarified");
        _github.Comments[Issue] = [Result("BA", "needs-clarification", "08:00")];

        var outcome = await Decide("clarified");

        Assert.Equal(HumanEventVerdict.Decided, outcome.Verdict);
        Assert.Equal(HumanRoute.Resume, outcome.Route);
        Assert.Equal("clarified", outcome.ConsumedLabel);
        Assert.Equal(Transition.Send(Stage.Ba, ResultThread.Issue, StateEffect.Remove(StateLabel.NeedsClarification)), outcome.Next);
    }

    [Fact]
    public async Task ClarifiedAfterAPlannerQuestionResumesThePlannerOnThePlanPullRequest()
    {
        Labels("forge", "needs-clarification", "clarified");
        _github.PlanPullRequest = new PullRequestInfo(PlanPr, "0123456789abcdef0123456789abcdef01234567");
        _github.Comments[Issue] = [Result("BA", "complete", "08:00")];
        _github.Comments[PlanPr] = [Result("Planner", "needs-clarification", "08:30")];

        var outcome = await Decide("clarified");

        Assert.Equal(
            Transition.Send(Stage.Planner, ResultThread.PlanPullRequest, StateEffect.Set(StateLabel.Planning)),
            outcome.Next);
    }

    [Fact]
    public async Task ThePlannerResumesOnTheIssueWhenThereIsNoPlanPullRequestYet()
    {
        Labels("needs-clarification");
        _github.Comments[Issue] = [Result("BA", "complete", "08:00"), Result("Planner", "needs-clarification", "08:30")];

        var outcome = await Decide("clarified");

        Assert.Equal(
            Transition.Send(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning)),
            outcome.Next);
    }

    [Fact]
    public async Task ABaResultNewerThanThePlannersResumesTheBa()
    {
        Labels("needs-clarification");
        _github.Comments[Issue] = [Result("Planner", "ready-for-review", "08:00"), Result("BA", "needs-clarification", "09:00")];

        var outcome = await Decide("clarified");

        Assert.Equal(Stage.Ba, outcome.Next!.Dispatch);
    }

    [Fact]
    public async Task EqualResultTimesResumeTheBaBecauseThePlannerMustBeStrictlyNewer()
    {
        Labels("needs-clarification");
        _github.Comments[Issue] = [Result("BA", "complete", "08:00"), Result("Planner", "needs-clarification", "08:00")];

        var outcome = await Decide("clarified");

        Assert.Equal(Stage.Ba, outcome.Next!.Dispatch);
    }

    [Fact]
    public async Task ClarifiedWithNoResultAtAllResumesTheBa()
    {
        Labels("needs-clarification");

        var outcome = await Decide("clarified");

        Assert.Equal(Stage.Ba, outcome.Next!.Dispatch);
    }

    [Fact]
    public async Task ClarifiedWhenNotWaitingIsIgnoredButTheSignalIsStillConsumed()
    {
        Labels("forge", "planning", "clarified");

        var outcome = await Decide("clarified");

        Assert.True(outcome.IsIgnored);
        Assert.Equal(Reason.NotWaitingForClarification, outcome.IgnoredReason);
        Assert.Equal("clarified", outcome.ConsumedLabel);
        Assert.Null(outcome.Next);
    }

    [Fact]
    public async Task ARepeatedClarifiedAfterTheResumeIsPerformedChangesNothing()
    {
        // After the first resume `needs-clarification` is gone: the second event finds the request not waiting.
        Labels("forge", "planning");
        _github.Comments[Issue] = [Result("BA", "needs-clarification", "08:00")];

        var outcome = await Decide("clarified");

        Assert.Equal(Reason.NotWaitingForClarification, outcome.IgnoredReason);
        Assert.Null(outcome.Next);
    }

    // ---- trust: only the bot's own result comments count

    [Fact]
    public async Task APlannerLookingCommentByAnotherAuthorDoesNotMoveTheResumeToThePlanner()
    {
        Labels("needs-clarification");
        _github.Comments[Issue] =
        [
            Result("BA", "needs-clarification", "08:00"),
            Result("Planner", "needs-clarification", "09:00", author: "mallory"),
            Result("Planner", "needs-clarification", "09:30", author: null),
        ];

        var outcome = await Decide("clarified");

        Assert.Equal(Stage.Ba, outcome.Next!.Dispatch);
    }

    [Fact]
    public async Task AResultOnlyCountsWhenTheBotAuthorsAndTheBodyStartsWithTheHeading()
    {
        Labels("needs-clarification");
        _github.Comments[Issue] =
        [
            Result("BA", "needs-clarification", "08:00"),
            new IssueComment(Bot, "2026-12-01T09:00:00Z", "quoting\n## Planner result: needs-clarification"),
            new IssueComment("forge[bot]x", "2026-12-01T09:30:00Z", "## Planner result: needs-clarification"),
        ];

        var outcome = await Decide("clarified");

        Assert.Equal(Stage.Ba, outcome.Next!.Dispatch);
    }
}
