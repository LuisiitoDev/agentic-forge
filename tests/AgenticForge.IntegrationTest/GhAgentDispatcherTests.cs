using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Infrastructure.GitHub;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class GhAgentDispatcherTests
{
    private static readonly CancellationToken None = CancellationToken.None;
    private static readonly AgentDispatch Ba = new("ba", new RequestRef("octo/target", 7), 7);
    private static readonly AgentWait Quick = new(TimeSpan.FromMilliseconds(1), 3, TimeSpan.FromSeconds(5));
    private static readonly GhResult Empty = new(0, string.Empty, string.Empty);

    private static GhAgentDispatcher Make(IGhRunner runner) => new(runner, "octo/engine", "main");

    private static bool IsDispatch(IReadOnlyList<string> a) => a[0] == "workflow";

    private static bool IsFind(IReadOnlyList<string> a) => a[0] == "api" && a[1].Contains("/workflows/", StringComparison.Ordinal);

    [Fact]
    public async Task TheWorkflowIsDispatchedWithSeparateArgumentsAndTheRunAwaited()
    {
        var polls = 0;
        var runner = new FakeGhRunner(a =>
            IsDispatch(a) ? Empty
            : IsFind(a) ? new GhResult(0, "123\n", string.Empty)
            : new GhResult(0, ++polls < 2 ? "in_progress - 2026-01-02T03:04:05Z" : "completed success 2026-01-02T03:04:05Z", string.Empty));

        var outcome = await Make(runner).DispatchAndAwaitAsync(
            new AgentDispatch("coder", new RequestRef("octo/target", 7), 9, 9, "forge/issue-7"), Quick, None);

        Assert.Equal(AgentRunStatus.Completed, outcome.Status);
        Assert.Equal("success", outcome.Conclusion);
        Assert.Equal(123, outcome.RunId);
        Assert.Equal(new DateTimeOffset(2026, 1, 2, 3, 4, 5, TimeSpan.Zero), outcome.StartedAt);
        Assert.Equal(
            ["workflow", "run", "forge-coder-claude.yml", "--repo", "octo/engine", "--ref", "main", "-f", "target=octo/target", "-f", "issue=7", "-f", "thread=9", "-f", "target_repo_name=target", "-f", "pr=9", "-f", "ref=forge/issue-7"],
            runner.Calls[0]);
        Assert.Equal("repos/octo/engine/actions/runs/123", runner.Calls[^1][1]);
    }

    [Fact]
    public async Task TheRunIsFoundByTitleAndCreationTime()
    {
        var runner = new FakeGhRunner(a => IsDispatch(a) ? Empty : IsFind(a) ? new GhResult(0, "5", string.Empty) : new GhResult(0, "completed failure 2026-01-02T03:04:05Z", string.Empty));
        var outcome = await Make(runner).DispatchAndAwaitAsync(Ba, Quick, None);

        Assert.Equal("failure", outcome.Conclusion);
        var find = runner.Calls.First(IsFind);
        Assert.Contains("forge-ba-claude.yml/runs?event=workflow_dispatch", find[1], StringComparison.Ordinal);
        Assert.Contains("forge-ba-claude octo/target#7", find[3], StringComparison.Ordinal);
    }

    [Fact]
    public async Task ARunThatNeverAppearsIsNotStarted()
    {
        var runner = new FakeGhRunner(_ => Empty);
        var outcome = await Make(runner).DispatchAndAwaitAsync(Ba, Quick, None);

        Assert.Equal(AgentRunStatus.NotStarted, outcome.Status);
        Assert.Null(outcome.RunId);
        Assert.Equal(3, runner.Calls.Count(IsFind));
    }

    [Fact]
    public async Task ARunThatNeverCompletesTimesOut()
    {
        var runner = new FakeGhRunner(a => IsDispatch(a) ? Empty : IsFind(a) ? new GhResult(0, "5", string.Empty) : new GhResult(0, "in_progress - -", string.Empty));
        var outcome = await Make(runner).DispatchAndAwaitAsync(Ba, new AgentWait(TimeSpan.FromMilliseconds(5), 2, TimeSpan.FromMilliseconds(60)), None);

        Assert.Equal(AgentRunStatus.TimedOut, outcome.Status);
        Assert.Equal(5, outcome.RunId);
    }

    [Fact]
    public async Task AFailedPollIsRetriedAndMalformedConclusionIsDropped()
    {
        var polls = 0;
        var runner = new FakeGhRunner(a => IsDispatch(a) ? Empty
            : IsFind(a) ? new GhResult(0, "5", string.Empty)
            : ++polls switch
            {
                1 => new GhResult(1, string.Empty, "HTTP 502"),
                2 => new GhResult(0, "completed", string.Empty),
                _ => new GhResult(0, "completed $(x) -", string.Empty),
            });
        var outcome = await Make(runner).DispatchAndAwaitAsync(Ba, Quick, None);

        Assert.Equal(AgentRunStatus.Completed, outcome.Status);
        Assert.Equal(string.Empty, outcome.Conclusion);
        Assert.Null(outcome.StartedAt);
    }

    [Fact]
    public async Task ARunIdThatIsNotDigitsIsNeverUsedInAPath()
    {
        var runner = new FakeGhRunner(a => IsFind(a) ? new GhResult(0, "../../x", string.Empty) : Empty);
        var outcome = await Make(runner).DispatchAndAwaitAsync(Ba, new AgentWait(TimeSpan.FromMilliseconds(1), 2, TimeSpan.FromSeconds(1)), None);

        Assert.Equal(AgentRunStatus.NotStarted, outcome.Status);
        Assert.DoesNotContain(runner.Calls, a => a[0] == "api" && a[1].Contains("/runs/", StringComparison.Ordinal));
    }

    [Fact]
    public async Task AFailedDispatchThrowsWithATrimmedStderrAndNoArguments()
    {
        var ex = await Assert.ThrowsAsync<GhFailedException>(() =>
            Make(FakeGhRunner.Failing(new string('e', 1000))).DispatchAndAwaitAsync(Ba, Quick, None));

        Assert.True(ex.Message.Length < 400);
        Assert.DoesNotContain("octo/target", ex.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task CancellationStopsTheWait()
    {
        using var cts = new CancellationTokenSource();
        var runner = new FakeGhRunner(a =>
        {
            if (!IsDispatch(a))
            {
                cts.Cancel();
            }

            return Empty;
        });

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Make(runner).DispatchAndAwaitAsync(Ba, new AgentWait(TimeSpan.FromSeconds(30), 5, TimeSpan.FromMinutes(5)), cts.Token));
    }

    [Theory]
    [InlineData("Ba")]
    [InlineData("ba/../x")]
    [InlineData("")]
    public async Task AnInvalidAgentNameIsRejectedBeforeGhRuns(string agent)
    {
        var runner = FakeGhRunner.Returning(string.Empty);
        await Assert.ThrowsAsync<ArgumentException>(() => Make(runner).DispatchAndAwaitAsync(Ba with { Agent = agent }, Quick, None));
        Assert.Empty(runner.Calls);
    }

    [Fact]
    public async Task InvalidRequestsBranchesAndWaitsAreRejectedBeforeGhRuns()
    {
        var runner = FakeGhRunner.Returning(string.Empty);
        var sut = Make(runner);

        await Assert.ThrowsAsync<ArgumentException>(() => sut.DispatchAndAwaitAsync(Ba with { Request = new RequestRef("octo/../x", 7) }, Quick, None));
        await Assert.ThrowsAsync<ArgumentException>(() => sut.DispatchAndAwaitAsync(Ba with { Request = new RequestRef("octo/t", 0) }, Quick, None));
        await Assert.ThrowsAsync<ArgumentException>(() => sut.DispatchAndAwaitAsync(Ba with { Thread = 0 }, Quick, None));
        await Assert.ThrowsAsync<ArgumentException>(() => sut.DispatchAndAwaitAsync(Ba with { Branch = "--evil" }, Quick, None));
        await Assert.ThrowsAsync<ArgumentException>(() => sut.DispatchAndAwaitAsync(Ba, Quick with { FindAttempts = 0 }, None));
        await Assert.ThrowsAsync<ArgumentException>(() => sut.DispatchAndAwaitAsync(Ba, Quick with { Timeout = TimeSpan.Zero }, None));
        Assert.Empty(runner.Calls);
    }

    [Theory]
    [InlineData("octo", "main")]
    [InlineData("octo/engine", "-x")]
    [InlineData("octo/engine", "a..b")]
    public void InvalidEngineSettingsAreRejected(string repository, string reference)
    {
        Assert.Throws<ArgumentException>(() => new GhAgentDispatcher(FakeGhRunner.Returning(string.Empty), repository, reference));
    }
}
