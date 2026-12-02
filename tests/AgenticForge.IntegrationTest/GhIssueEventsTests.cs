using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Infrastructure.GitHub;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class GhIssueEventsTests
{
    private static readonly RequestRef Request = new("octo/target", 7);
    private static readonly CancellationToken None = CancellationToken.None;

    [Fact]
    public async Task EventsKeepTheOrderOfEveryPageAndTheCallIsPaginated()
    {
        var runner = FakeGhRunner.Returning(
            "{\"event\":\"labeled\",\"label\":\"forge\",\"actor\":\"alice\"}\n"
            + "{\"event\":\"unlabeled\",\"label\":\"forge\",\"actor\":\"bob\"}\n"
            + "{\"event\":\"labeled\",\"label\":\"forge\",\"actor\":\"carol\"}\n");
        var events = await new GhIssueEvents(runner).GetEventsAsync(Request, None);

        Assert.Equal(
            [new IssueEvent("labeled", "forge", "alice"), new IssueEvent("unlabeled", "forge", "bob"), new IssueEvent("labeled", "forge", "carol")],
            events);
        var call = runner.Calls.Single();
        Assert.Equal(["api", "repos/octo/target/issues/7/events", "--paginate"], call.Take(3));
        Assert.Equal("--jq", call[3]);
    }

    [Fact]
    public async Task AnEventWithNoLabelOrActorKeepsNulls()
    {
        var events = await new GhIssueEvents(FakeGhRunner.Returning("{\"event\":\"closed\",\"label\":null,\"actor\":null}\n{\"event\":\"renamed\"}")).GetEventsAsync(Request, None);

        Assert.Equal([new IssueEvent("closed", null, null), new IssueEvent("renamed", null, null)], events);
    }

    [Theory]
    [InlineData("{\"label\":\"forge\",\"actor\":\"alice\"}")]
    [InlineData("{\"event\":null}")]
    [InlineData("{\"event\":5}")]
    [InlineData("{\"event\":\"\"}")]
    [InlineData("{\"event\":\"Labeled\"}")]
    [InlineData("{\"event\":\"la beled\"}")]
    public async Task EventsWithoutAUsableKindAreIgnored(string line)
    {
        var events = await new GhIssueEvents(FakeGhRunner.Returning(line + "\n{\"event\":\"labeled\",\"label\":\"x\",\"actor\":\"a\"}")).GetEventsAsync(Request, None);

        Assert.Equal([new IssueEvent("labeled", "x", "a")], events);
    }

    [Fact]
    public async Task OddLabelsAndActorsBecomeNullInsteadOfEscaping()
    {
        var output = string.Join(
            "\n",
            "{\"event\":\"labeled\",\"label\":\"a\\nb\",\"actor\":\"x/../y\"}",
            "{\"event\":\"labeled\",\"label\":\"" + new string('l', 101) + "\",\"actor\":\"" + new string('a', 101) + "\"}",
            "{\"event\":\"labeled\",\"label\":\"   \",\"actor\":\"bad\\u0000\"}",
            "{\"event\":\"labeled\",\"label\":\"needs: \\\"x\\\" --help\",\"actor\":\"app[bot]\"}",
            "{\"event\":\"labeled\",\"label\":7,\"actor\":{}}");
        var events = await new GhIssueEvents(FakeGhRunner.Returning(output)).GetEventsAsync(Request, None);

        Assert.Equal(
            [
                new IssueEvent("labeled", null, null),
                new IssueEvent("labeled", null, null),
                new IssueEvent("labeled", null, null),
                new IssueEvent("labeled", "needs: \"x\" --help", "app[bot]"),
                new IssueEvent("labeled", null, null),
            ],
            events);
    }

    [Fact]
    public async Task ALogThatWasReadButHoldsNoEventIsEmptyNotNull()
    {
        var events = await new GhIssueEvents(FakeGhRunner.Returning(string.Empty)).GetEventsAsync(Request, None);

        Assert.NotNull(events);
        Assert.Empty(events);
    }

    [Theory]
    [InlineData("not json")]
    [InlineData("{\"event\":\"labeled\"")]
    [InlineData("{\"event\":\"labeled\"}\n{")]
    [InlineData("12")]
    [InlineData("\"labeled\"")]
    [InlineData("[{\"event\":\"labeled\"}]")]
    public async Task MalformedOutputIsNull(string output)
    {
        Assert.Null(await new GhIssueEvents(FakeGhRunner.Returning(output)).GetEventsAsync(Request, None));
    }

    [Fact]
    public async Task AFailingGhIsNullEvenWithOutput()
    {
        Assert.Null(await new GhIssueEvents(FakeGhRunner.Failing(stdout: "{\"event\":\"labeled\"}")).GetEventsAsync(Request, None));
    }

    [Fact]
    public async Task AGhThatCannotStartIsNull()
    {
        var runner = new FakeGhRunner(_ => throw new System.InvalidOperationException("no gh"));

        Assert.Null(await new GhIssueEvents(runner).GetEventsAsync(Request, None));
    }

    [Fact]
    public async Task CancellationIsNotSwallowed()
    {
        var runner = new FakeGhRunner(_ => throw new System.OperationCanceledException());

        await Assert.ThrowsAsync<System.OperationCanceledException>(() => new GhIssueEvents(runner).GetEventsAsync(Request, None));
    }

    [Theory]
    [InlineData("octo/target/extra", 7)]
    [InlineData("octo/../x", 7)]
    [InlineData("octo/target?per_page=1", 7)]
    [InlineData("octo", 7)]
    [InlineData("", 7)]
    [InlineData("octo/target", 0)]
    [InlineData("octo/target", -1)]
    public async Task ARequestThatCouldAlterThePathIsRejectedWithoutCallingGh(string repository, int issue)
    {
        var runner = FakeGhRunner.Returning("{\"event\":\"labeled\"}");

        Assert.Null(await new GhIssueEvents(runner).GetEventsAsync(new RequestRef(repository, issue), None));
        Assert.Empty(runner.Calls);
    }
}
