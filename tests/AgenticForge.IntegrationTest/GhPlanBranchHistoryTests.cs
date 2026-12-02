using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Infrastructure.GitHub;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class GhPlanBranchHistoryTests
{
    private const string Engine = "forge-agent@users.noreply.github.com";
    private static readonly string Plan = new('a', 40);
    private static readonly string Head = new('b', 40);
    private static readonly CancellationToken None = CancellationToken.None;

    private static string Commit(string author, string? committer, char sha = 'c') =>
        $"{{\"sha\":\"{new string(sha, 40)}\",\"author\":{Json(author)},\"committer\":{Json(committer)}}}";

    private static string Json(string? value) => value is null ? "null" : "\"" + value + "\"";

    private static string Page(string status, long ahead, long total, string? mergeBase, params string[] commits) =>
        $"{{\"status\":\"{status}\",\"ahead_by\":{ahead},\"total_commits\":{total},\"merge_base\":{Json(mergeBase)},\"commits\":[{string.Join(",", commits)}]}}";

    private static Task<PlanBranchRelation?> Run(FakeGhRunner runner, string repo = "octo/target", string? plan = null, string? head = null) =>
        new GhPlanBranchHistory(runner).GetRelationAsync(repo, plan ?? Plan, head ?? Head, None);

    [Fact]
    public async Task IdenticalIsAnAncestorWithNothingForeign()
    {
        var runner = FakeGhRunner.Returning(Page("identical", 0, 0, Plan));
        Assert.Equal(new PlanBranchRelation(true, true), await Run(runner));
        var call = runner.Calls.Single();
        Assert.Equal($"repos/octo/target/compare/{Plan}...{Head}?per_page=100", call[1]);
        Assert.Contains("--paginate", call);
    }

    [Fact]
    public async Task AheadByEngineOnlyCommits()
    {
        var output = Page("ahead", 2, 2, Plan, Commit(Engine, Engine, 'c'), Commit(Engine, Engine, 'd'));
        Assert.Equal(new PlanBranchRelation(true, true), await Run(FakeGhRunner.Returning(output)));
    }

    [Fact]
    public async Task AheadWithOneForeignCommit()
    {
        var output = Page("ahead", 2, 2, Plan, Commit(Engine, Engine), Commit("someone@example.com", "someone@example.com", 'd'));
        Assert.Equal(new PlanBranchRelation(true, false), await Run(FakeGhRunner.Returning(output)));
    }

    [Theory]
    [InlineData("forge-agent@users.noreply.github.com", "someone@example.com")]
    [InlineData("someone@example.com", "forge-agent@users.noreply.github.com")]
    [InlineData("Forge-Agent@users.noreply.github.com", "forge-agent@users.noreply.github.com")]
    [InlineData(" forge-agent@users.noreply.github.com", "forge-agent@users.noreply.github.com")]
    [InlineData("forge-agent@users.noreply.github.com", null)]
    public async Task EitherEmailOtherThanTheEngineIsForeign(string author, string? committer)
    {
        var output = Page("ahead", 1, 1, Plan, Commit(author, committer));
        Assert.Equal(new PlanBranchRelation(true, false), await Run(FakeGhRunner.Returning(output)));
    }

    [Fact]
    public async Task ANonStringEmailIsForeign()
    {
        var output = Page("ahead", 1, 1, Plan, $"{{\"sha\":\"{new string('c', 40)}\",\"author\":5,\"committer\":\"{Engine}\"}}");
        Assert.Equal(new PlanBranchRelation(true, false), await Run(FakeGhRunner.Returning(output)));
    }

    [Theory]
    [InlineData("diverged")]
    [InlineData("behind")]
    public async Task DivergedOrBehindIsNotAnAncestor(string status)
    {
        var output = Page(status, 1, 1, new string('e', 40), Commit(Engine, Engine));
        Assert.Equal(new PlanBranchRelation(false, false), await Run(FakeGhRunner.Returning(output)));
    }

    [Fact]
    public async Task AheadWithAnotherMergeBaseIsUnreadable()
    {
        var output = Page("ahead", 1, 1, new string('e', 40), Commit(Engine, Engine));
        Assert.Null(await Run(FakeGhRunner.Returning(output)));
    }

    [Fact]
    public async Task PagesAreMerged()
    {
        var output = Page("ahead", 2, 2, Plan, Commit(Engine, Engine, 'c')) + "\n" + Page("ahead", 2, 2, Plan, Commit(Engine, Engine, 'd'));
        Assert.Equal(new PlanBranchRelation(true, true), await Run(FakeGhRunner.Returning(output)));
    }

    [Fact]
    public async Task AForeignCommitOnALaterPageIsSeen()
    {
        var output = Page("ahead", 2, 2, Plan, Commit(Engine, Engine, 'c')) + "\n" + Page("ahead", 2, 2, Plan, Commit("x@y.z", "x@y.z", 'd'));
        Assert.Equal(new PlanBranchRelation(true, false), await Run(FakeGhRunner.Returning(output)));
    }

    [Fact]
    public async Task FewerCommitsThanTheCompareReportsIsTruncated()
    {
        Assert.Null(await Run(FakeGhRunner.Returning(Page("ahead", 300, 300, Plan, Commit(Engine, Engine)))));
    }

    [Fact]
    public async Task PagesThatDisagreeAreUnreadable()
    {
        var output = Page("ahead", 2, 2, Plan, Commit(Engine, Engine, 'c')) + "\n" + Page("ahead", 3, 3, Plan, Commit(Engine, Engine, 'd'));
        Assert.Null(await Run(FakeGhRunner.Returning(output)));
    }

    [Theory]
    [InlineData("")]
    [InlineData("not json")]
    [InlineData("[]")]
    [InlineData("{\"status\":\"ahead\"}")]
    [InlineData("{\"status\":\"weird\",\"ahead_by\":0,\"total_commits\":0,\"merge_base\":null,\"commits\":[]}")]
    [InlineData("{\"status\":\"ahead\",\"ahead_by\":1,\"total_commits\":1,\"merge_base\":null,\"commits\":[5]}")]
    [InlineData("{\"status\":\"ahead\",\"ahead_by\":1,\"total_commits\":1,\"merge_base\":null,\"commits\":{}}")]
    public async Task MalformedOutputIsNull(string output)
    {
        Assert.Null(await Run(FakeGhRunner.Returning(output)));
    }

    [Fact]
    public async Task AFailingGhIsNull()
    {
        Assert.Null(await Run(FakeGhRunner.Failing()));
    }

    [Fact]
    public async Task ARunnerThatCannotStartIsNull()
    {
        var runner = new FakeGhRunner(_ => throw new InvalidOperationException("no gh"));
        Assert.Null(await Run(runner));
    }

    [Fact]
    public async Task CancellationIsNotSwallowed()
    {
        var runner = new FakeGhRunner(_ => throw new OperationCanceledException());
        await Assert.ThrowsAsync<OperationCanceledException>(() => Run(runner));
    }

    [Theory]
    [InlineData("octo", null, null)]
    [InlineData("octo/../x", null, null)]
    [InlineData("octo/target?x=1", null, null)]
    [InlineData("octo/target", "abc", null)]
    [InlineData("octo/target", null, "abc")]
    [InlineData("octo/target", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", null)]
    [InlineData("octo/target", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/../x", null)]
    [InlineData("octo/target", "", null)]
    public async Task BadInputsNeverCallGh(string repo, string? plan, string? head)
    {
        var runner = FakeGhRunner.Returning(Page("identical", 0, 0, Plan));
        Assert.Null(await Run(runner, repo, plan, head));
        Assert.Empty(runner.Calls);
    }

    [Fact]
    public async Task ANullRepositoryNeverCallsGh()
    {
        var runner = FakeGhRunner.Returning(Page("identical", 0, 0, Plan));
        Assert.Null(await new GhPlanBranchHistory(runner).GetRelationAsync(null!, Plan, Head, None));
        Assert.Empty(runner.Calls);
    }
}
