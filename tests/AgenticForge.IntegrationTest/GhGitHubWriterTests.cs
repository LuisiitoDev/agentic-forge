using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Infrastructure.GitHub;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class GhGitHubWriterTests
{
    private static readonly RequestRef Request = new("octo/target", 7);
    private static readonly CancellationToken None = CancellationToken.None;

    [Fact]
    public async Task ALabelIsAddedAsAFieldArgument()
    {
        var runner = FakeGhRunner.Returning("[]");
        await new GhGitHubWriter(runner).AddLabelAsync(Request, "state: x; $(rm -rf /)", None);

        Assert.Equal(
            ["api", "-X", "POST", "repos/octo/target/issues/7/labels", "-f", "labels[]=state: x; $(rm -rf /)"],
            runner.Calls.Single());
    }

    [Fact]
    public async Task ALabelIsRemovedWithAnEscapedPath()
    {
        var runner = FakeGhRunner.Returning(string.Empty);
        await new GhGitHubWriter(runner).RemoveLabelAsync(Request, "a/b c?d", None);

        Assert.Equal(["api", "-X", "DELETE", "repos/octo/target/issues/7/labels/a%2Fb%20c%3Fd"], runner.Calls.Single());
    }

    [Fact]
    public async Task RemovingAnAbsentLabelIsNotAnErrorButOtherFailuresAre()
    {
        await new GhGitHubWriter(FakeGhRunner.Failing("gh: Label does not exist (HTTP 404)")).RemoveLabelAsync(Request, "x", None);
        await Assert.ThrowsAsync<GhFailedException>(() => new GhGitHubWriter(FakeGhRunner.Failing("HTTP 403")).RemoveLabelAsync(Request, "x", None));
    }

    [Fact]
    public async Task ALabelIsEnsuredWithAFixedColour()
    {
        var runner = FakeGhRunner.Returning("{}");
        await new GhGitHubWriter(runner).EnsureLabelAsync("octo/target", "forge", None);

        Assert.Equal(["api", "-X", "POST", "repos/octo/target/labels", "-f", "name=forge", "-f", "color=5319e7"], runner.Calls.Single());
    }

    [Fact]
    public async Task EnsuringAnExistingLabelIsNotAnErrorButOtherFailuresAre()
    {
        await new GhGitHubWriter(FakeGhRunner.Failing("gh: Validation Failed (HTTP 422)", "{\"errors\":[{\"code\":\"already_exists\"}]}")).EnsureLabelAsync("octo/target", "forge", None);
        await Assert.ThrowsAsync<GhFailedException>(() => new GhGitHubWriter(FakeGhRunner.Failing("HTTP 500")).EnsureLabelAsync("octo/target", "forge", None));
    }

    [Fact]
    public async Task ACommentBodyTravelsAsOneArgumentUnchanged()
    {
        const string body = "<!-- forge -->\nline two\n```json\n{\"a\":\"$HOME `x`\"}\n```\n-f evil=1";
        var runner = FakeGhRunner.Returning("{}");
        await new GhGitHubWriter(runner).CommentAsync(Request, body, None);

        Assert.Equal(["api", "-X", "POST", "repos/octo/target/issues/7/comments", "-f", "body=" + body], runner.Calls.Single());
    }

    [Fact]
    public async Task AFailedWriteThrowsWithTheExitCodeAndABoundedStderrButNoArgument()
    {
        var runner = FakeGhRunner.Failing(new string('e', 1000));
        var ex = await Assert.ThrowsAsync<GhFailedException>(() => new GhGitHubWriter(runner).CommentAsync(Request, "SECRET-BODY", None));

        Assert.Equal(1, ex.ExitCode);
        Assert.DoesNotContain("SECRET-BODY", ex.Message, StringComparison.Ordinal);
        Assert.True(ex.Message.Length < 400);
        await Assert.ThrowsAsync<GhFailedException>(() => new GhGitHubWriter(runner).AddLabelAsync(Request, "x", None));
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("..")]
    [InlineData("a\nb")]
    public async Task AnOddLabelIsRefusedBeforeGhRuns(string label)
    {
        var runner = FakeGhRunner.Returning("{}");
        var writer = new GhGitHubWriter(runner);

        await Assert.ThrowsAsync<ArgumentException>(() => writer.AddLabelAsync(Request, label, None));
        await Assert.ThrowsAsync<ArgumentException>(() => writer.RemoveLabelAsync(Request, label, None));
        await Assert.ThrowsAsync<ArgumentException>(() => writer.EnsureLabelAsync("octo/target", label, None));
        Assert.Empty(runner.Calls);
    }

    [Fact]
    public async Task AnOddRequestOrEmptyBodyIsRefusedBeforeGhRuns()
    {
        var runner = FakeGhRunner.Returning("{}");
        var writer = new GhGitHubWriter(runner);

        await Assert.ThrowsAsync<ArgumentException>(() => writer.CommentAsync(new RequestRef("octo/target/../x", 1), "b", None));
        await Assert.ThrowsAsync<ArgumentException>(() => writer.CommentAsync(new RequestRef("octo/target", 0), "b", None));
        await Assert.ThrowsAsync<ArgumentException>(() => writer.CommentAsync(Request, string.Empty, None));
        await Assert.ThrowsAsync<ArgumentException>(() => writer.EnsureLabelAsync("nope", "x", None));
        Assert.Empty(runner.Calls);
    }
}
