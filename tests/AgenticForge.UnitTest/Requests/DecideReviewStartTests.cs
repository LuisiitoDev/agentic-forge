using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Application.Requests;
using AgenticForge.Domain.Paths;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// The third use case: whether the Reviewer may start, read through in-memory ports. Parity with `start_review` of
/// orchestrate.py:430-456 and the characterisation tests B-ORCH-052, 054 and 107, plus the plan binding of ADR-0047 decision 7.
/// </summary>
public class DecideReviewStartTests
{
    private const string Bot = "forge[bot]";
    private const int Issue = 12;
    private const int PlanPr = 7;
    private const string Head = "0123456789abcdef0123456789abcdef01234567";
    private const string OtherHead = "fedcba9876543210fedcba9876543210fedcba98";
    private static readonly RequestRef Request = new("o/r", Issue);

    private readonly FakeGitHubReader _github = new();
    private readonly FakeResultReader _reader = new();
    private readonly FakePlanBranchHistory _history = new();

    public DecideReviewStartTests()
    {
        _github.PlanPullRequest = new PullRequestInfo(PlanPr, Head);
        _github.ChangedFiles = ["src/app/a.cs"];
        _github.Comments[PlanPr] = [Planner("10:00")];
    }

    private static IssueComment Planner(string time, string? author = Bot, string? commitLine = null) =>
        new(author, $"2026-12-01T{time}:00Z", $"## Planner result: ready-for-review\n{(commitLine is null ? string.Empty : "\n" + commitLine + "\n")}\n```json\n{{}}\n```\n");

    private static string Commit(string sha) => $"Plan commit: {sha}";

    private async Task<ReviewStartOutcome> Decide(string? sensitive = null) =>
        await new DecideReviewStart(_github, _reader, _history, new SensitivePaths(sensitive), Bot)
            .ExecuteAsync(Request, CancellationToken.None);

    private static void AssertBlocked(ReviewStartOutcome outcome, Reason reason)
    {
        Assert.Equal(ReviewStartVerdict.Blocked, outcome.Verdict);
        Assert.False(outcome.IsAllowed);
        Assert.Equal(reason, outcome.Reason);
        Assert.Equal(Transition.Block(reason), outcome.Next);
        Assert.Null(outcome.Binding);
    }

    [Fact]
    public async Task ChangesInsideTheApprovedPathsAllowTheReviewerOnThePlanPullRequest()
    {
        var outcome = await Decide();

        Assert.True(outcome.IsAllowed);
        Assert.Equal(Transition.Send(Stage.Reviewer, ResultThread.PlanPullRequest, StateEffect.Keep), outcome.Next);
        Assert.Empty(outcome.Files);
        Assert.Null(outcome.Binding);
    }

    [Fact]
    public async Task TheRequestFolderIsAlwaysInScope()
    {
        _github.ChangedFiles = ["src/app/a.cs", ".forge/requests/12/notes.md"];

        Assert.True((await Decide()).IsAllowed);
    }

    // ---- the scope check (DR-023)

    [Fact]
    public async Task AFileOutsideTheApprovedPathsBlocksAndIsNamed()
    {
        _github.ChangedFiles = ["src/app/a.cs", "docs/x.md", "src/application/b.cs"];

        var outcome = await Decide();

        AssertBlocked(outcome, Reason.OutOfScope);
        Assert.Equal(["docs/x.md", "src/application/b.cs"], outcome.Files);
    }

    [Fact]
    public async Task AnotherRequestsFolderAndATraversalAreOutOfScope()
    {
        _github.ChangedFiles = [".forge/requests/13/n.md", "src/app/../../etc/x"];

        var outcome = await Decide();

        AssertBlocked(outcome, Reason.OutOfScope);
        Assert.Equal(2, outcome.Files.Count);
    }

    // ---- the sensitive re-check (DR-024)

    [Fact]
    public async Task ASensitiveFileThePlanDidNotDeclareBlocksEvenInsideAWiderPath()
    {
        _reader.Plan = new PlanSummary(["src/"], "1", "0");
        _github.ChangedFiles = ["src/app/a.cs", "src/auth/login.cs"];

        var outcome = await Decide(sensitive: "src/auth");

        AssertBlocked(outcome, Reason.UnapprovedSensitive);
        Assert.Equal(["src/auth/login.cs"], outcome.Files);
    }

    [Fact]
    public async Task ASensitiveFileThePlanDeclaredIsAllowed()
    {
        _reader.Plan = new PlanSummary(["src/", "src/auth/"], "1", "0");
        _github.ChangedFiles = ["src/auth/login.cs"];

        Assert.True((await Decide(sensitive: "src/auth")).IsAllowed);
    }

    [Fact]
    public async Task WithNoSensitivePathsConfiguredASensitiveLookingFileIsAllowed()
    {
        _reader.Plan = new PlanSummary(["src/"], "1", "0");
        _github.ChangedFiles = ["src/auth/login.cs"];

        Assert.True((await Decide()).IsAllowed);
    }

    // ---- no plan pull request (B-ORCH-107)

    [Fact]
    public async Task NoOpenPlanPullRequestBlocksAndNothingElseIsRead()
    {
        _github.PlanPullRequest = null;

        var outcome = await Decide();

        AssertBlocked(outcome, Reason.NoPlanPullRequestForReview);
        Assert.Null(outcome.Gate);
        Assert.Null(outcome.Facts);
        Assert.Empty(_github.Calls);
        Assert.Empty(_reader.Reads);
    }

    // ---- unreadable facts fail closed (B-ORCH-052, 054)

    [Fact]
    public async Task ChangedFilesThatCannotBeListedBlock()
    {
        _github.ChangedFiles = null;

        AssertBlocked(await Decide(), Reason.FilesUnreadable);
    }

    [Fact]
    public async Task AMissingPlannerResultBlocksAsAnUnreadablePlan()
    {
        _github.Comments[PlanPr] = [];

        AssertBlocked(await Decide(), Reason.PlanUnreadable);
    }

    [Fact]
    public async Task APlannerResultTheReaderRefusesBlocksAsAnUnreadablePlan()
    {
        _github.Comments[PlanPr] = [new IssueComment(Bot, "2026-12-01T10:00:00Z", "## Planner result: ready-for-review\nMALFORMED")];

        AssertBlocked(await Decide(), Reason.PlanUnreadable);
    }

    [Fact]
    public async Task APlannerBlockThatNamesAnotherAgentBlocksAsAnUnreadablePlan()
    {
        _reader.AgentOverride = "coder";

        AssertBlocked(await Decide(), Reason.PlanUnreadable);
    }

    [Fact]
    public async Task APlanWhosePathsCannotBeReadBlocksAsAnUnreadablePlan()
    {
        _reader.Plan = new PlanSummary(null, "1", "0");

        AssertBlocked(await Decide(), Reason.PlanUnreadable);
    }

    [Fact]
    public async Task APlanWithNoPathsLeavesEveryFileOutOfScope()
    {
        _reader.Plan = new PlanSummary([], "1", "0");

        AssertBlocked(await Decide(), Reason.OutOfScope);
    }

    [Fact]
    public async Task UnreadableFilesAreReportedBeforeAnUnreadablePlan()
    {
        _github.ChangedFiles = null;
        _github.Comments[PlanPr] = [];

        AssertBlocked(await Decide(), Reason.FilesUnreadable);
    }

    // ---- trust by bot login only

    [Fact]
    public async Task AnImpostorPlannerResultIsNeverReadAndTheBotsOneStands()
    {
        var impostor = Planner("11:00", "mallory", "Impostor line");
        _reader.PlansByBody[impostor.Body] = new PlanSummary(["docs/"], "1", "0");
        _github.Comments[PlanPr] = [Planner("10:00"), impostor];

        Assert.True((await Decide()).IsAllowed);
        Assert.All(_reader.Reads, body => Assert.Equal(Planner("10:00").Body, body));
    }

    [Fact]
    public async Task OnlyAnImpostorPlannerResultMeansNoPlan()
    {
        _github.Comments[PlanPr] = [Planner("10:00", "mallory")];

        AssertBlocked(await Decide(), Reason.PlanUnreadable);
        Assert.Empty(_reader.Reads);
    }

    [Fact]
    public async Task ThePlannerResultOnTheIssueCountsAndTheNewestWins()
    {
        var newer = Planner("11:00");
        _github.Comments[Issue] = [newer];
        _github.Comments[PlanPr] = [Planner("10:00")];
        _reader.PlansByBody[newer.Body] = new PlanSummary(["docs/"], "1", "0");

        AssertBlocked(await Decide(), Reason.OutOfScope);
    }

    // ---- plan binding (ADR-0047 decision 7)

    [Fact]
    public async Task AMatchingPlanCommitIsAllowedComparedWithoutCase()
    {
        _github.Comments[PlanPr] = [Planner("10:00", commitLine: Commit(Head.ToUpperInvariant()))];

        Assert.True((await Decide()).IsAllowed);
    }

    [Fact]
    public async Task AHeadEqualToThePlanCommitNeverReadsTheHistory()
    {
        _github.Comments[PlanPr] = [Planner("10:00", commitLine: Commit(Head))];

        Assert.True((await Decide()).IsAllowed);
        Assert.Empty(_history.Queries);
    }

    [Fact]
    public async Task ADescendantThroughEngineCommitsOnlyIsAllowed()
    {
        _github.Comments[PlanPr] = [Planner("10:00", commitLine: Commit(OtherHead))];
        _history.Relation = new PlanBranchRelation(true, true);

        var outcome = await Decide();

        Assert.True(outcome.IsAllowed);
        Assert.Equal([("o/r", OtherHead, Head)], _history.Queries);
    }

    [Fact]
    public async Task ACommitByAnotherIdentityAfterThePlanCommitRefusesTheReview()
    {
        _github.Comments[PlanPr] = [Planner("10:00", commitLine: Commit(OtherHead))];
        _history.Relation = new PlanBranchRelation(true, false);

        var outcome = await Decide();

        Assert.False(outcome.IsAllowed);
        Assert.Equal(PlanBindingRefusal.CommitsByOthers, outcome.Binding);
        Assert.Null(outcome.Next);
    }

    [Fact]
    public async Task APlanCommitThatIsNotAnAncestorRefusesTheReview()
    {
        _github.Comments[PlanPr] = [Planner("10:00", commitLine: Commit(OtherHead))];
        _history.Relation = new PlanBranchRelation(false, true);

        var outcome = await Decide();

        Assert.False(outcome.IsAllowed);
        Assert.Equal(PlanBindingRefusal.NotDescendant, outcome.Binding);
    }

    [Fact]
    public async Task UnreadableHistoryRefusesTheReview()
    {
        _github.Comments[PlanPr] = [Planner("10:00", commitLine: Commit(OtherHead))];
        _history.Relation = null;

        var outcome = await Decide();

        Assert.False(outcome.IsAllowed);
        Assert.Equal(PlanBindingRefusal.HistoryUnreadable, outcome.Binding);
    }

    [Fact]
    public async Task AMalformedPlanCommitRefusesTheReview()
    {
        _github.Comments[PlanPr] = [Planner("10:00", commitLine: "Plan commit: abc")];

        Assert.Equal(PlanBindingRefusal.PlanCommitMalformed, (await Decide()).Binding);
        Assert.Empty(_history.Queries);
    }

    [Fact]
    public async Task APlanCommitLineByAnImpostorIsNotAClaim()
    {
        _github.Comments[PlanPr] = [Planner("10:00"), Planner("11:00", "mallory", Commit(OtherHead))];

        Assert.True((await Decide()).IsAllowed);
        Assert.Empty(_history.Queries);
    }

    [Fact]
    public async Task AGateBlockKeepsItsReasonWhenTheBindingWouldAlsoFail()
    {
        _github.Comments[PlanPr] = [Planner("10:00", commitLine: Commit(OtherHead))];
        _github.ChangedFiles = ["docs/x.md"];
        _history.Relation = new PlanBranchRelation(false, false);

        AssertBlocked(await Decide(), Reason.OutOfScope);
        Assert.Empty(_history.Queries);
    }

    [Fact]
    public async Task ANoClaimPlanPostedBeforeTheLineIsReadAsBeforeAndNeverReadsTheHistory()
    {
        _history.Relation = null;

        Assert.True((await Decide()).IsAllowed);
        Assert.Empty(_history.Queries);
    }

    // ---- idempotence and read-only

    [Fact]
    public async Task ARepeatedDecisionIsTheSame()
    {
        var first = await Decide();
        var second = await Decide();

        Assert.Equal(first.Verdict, second.Verdict);
        Assert.Equal(first.Next, second.Next);
        Assert.Equal(first.Files, second.Files);
        Assert.Equal(first.Binding, second.Binding);
    }

    [Fact]
    public async Task OnlyTheChangedFilesAreListedAndNoApproverIsLookedUp()
    {
        await Decide();

        Assert.Equal([nameof(IGitHubReader.GetChangedFilesAsync)], _github.Calls.Distinct());
    }
}
