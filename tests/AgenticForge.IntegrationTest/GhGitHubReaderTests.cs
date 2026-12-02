using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Infrastructure.GitHub;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class GhGitHubReaderTests
{
    private static readonly RequestRef Request = new("octo/target", 7);
    private static readonly CancellationToken None = CancellationToken.None;
    private const string Sha = "0123456789abcdef0123456789abcdef01234567";

    [Fact]
    public async Task LabelsAreReadFromJsonLinesIncludingOddNames()
    {
        var runner = FakeGhRunner.Returning("\"forge\"\n\"needs: \\\"x\\\"\\nnew\"\n\"--help\"\n");
        var labels = await new GhGitHubReader(runner).GetLabelsAsync(Request, None);

        Assert.Equal(["--help", "forge", "needs: \"x\"\nnew"], labels.Order(System.StringComparer.Ordinal).ToArray());
        Assert.Equal(
            ["api", "repos/octo/target/issues/7/labels", "--paginate", "--jq", ".[].name | @json"],
            runner.Calls.Single());
    }

    [Theory]
    [InlineData("not json")]
    [InlineData("12")]
    [InlineData("\"a\"\n{")]
    public async Task LabelsAreEmptyForMalformedOutput(string output)
    {
        Assert.Empty(await new GhGitHubReader(FakeGhRunner.Returning(output)).GetLabelsAsync(Request, None));
    }

    [Fact]
    public async Task LabelsAreEmptyWhenGhFails()
    {
        Assert.Empty(await new GhGitHubReader(FakeGhRunner.Failing()).GetLabelsAsync(Request, None));
    }

    [Fact]
    public async Task RequesterIsTheTrimmedLogin()
    {
        var runner = FakeGhRunner.Returning("octocat\n");
        Assert.Equal("octocat", await new GhGitHubReader(runner).GetRequesterAsync(Request, None));
        Assert.Equal(["api", "repos/octo/target/issues/7", "--jq", ".user.login"], runner.Calls.Single());
    }

    [Theory]
    [InlineData("")]
    [InlineData("a/b")]
    [InlineData("a b")]
    [InlineData("a\nb")]
    [InlineData("../x")]
    public async Task RequesterIsEmptyForAFailureOrAnOddLogin(string output)
    {
        Assert.Equal(string.Empty, await new GhGitHubReader(FakeGhRunner.Returning(output)).GetRequesterAsync(Request, None));
        Assert.Equal(string.Empty, await new GhGitHubReader(FakeGhRunner.Failing()).GetRequesterAsync(Request, None));
    }

    [Fact]
    public async Task RequesterAcceptsABotLogin()
    {
        Assert.Equal("forge-app[bot]", await new GhGitHubReader(FakeGhRunner.Returning("forge-app[bot]")).GetRequesterAsync(Request, None));
    }

    [Fact]
    public async Task CommentsAreReadInOrderWithAMissingAuthorAsNull()
    {
        const string output =
            "{\"body\":\"## BA result: complete\\n```json\\n{}\\n```\",\"created_at\":\"2026-01-01T00:00:00Z\",\"user\":{\"login\":\"forge[bot]\"}}\n" +
            "{\"body\":null,\"created_at\":\"2026-01-02T00:00:00Z\",\"user\":null}\n";
        var runner = FakeGhRunner.Returning(output);
        var comments = await new GhGitHubReader(runner).GetCommentsAsync("octo/target", 9, None);

        Assert.Equal(2, comments.Count);
        Assert.Equal(new IssueComment("forge[bot]", "2026-01-01T00:00:00Z", "## BA result: complete\n```json\n{}\n```"), comments[0]);
        Assert.Equal(new IssueComment(null, "2026-01-02T00:00:00Z", string.Empty), comments[1]);
        Assert.Equal(["api", "repos/octo/target/issues/9/comments", "--paginate", "--jq", ".[]"], runner.Calls.Single());
    }

    [Theory]
    [InlineData("{\"body\":\"x\"}")]
    [InlineData("{\"body\":\"x\",\"created_at\":5}")]
    [InlineData("{\"body\":")]
    public async Task CommentsAreEmptyForMalformedOutput(string output)
    {
        Assert.Empty(await new GhGitHubReader(FakeGhRunner.Returning(output)).GetCommentsAsync("octo/target", 9, None));
    }

    [Fact]
    public async Task CommentsAreEmptyWhenGhFailsOrTheRepositoryIsOdd()
    {
        Assert.Empty(await new GhGitHubReader(FakeGhRunner.Failing()).GetCommentsAsync("octo/target", 9, None));
        var runner = FakeGhRunner.Returning("{}");
        Assert.Empty(await new GhGitHubReader(runner).GetCommentsAsync("octo/target/../x", 9, None));
        Assert.Empty(runner.Calls);
    }

    [Fact]
    public async Task TheOpenPlanPullRequestIsFoundWithItsHead()
    {
        var runner = FakeGhRunner.Returning($"{{\"number\":12,\"sha\":\"{Sha}\"}}\n");
        var pull = await new GhGitHubReader(runner).FindOpenPlanPullRequestAsync(Request, None);

        Assert.Equal(new PullRequestInfo(12, Sha), pull);
        Assert.Equal("repos/octo/target/pulls?head=octo:forge/issue-7&state=open", runner.Calls.Single()[1]);
    }

    [Theory]
    [InlineData("")]
    [InlineData("\n")]
    [InlineData("nope")]
    [InlineData("{\"number\":0,\"sha\":\"0123456789abcdef0123456789abcdef01234567\"}")]
    [InlineData("{\"number\":3,\"sha\":\"xyz\"}")]
    [InlineData("{\"number\":3,\"sha\":null}")]
    [InlineData("{\"number\":\"3\",\"sha\":\"0123456789abcdef0123456789abcdef01234567\"}")]
    [InlineData("[1]")]
    public async Task NoPlanPullRequestForEmptyOrMalformedOutput(string output)
    {
        Assert.Null(await new GhGitHubReader(FakeGhRunner.Returning(output)).FindOpenPlanPullRequestAsync(Request, None));
    }

    [Fact]
    public async Task NoPlanPullRequestWhenGhFails()
    {
        Assert.Null(await new GhGitHubReader(FakeGhRunner.Failing()).FindOpenPlanPullRequestAsync(Request, None));
    }

    [Fact]
    public async Task ChangedFilesKeepOddPathsIntact()
    {
        var runner = FakeGhRunner.Returning("\"src/a.cs\"\n\"docs/with\\nnewline.md\"\n\"../../etc/passwd\"\n");
        var files = await new GhGitHubReader(runner).GetChangedFilesAsync("octo/target", 4, None);

        Assert.Equal(["src/a.cs", "docs/with\nnewline.md", "../../etc/passwd"], files);
        Assert.Equal("repos/octo/target/pulls/4/files", runner.Calls.Single()[1]);
    }

    [Fact]
    public async Task ChangedFilesAreEmptyForAPullRequestWithoutFilesAndNullWhenUnknown()
    {
        Assert.Empty((await new GhGitHubReader(FakeGhRunner.Returning(string.Empty)).GetChangedFilesAsync("octo/target", 4, None))!);
        Assert.Null(await new GhGitHubReader(FakeGhRunner.Failing()).GetChangedFilesAsync("octo/target", 4, None));
        Assert.Null(await new GhGitHubReader(FakeGhRunner.Returning("src/a.cs")).GetChangedFilesAsync("octo/target", 4, None));
        Assert.Null(await new GhGitHubReader(FakeGhRunner.Returning("\"a\"\n3")).GetChangedFilesAsync("octo/target", 4, None));
    }

    [Fact]
    public async Task TheWriterFactsAreTheTrimmedTypeAndPermission()
    {
        var runner = new FakeGhRunner(args => new(0, args[1].StartsWith("users/", System.StringComparison.Ordinal) ? "User\n" : "write\n", string.Empty));
        var facts = await new GhGitHubReader(runner).GetWriterAsync("octo/target", "octocat", None);

        Assert.Equal("octocat", facts.Login);
        Assert.Equal("User", facts.AccountType);
        Assert.Equal("write", facts.Permission);
        Assert.Equal(["api", "users/octocat", "--jq", ".type"], runner.Calls[0]);
        Assert.Equal(["api", "repos/octo/target/collaborators/octocat/permission", "--jq", ".permission"], runner.Calls[1]);
    }

    [Fact]
    public async Task TheWriterFactsHaveNullPartsWhenEachLookupFails()
    {
        var facts = await new GhGitHubReader(FakeGhRunner.Failing()).GetWriterAsync("octo/target", "octocat", None);
        Assert.Equal(new AgenticForge.Domain.Approval.WriterFacts("octocat", null, null), facts);

        var onlyType = new FakeGhRunner(args => args[1].StartsWith("users/", System.StringComparison.Ordinal) ? new(0, "Bot", string.Empty) : new(1, string.Empty, "x"));
        Assert.Equal(new AgenticForge.Domain.Approval.WriterFacts("octocat", "Bot", null), await new GhGitHubReader(onlyType).GetWriterAsync("octo/target", "octocat", None));
    }

    [Theory]
    [InlineData("octo/../x")]
    [InlineData("a?b=c")]
    [InlineData("a b")]
    [InlineData("")]
    public async Task AnOddLoginIsNeverSentToGh(string login)
    {
        var runner = FakeGhRunner.Returning("write");
        var reader = new GhGitHubReader(runner);

        var facts = await reader.GetWriterAsync("octo/target", login, None);
        Assert.Null(facts.AccountType);
        Assert.Null(facts.Permission);
        Assert.Equal(string.Empty, await reader.GetRoleNameAsync("octo/target", login, None));
        Assert.Empty(runner.Calls);
    }

    [Fact]
    public async Task TheRoleNameIsTrimmedAndEmptyWhenUnknown()
    {
        var runner = FakeGhRunner.Returning("maintain\n");
        Assert.Equal("maintain", await new GhGitHubReader(runner).GetRoleNameAsync("octo/target", "octocat", None));
        Assert.Equal(["api", "repos/octo/target/collaborators/octocat/permission", "--jq", ".role_name"], runner.Calls.Single());
        Assert.Equal(string.Empty, await new GhGitHubReader(FakeGhRunner.Failing()).GetRoleNameAsync("octo/target", "octocat", None));
        Assert.Equal(string.Empty, await new GhGitHubReader(FakeGhRunner.Returning("a\u0000b")).GetRoleNameAsync("octo/target", "octocat", None));
    }

    [Fact]
    public async Task ARunnerThatCannotStartGhIsAnUnknownNotAnException()
    {
        var runner = new FakeGhRunner(_ => throw new System.InvalidOperationException("could not start gh"));
        Assert.Empty(await new GhGitHubReader(runner).GetLabelsAsync(Request, None));
        Assert.Null(await new GhGitHubReader(runner).GetChangedFilesAsync("octo/target", 1, None));
    }

    [Fact]
    public async Task CancellationIsNotSwallowed()
    {
        var runner = new FakeGhRunner(_ => throw new System.OperationCanceledException());
        await Assert.ThrowsAsync<System.OperationCanceledException>(() => new GhGitHubReader(runner).GetLabelsAsync(Request, None));
    }

    [Fact]
    public async Task AnOddRequestIsNotSentToGh()
    {
        var runner = FakeGhRunner.Returning("\"x\"");
        var reader = new GhGitHubReader(runner);
        Assert.Empty(await reader.GetLabelsAsync(new RequestRef("octo/target?x=1", 7), None));
        Assert.Empty(await reader.GetLabelsAsync(new RequestRef("octo/target", 0), None));
        Assert.Null(await reader.FindOpenPlanPullRequestAsync(new RequestRef("nope", 1), None));
        Assert.Empty(runner.Calls);
    }
}
