using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Application.Requests;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// The third use case: what a finished agent run decides, read through in-memory ports. Parity with <c>handle_agent</c>
/// (orchestrate.py:657-694) and its fresh-result check, plus fail-closed cases for stale, missing and impostor results.
/// </summary>
public class DecideAfterAgentRunTests
{
    private const string Bot = "forge[bot]";
    private const int Issue = 12;
    private const int PlanPr = 7;
    private const long RunId = 99;
    private const string Started = "2026-12-01T09:00:00Z";
    private static readonly RequestRef Request = new("o/r", Issue);

    private readonly FakeGitHubReader _github = new();
    private readonly FakeWorkflowRunsForAgentRun _runs = new();
    private readonly FakeResultReader _reader = new();

    public DecideAfterAgentRunTests() => Run("completed", "success", Started);

    private static IssueComment Result(string role, string status, string time, string? author = Bot) =>
        new(author, $"2026-12-01T{time}:00Z", $"## {role} result: {status}\n\n```json\n{{}}\n```\n");

    private void Run(string status, string? conclusion, string? started) =>
        _runs.Runs[RunId] = new WorkflowRunInfo(RunId, status, conclusion, started);

    private void OnIssue(params IssueComment[] comments) => _github.Comments[Issue] = [.. comments];

    private void WithPlanPr() => _github.PlanPullRequest = new PullRequestInfo(PlanPr, "abc123");

    private Task<AgentRunDecision> Decide(Stage stage, long runId = RunId) =>
        new DecideAfterAgentRun(_github, _runs, _reader, Bot).ExecuteAsync(Request, stage, runId, CancellationToken.None);

    private static string RoleOf(Stage stage) => stage == Stage.Ba ? "BA" : stage.ToString();

    // ---- the status table (orchestrate.py:669-694), with a fresh bot result

    public static TheoryData<Stage, string, bool, Outcome, Stage?, StateLabel?, bool, bool> Table() => new()
    {
        { Stage.Ba, "complete", false, Outcome.Dispatch, Stage.Planner, StateLabel.Planning, false, false },
        { Stage.Planner, "ready-for-review", true, Outcome.Hold, null, StateLabel.SpecReview, true, false },
        { Stage.Coder, "ready-for-review", true, Outcome.Review, null, null, false, false },
        { Stage.Reviewer, "pass", true, Outcome.Hold, null, StateLabel.NeedsReview, false, false },
        { Stage.Reviewer, "changes-requested", true, Outcome.Dispatch, Stage.Planner, StateLabel.Planning, true, false },
        { Stage.Ba, "needs-clarification", false, Outcome.Hold, null, StateLabel.NeedsClarification, false, true },
        { Stage.Planner, "needs-clarification", false, Outcome.Hold, null, StateLabel.NeedsClarification, false, true },
    };

    [Theory]
    [MemberData(nameof(Table))]
    public async Task AFreshResultDecidesTheNextTransition(
        Stage stage, string status, bool planPr, Outcome outcome, Stage? dispatch, StateLabel? label, bool removeReadyForDev, bool questions)
    {
        OnIssue(Result(RoleOf(stage), status, "09:05"));
        if (planPr)
        {
            WithPlanPr();
        }

        var decision = (await Decide(stage)).Transition;

        Assert.Equal(outcome, decision.Outcome);
        Assert.Equal(dispatch, decision.Dispatch);
        Assert.Equal(label is null ? StateEffectKind.Keep : StateEffectKind.Set, decision.State.Kind);
        Assert.Equal(label, decision.State.Label);
        Assert.Equal(removeReadyForDev, decision.RemoveReadyForDev);
        Assert.Equal(questions, decision.PostClarificationQuestions);
    }

    [Fact]
    public async Task TheReviewersChangesGoBackToThePlannerOnThePlanPullRequest()
    {
        OnIssue(Result("Reviewer", "changes-requested", "09:05"));
        WithPlanPr();

        Assert.Equal(ResultThread.PlanPullRequest, (await Decide(Stage.Reviewer)).Transition.Thread);
    }

    [Fact]
    public async Task AResultOnThePlanPullRequestIsRead()
    {
        WithPlanPr();
        _github.Comments[PlanPr] = [Result("Coder", "ready-for-review", "09:05")];

        Assert.Equal(Outcome.Review, (await Decide(Stage.Coder)).Transition.Outcome);
    }

    // ---- fail closed

    [Theory]
    [InlineData("failure")]
    [InlineData("cancelled")]
    [InlineData("timed_out")]
    [InlineData("")]
    public async Task ARunThatDidNotSucceedBlocksEvenWithAFreshGoodResult(string conclusion)
    {
        Run("completed", conclusion, Started);
        OnIssue(Result("BA", "complete", "09:05"));

        var decision = (await Decide(Stage.Ba)).Transition;

        Assert.Equal(Outcome.Blocked, decision.Outcome);
        Assert.Equal(Reason.RunEnded, decision.Reason);
    }

    [Fact]
    public async Task ARunThatIsNotCompletedIsNeverSuccess()
    {
        Run("in_progress", "success", Started);
        OnIssue(Result("BA", "complete", "09:05"));

        Assert.Equal(Reason.RunEnded, (await Decide(Stage.Ba)).Transition.Reason);
    }

    [Fact]
    public async Task AnUnknownRunBlocks()
    {
        OnIssue(Result("BA", "complete", "09:05"));

        var decision = await Decide(Stage.Ba, runId: 1234);

        Assert.Equal(Outcome.Blocked, decision.Transition.Outcome);
        Assert.Equal(Reason.RunEnded, decision.Transition.Reason);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    public async Task ARunWithoutAStartTimeBlocksInsteadOfTreatingEveryResultAsFresh(string? started)
    {
        Run("completed", "success", started);
        OnIssue(Result("BA", "complete", "09:05"));

        Assert.Equal(Reason.RunEnded, (await Decide(Stage.Ba)).Transition.Reason);
    }

    [Fact]
    public async Task AResultOlderThanTheRunIsStale()
    {
        OnIssue(Result("BA", "complete", "08:59"));

        var decision = (await Decide(Stage.Ba)).Transition;

        Assert.Equal(Outcome.Blocked, decision.Outcome);
        Assert.Equal(Reason.NoResult, decision.Reason);
    }

    [Fact]
    public async Task AResultAtTheExactStartIsFresh()
    {
        OnIssue(Result("BA", "complete", "09:00"));

        Assert.Equal(Outcome.Dispatch, (await Decide(Stage.Ba)).Transition.Outcome);
    }

    [Fact]
    public async Task NoResultAtAllBlocks()
    {
        Assert.Equal(Reason.NoResult, (await Decide(Stage.Ba)).Transition.Reason);
    }

    [Fact]
    public async Task AResultOfAnotherStageIsNotThisRunsResult()
    {
        OnIssue(Result("Planner", "ready-for-review", "09:05"));

        Assert.Equal(Reason.NoResult, (await Decide(Stage.Ba)).Transition.Reason);
    }

    [Fact]
    public async Task AnImpostorsFreshResultIsIgnoredAndNeverParsed()
    {
        OnIssue(Result("BA", "complete", "09:05", author: "mallory"), Result("BA", "complete", "09:06", author: null));

        var decision = (await Decide(Stage.Ba)).Transition;

        Assert.Equal(Reason.NoResult, decision.Reason);
        Assert.Empty(_reader.Reads);
    }

    [Fact]
    public async Task AnImpostorCannotMaskTheBotsStaleResultAsFresh()
    {
        OnIssue(Result("BA", "complete", "08:00"), Result("BA", "complete", "09:05", author: "mallory"));

        Assert.Equal(Reason.NoResult, (await Decide(Stage.Ba)).Transition.Reason);
    }

    [Fact]
    public async Task AnImpostorCannotReplaceTheBotsNewerBlockedResult()
    {
        OnIssue(Result("BA", "blocked", "09:05"), Result("BA", "complete", "09:06", author: "mallory"));

        Assert.Equal(Reason.AgentBlocked, (await Decide(Stage.Ba)).Transition.Reason);
    }

    [Fact]
    public async Task ARefusedResultBlocksWithAnUnknownStatus()
    {
        OnIssue(new IssueComment(Bot, "2026-12-01T09:05:00Z", "## BA result: complete\n\nMALFORMED"));

        Assert.Equal(Reason.UnknownStatus, (await Decide(Stage.Ba)).Transition.Reason);
    }

    [Fact]
    public async Task ABlockWhoseAgentDisagreesWithItsHeadingBlocks()
    {
        _reader.AgentOverride = "planner";
        OnIssue(Result("BA", "complete", "09:05"));

        Assert.Equal(Reason.UnknownStatus, (await Decide(Stage.Ba)).Transition.Reason);
    }

    [Fact]
    public async Task AnUnknownStatusBlocks()
    {
        OnIssue(Result("Coder", "shipped", "09:05"));

        Assert.Equal(Reason.UnknownStatus, (await Decide(Stage.Coder)).Transition.Reason);
    }

    [Fact]
    public async Task ABlockedAgentBlocksTheRequest()
    {
        OnIssue(Result("Coder", "blocked", "09:05"));

        var decision = (await Decide(Stage.Coder)).Transition;

        Assert.Equal(Outcome.Blocked, decision.Outcome);
        Assert.Equal(Reason.AgentBlocked, decision.Reason);
        Assert.Equal(StateLabel.Blocked, decision.State.Label);
    }

    [Fact]
    public async Task APlanWithoutAPullRequestBlocks()
    {
        OnIssue(Result("Planner", "ready-for-review", "09:05"));

        Assert.Equal(Reason.NoPullRequest, (await Decide(Stage.Planner)).Transition.Reason);
    }

    [Fact]
    public async Task AStatusThatDoesNotBelongToTheStageBlocks()
    {
        OnIssue(Result("BA", "pass", "09:05"));

        Assert.Equal(Reason.UnknownStatus, (await Decide(Stage.Ba)).Transition.Reason);
    }

    // ---- idempotence: a repeat sees the same facts and decides the same

    [Fact]
    public async Task ARepeatedDecisionIsTheSame()
    {
        OnIssue(Result("BA", "complete", "09:05"));

        var first = await Decide(Stage.Ba);
        var second = await Decide(Stage.Ba);

        Assert.Equal(first, second);
    }

    [Fact]
    public async Task TheFactsCarryTheRunAndTheNewestResultOfTheStage()
    {
        OnIssue(Result("BA", "blocked", "09:01"), Result("BA", "complete", "09:05"));

        var facts = (await Decide(Stage.Ba)).Facts;

        Assert.Equal("success", facts.Conclusion);
        Assert.Equal(Started, facts.RunStartedAt);
        Assert.Equal(AgentStatus.Complete, facts.Latest!.Status);
        Assert.False(facts.PlanPrExists);
    }
}
