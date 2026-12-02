using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Application.Requests;
using AgenticForge.Domain.Approval;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// The second use case: whether `ready-for-dev` is honoured, read through in-memory ports. Parity with `approve` of
/// orchestrate.py:470-535 and the characterisation tests B-ORCH-070 to 080, plus the plan binding of ADR-0047 decision 7.
/// </summary>
public class DecideApprovalTests
{
    private const string Bot = "forge[bot]";
    private const string Approver = "alice";
    private const int Issue = 12;
    private const int PlanPr = 7;
    private const string Head = "0123456789abcdef0123456789abcdef01234567";
    private const string OtherHead = "fedcba9876543210fedcba9876543210fedcba98";
    private static readonly RequestRef Request = new("o/r", Issue);

    private readonly FakeGitHubReader _github = new();
    private readonly FakeResultReader _reader = new();

    public DecideApprovalTests()
    {
        _github.Labels.UnionWith(["forge", "spec-review", "ready-for-dev"]);
        _github.PlanPullRequest = new PullRequestInfo(PlanPr, Head);
        _github.Writers[Approver] = new WriterFacts(Approver, "User", "write");
        _github.Roles[Approver] = "write";
        _github.Comments[PlanPr] = [Planner("ready-for-review", "10:00")];
    }

    private static IssueComment Planner(string status, string time, string? author = Bot, string? commitLine = null) =>
        new(author, $"2026-12-01T{time}:00Z", $"## Planner result: {status}\n{(commitLine is null ? string.Empty : "\n" + commitLine + "\n")}\n```json\n{{}}\n```\n");

    private static string Commit(string sha) => $"Plan commit: {sha}";

    private void PlanComments(params IssueComment[] comments) => _github.Comments[PlanPr] = [.. comments];

    private async Task<ApprovalOutcome> Decide(ApprovalPolicy? policy = null, string approver = Approver) =>
        await new DecideApproval(_github, _reader, policy ?? new ApprovalPolicy(null, null), Bot)
            .ExecuteAsync(Request, approver, CancellationToken.None);

    private static void AssertRefused(ApprovalOutcome outcome, ApprovalRefusal refusal)
    {
        Assert.Equal(ApprovalVerdict.Refused, outcome.Verdict);
        Assert.Equal(refusal, outcome.Refusal);
        Assert.Null(outcome.Binding);
        Assert.True(outcome.RemovesReadyForDev);
        Assert.False(outcome.IsHonoured);
    }

    // ---- the approver: a human with write access, else the event is ignored (orchestrate.py:372-393, 632-634)

    [Fact]
    public async Task AWriterWhoDidNotOpenTheRequestIsHonouredAndTheCoderRuns()
    {
        var outcome = await Decide();

        Assert.True(outcome.IsHonoured);
        Assert.False(outcome.RemovesReadyForDev);
        Assert.Equal(Transition.Send(Stage.Coder, ResultThread.PlanPullRequest, StateEffect.Remove(StateLabel.SpecReview)), outcome.Next);
    }

    [Theory]
    [InlineData("Bot", "write")]
    [InlineData("User", "read")]
    [InlineData("User", "triage")]
    [InlineData("User", "maintain")]
    [InlineData("User", null)]
    [InlineData(null, "write")]
    public async Task AnApproverWhoIsNotAHumanWriterIsIgnoredAndNothingElseIsRead(string? accountType, string? permission)
    {
        _github.Writers[Approver] = new WriterFacts(Approver, accountType, permission);

        var outcome = await Decide();

        Assert.Equal(ApprovalVerdict.Ignored, outcome.Verdict);
        Assert.Equal(Reason.SenderNotAuthorised, outcome.IgnoredReason);
        Assert.Null(outcome.Policy);
        Assert.Null(outcome.Facts);
        Assert.False(outcome.RemovesReadyForDev);
        Assert.Null(outcome.Next);
        Assert.Equal([nameof(IGitHubReader.GetWriterAsync)], _github.Calls);
        Assert.Empty(_reader.Reads);
    }

    [Fact]
    public async Task AnApproverWhoseLookupFailedIsIgnored()
    {
        var outcome = await Decide(approver: "stranger");

        Assert.Equal(ApprovalVerdict.Ignored, outcome.Verdict);
    }

    [Fact]
    public async Task AnAdminApproverIsAuthorisedToo()
    {
        _github.Writers[Approver] = new WriterFacts(Approver, "User", "admin");

        Assert.True((await Decide()).IsHonoured);
    }

    // ---- no self-approval (orchestrate.py:476-483; B-ORCH-070)

    [Fact]
    public async Task TheRequesterCannotApproveTheirOwnPlanComparedWithoutCase()
    {
        _github.Requester = "ALICE";

        AssertRefused(await Decide(), ApprovalRefusal.SelfApproval);
    }

    [Fact]
    public async Task AnUnknownRequesterIsRefusedBecauseItFailsClosed()
    {
        _github.Requester = string.Empty;

        AssertRefused(await Decide(), ApprovalRefusal.RequesterUnknown);
    }

    [Fact]
    public async Task SelfApprovalIsAllowedByTheEngineSettingAndTheRequesterIsNotRead()
    {
        _github.Requester = Approver;

        var outcome = await Decide(new ApprovalPolicy("true", null));

        Assert.True(outcome.IsHonoured);
        Assert.DoesNotContain(nameof(IGitHubReader.GetRequesterAsync), _github.Calls);
    }

    // ---- the request and its plan (orchestrate.py:471-495; B-ORCH-072, 073, 074)

    [Fact]
    public async Task ARequestNotAwaitingApprovalIsRefused()
    {
        _github.Labels.Remove("spec-review");

        AssertRefused(await Decide(), ApprovalRefusal.NotAwaitingApproval);
    }

    [Fact]
    public async Task NoOpenPlanPullRequestIsRefused()
    {
        _github.PlanPullRequest = null;

        AssertRefused(await Decide(), ApprovalRefusal.NoPlanPullRequest);
    }

    [Fact]
    public async Task NoPlannerResultIsRefused()
    {
        PlanComments();

        AssertRefused(await Decide(), ApprovalRefusal.NoPlannerResult);
    }

    [Theory]
    [InlineData("needs-clarification")]
    [InlineData("blocked")]
    public async Task APlanThatIsNotReadyForReviewIsRefused(string status)
    {
        PlanComments(Planner(status, "10:00"));

        AssertRefused(await Decide(), ApprovalRefusal.PlanNotReadyForReview);
    }

    [Fact]
    public async Task APlannerResultTheReaderRefusesIsAPlanWithAnUnknownStatus()
    {
        PlanComments(new IssueComment(Bot, "2026-12-01T10:00:00Z", "## Planner result: ready-for-review\n\nMALFORMED\n"));

        AssertRefused(await Decide(), ApprovalRefusal.PlanNotReadyForReview);
    }

    [Fact]
    public async Task APlannerResultWhoseBlockNamesAnotherAgentIsAPlanWithAnUnknownStatus()
    {
        _reader.AgentOverride = "coder";

        AssertRefused(await Decide(), ApprovalRefusal.PlanNotReadyForReview);
    }

    // ---- trust is by the bot login only

    [Fact]
    public async Task AnImpostorPlannerResultIsNeverReadAndCannotSupplyAPlan()
    {
        PlanComments(Planner("ready-for-review", "10:00", author: "mallory"), Planner("ready-for-review", "10:05", author: null));

        AssertRefused(await Decide(), ApprovalRefusal.NoPlannerResult);
        Assert.Empty(_reader.Reads);
    }

    [Fact]
    public async Task AnImpostorCannotOverrideTheBotsPlanEvenWhenNewer()
    {
        PlanComments(Planner("needs-clarification", "10:00"), Planner("ready-for-review", "11:00", author: "mallory"));

        AssertRefused(await Decide(), ApprovalRefusal.PlanNotReadyForReview);
    }

    [Fact]
    public async Task ABotLoginThatIsOnlyCloseToTheBotsIsAnImpostor()
    {
        PlanComments(Planner("ready-for-review", "10:00", author: "Forge[bot]"), Planner("ready-for-review", "10:05", author: "forge[bot] "));

        AssertRefused(await Decide(), ApprovalRefusal.NoPlannerResult);
    }

    [Fact]
    public async Task AnImpostorsCommitLineCannotBindTheApproval()
    {
        // The bot's own result has no line; mallory's newer comment has one that would not match. It is never read.
        PlanComments(Planner("ready-for-review", "10:00"), Planner("ready-for-review", "11:00", author: "mallory", commitLine: Commit(OtherHead)));

        Assert.True((await Decide()).IsHonoured);
    }

    [Fact]
    public async Task AUserCommentThatMerelyLooksLikeAPlannerHeadingIsIgnored()
    {
        PlanComments(new IssueComment("alice", "2026-12-01T10:00:00Z", "## Planner result: ready-for-review\n"));

        AssertRefused(await Decide(), ApprovalRefusal.NoPlannerResult);
    }

    // ---- duplicate or repeated results: the newest trusted Planner result decides

    [Fact]
    public async Task TheNewestTrustedPlannerResultDecidesWhateverTheOrderOfTheComments()
    {
        PlanComments(Planner("ready-for-review", "11:00"), Planner("needs-clarification", "10:00"));

        Assert.True((await Decide()).IsHonoured);

        PlanComments(Planner("needs-clarification", "11:00"), Planner("ready-for-review", "10:00"));

        AssertRefused(await Decide(), ApprovalRefusal.PlanNotReadyForReview);
    }

    [Fact]
    public async Task ResultsOnTheIssueAndOnThePlanPullRequestAreBothConsidered()
    {
        _github.Comments[Issue] = [Planner("needs-clarification", "12:00")];

        AssertRefused(await Decide(), ApprovalRefusal.PlanNotReadyForReview);
    }

    [Fact]
    public async Task TwoResultsWithTheSameTimeAreDecidedByTheLaterOneRead()
    {
        PlanComments(Planner("ready-for-review", "10:00"), Planner("blocked", "10:00"));

        AssertRefused(await Decide(), ApprovalRefusal.PlanNotReadyForReview);
    }

    [Fact]
    public async Task ARepeatedApprovalGivesTheSameDecision()
    {
        var first = await Decide();
        var second = await Decide();

        Assert.Equal(first, second);
    }

    // ---- the plan's paths and tasks (orchestrate.py:513-535; B-ORCH-031, 080)

    [Fact]
    public async Task APlanWithAnEmptyPathListIsRefused()
    {
        _reader.Plan = new PlanSummary([], "2", "0");

        AssertRefused(await Decide(), ApprovalRefusal.NoDeclaredPaths);
    }

    [Fact]
    public async Task APlanWhosePathsAreAllBlankIsRefused()
    {
        _reader.Plan = new PlanSummary(["", "  "], "2", "0");

        AssertRefused(await Decide(), ApprovalRefusal.NoDeclaredPaths);
    }

    [Fact]
    public async Task APlanWhosePathsCannotBeReadIsRefusedAsHavingNone()
    {
        _reader.Plan = new PlanSummary(null, "2", "0");

        AssertRefused(await Decide(), ApprovalRefusal.NoDeclaredPaths);
    }

    [Fact]
    public async Task InfrastructureTasksRefuseTheApproval()
    {
        _reader.Plan = new PlanSummary(["src/"], "2", "1");

        AssertRefused(await Decide(), ApprovalRefusal.InfrastructureTasks);
    }

    [Theory]
    [InlineData("0")]
    [InlineData("")]
    [InlineData("many")]
    public async Task NoApplicationTasksIsHonouredAsABlockNotACoderRun(string appTasks)
    {
        _reader.Plan = new PlanSummary(["src/"], appTasks, "0");

        var outcome = await Decide();

        Assert.True(outcome.IsHonoured);
        Assert.Equal(Transition.Block(Reason.NoApplicationTasks), outcome.Next);
    }

    // ---- sensitive paths need admin or maintain (orchestrate.py:497-511; B-ORCH-076, 077)

    [Fact]
    public async Task ASensitivePlanApprovedByAWriteRoleIsRefusedWithTheSensitivePaths()
    {
        _reader.Plan = new PlanSummary(["infra/main.tf", "src/app/"], "1", "0");
        _github.ChangedFiles = ["src/app/a.cs"];

        var outcome = await Decide(new ApprovalPolicy(null, "infra/"));

        AssertRefused(outcome, ApprovalRefusal.SensitiveNeedsAdminOrMaintain);
        Assert.Equal(["infra/main.tf"], outcome.Policy!.SensitivePaths);
    }

    [Fact]
    public async Task ASensitiveFileOnlyInTheChangedFilesIsFoundToo()
    {
        _github.ChangedFiles = ["INFRA/x.tf"];

        AssertRefused(await Decide(new ApprovalPolicy(null, "infra/")), ApprovalRefusal.SensitiveNeedsAdminOrMaintain);
    }

    [Theory]
    [InlineData("admin")]
    [InlineData("maintain")]
    public async Task ASensitivePlanIsHonouredForAnAdminOrMaintainApprover(string role)
    {
        _github.ChangedFiles = ["infra/x.tf"];
        _github.Roles[Approver] = role;

        Assert.True((await Decide(new ApprovalPolicy(null, "infra/"))).IsHonoured);
    }

    [Fact]
    public async Task AnUnknownRoleFailsClosedOnASensitivePlan()
    {
        _github.ChangedFiles = ["infra/x.tf"];
        _github.Roles.Remove(Approver);

        AssertRefused(await Decide(new ApprovalPolicy(null, "infra/")), ApprovalRefusal.SensitiveNeedsAdminOrMaintain);
    }

    [Fact]
    public async Task UnreadableChangedFilesFailClosedWhenSensitivePathsAreConfigured()
    {
        _github.ChangedFiles = null;

        AssertRefused(await Decide(new ApprovalPolicy(null, "infra/")), ApprovalRefusal.PlanPathsUnreadable);
    }

    [Fact]
    public async Task WithoutSensitivePathsNeitherTheChangedFilesNorTheRoleAreRead()
    {
        var outcome = await Decide();

        Assert.True(outcome.IsHonoured);
        Assert.DoesNotContain(nameof(IGitHubReader.GetChangedFilesAsync), _github.Calls);
        Assert.DoesNotContain(nameof(IGitHubReader.GetRoleNameAsync), _github.Calls);
    }

    // ---- the plan binding (ADR-0047 decision 7)

    [Fact]
    public async Task AHeadEqualToThePlanCommitIsHonoured()
    {
        PlanComments(Planner("ready-for-review", "10:00", commitLine: Commit(Head)));

        Assert.True((await Decide()).IsHonoured);
    }

    [Fact]
    public async Task TheCommitIsComparedWithoutRegardToHexCase()
    {
        PlanComments(Planner("ready-for-review", "10:00", commitLine: Commit(Head.ToUpperInvariant())));

        Assert.True((await Decide()).IsHonoured);
    }

    [Fact]
    public async Task AHeadThatIsNotThePlanCommitIsRefused()
    {
        PlanComments(Planner("ready-for-review", "10:00", commitLine: Commit(OtherHead)));

        var outcome = await Decide();

        Assert.Equal(ApprovalVerdict.Refused, outcome.Verdict);
        Assert.Equal(PlanBindingRefusal.PlanCommitMismatch, outcome.Binding);
        Assert.True(outcome.Policy!.IsApproved);
        Assert.True(outcome.RemovesReadyForDev);
        Assert.Null(outcome.Next);
    }

    [Fact]
    public async Task AnUnknownHeadFailsClosedWhenThereIsAPlanCommit()
    {
        _github.PlanPullRequest = new PullRequestInfo(PlanPr, string.Empty);
        PlanComments(Planner("ready-for-review", "10:00", commitLine: Commit(Head)));

        Assert.Equal(PlanBindingRefusal.PlanCommitMismatch, (await Decide()).Binding);
    }

    [Theory]
    [InlineData("Plan commit: 0123456789abcdef")]
    [InlineData("Plan commit: zzzz456789abcdef0123456789abcdef01234567")]
    [InlineData("Plan commit:  0123456789abcdef0123456789abcdef01234567")]
    [InlineData("Plan commit: 0123456789abcdef0123456789abcdef01234567 and more")]
    [InlineData("Plan commit:")]
    public async Task AMalformedPlanCommitLineIsRefusedNotIgnored(string line)
    {
        PlanComments(Planner("ready-for-review", "10:00", commitLine: line));

        var outcome = await Decide();

        Assert.Equal(ApprovalVerdict.Refused, outcome.Verdict);
        Assert.Equal(PlanBindingRefusal.PlanCommitMalformed, outcome.Binding);
    }

    [Fact]
    public async Task AResultWithoutTheLineIsAPlanPostedBeforeTheBindingAndIsReadAsBefore()
    {
        PlanComments(Planner("ready-for-review", "10:00"));
        _github.PlanPullRequest = new PullRequestInfo(PlanPr, OtherHead);

        Assert.True((await Decide()).IsHonoured);
    }

    [Fact]
    public async Task ALineInsideTheAgentsBodyIsNotTheBinding()
    {
        var body = $"## Planner result: ready-for-review\n\n```json\n{{}}\n```\n\nSome text.\n{Commit(OtherHead)}\n";
        PlanComments(new IssueComment(Bot, "2026-12-01T10:00:00Z", body));

        Assert.True((await Decide()).IsHonoured);
    }

    [Fact]
    public async Task OnlyTheLineDirectlyUnderTheHeadingCounts()
    {
        var body = $"## Planner result: ready-for-review\n\n{Commit(Head)}\n{Commit(OtherHead)}\n\n```json\n{{}}\n```\n";
        PlanComments(new IssueComment(Bot, "2026-12-01T10:00:00Z", body));

        Assert.True((await Decide()).IsHonoured);
    }

    [Fact]
    public async Task TheBindingFollowsTheNewestTrustedPlannerResult()
    {
        // An older plan bound to another commit no longer matters once a newer plan is posted for the current head.
        PlanComments(Planner("ready-for-review", "10:00", commitLine: Commit(OtherHead)), Planner("ready-for-review", "11:00", commitLine: Commit(Head)));
        Assert.True((await Decide()).IsHonoured);

        PlanComments(Planner("ready-for-review", "10:00", commitLine: Commit(Head)), Planner("ready-for-review", "11:00", commitLine: Commit(OtherHead)));
        Assert.Equal(PlanBindingRefusal.PlanCommitMismatch, (await Decide()).Binding);
    }

    [Fact]
    public async Task APolicyRefusalKeepsItsReasonEvenWhenTheHeadAlsoMismatches()
    {
        _reader.Plan = new PlanSummary([], "1", "0");
        PlanComments(Planner("ready-for-review", "10:00", commitLine: Commit(OtherHead)));

        AssertRefused(await Decide(), ApprovalRefusal.NoDeclaredPaths);
    }

    [Fact]
    public async Task TheBindingAlsoRefusesAPlanThatWouldBlockForNoApplicationTasks()
    {
        _reader.Plan = new PlanSummary(["src/"], "0", "0");
        PlanComments(Planner("ready-for-review", "10:00", commitLine: Commit(OtherHead)));

        var outcome = await Decide();

        Assert.Equal(ApprovalVerdict.Refused, outcome.Verdict);
        Assert.Equal(PlanBindingRefusal.PlanCommitMismatch, outcome.Binding);
    }

    // ---- read-only

    [Fact]
    public void TheUseCaseTakesNoWriterPort()
    {
        var parameters = typeof(DecideApproval).GetConstructors().Single().GetParameters().Select(p => p.ParameterType);

        Assert.DoesNotContain(typeof(IGitHubWriter), parameters);
    }
}
