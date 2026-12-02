using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Infrastructure.GitHub;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class GhWorkflowRunsTests
{
    private static readonly CancellationToken None = CancellationToken.None;

    private static GhWorkflowRuns Make(IGhRunner runner) => new(runner, "octo/engine");

    [Fact]
    public async Task ARunInProgressHasNoConclusion()
    {
        var runner = FakeGhRunner.Returning("""{"id":42,"status":"in_progress","conclusion":null,"run_started_at":"2026-01-02T03:04:05Z","name":"x"}""");

        var run = await Make(runner).GetRunAsync(42, None);

        Assert.Equal(new WorkflowRunInfo(42, "in_progress", null, "2026-01-02T03:04:05Z"), run);
        Assert.Equal(["api", "repos/octo/engine/actions/runs/42"], runner.Calls[0]);
    }

    [Fact]
    public async Task ACompletedRunCarriesItsConclusion()
    {
        var runner = FakeGhRunner.Returning("""{"id":42,"status":"completed","conclusion":"timed_out","run_started_at":"2026-01-02T03:04:05.123+00:00"}""");

        Assert.Equal(new WorkflowRunInfo(42, "completed", "timed_out", "2026-01-02T03:04:05.123+00:00"), await Make(runner).GetRunAsync(42, None));
    }

    [Fact]
    public async Task AMissingStartTimeIsNull()
    {
        var run = await Make(FakeGhRunner.Returning("""{"id":1,"status":"queued"}""")).GetRunAsync(1, None);

        Assert.Equal(new WorkflowRunInfo(1, "queued", null, null), run);
    }

    [Theory]
    [InlineData("")]
    [InlineData("not json")]
    [InlineData("[]")]
    [InlineData("\"text\"")]
    [InlineData("{\"id\":\"42\",\"status\":\"completed\"}")]
    [InlineData("{\"status\":\"completed\"}")]
    [InlineData("{\"id\":42,\"status\":\"completed\"} {\"id\":42}")]
    [InlineData("{\"id\":42,")]
    public async Task MalformedOutputIsNull(string output)
    {
        Assert.Null(await Make(FakeGhRunner.Returning(output)).GetRunAsync(42, None));
    }

    [Fact]
    public async Task AFailingCallIsNull()
    {
        Assert.Null(await Make(FakeGhRunner.Failing(stdout: """{"id":42,"status":"completed"}""")).GetRunAsync(42, None));
    }

    [Fact]
    public async Task ARunnerThatCannotStartIsNull()
    {
        var runner = new FakeGhRunner(_ => throw new InvalidOperationException("no gh"));

        Assert.Null(await Make(runner).GetRunAsync(42, None));
    }

    [Fact]
    public async Task ADifferentIdIsNull()
    {
        Assert.Null(await Make(FakeGhRunner.Returning("""{"id":43,"status":"completed","conclusion":"success"}""")).GetRunAsync(42, None));
    }

    [Fact]
    public async Task OddStringsAreDropped()
    {
        var runner = FakeGhRunner.Returning("""{"id":42,"status":"Completed!","conclusion":"success; rm -rf","run_started_at":"yesterday"}""");

        Assert.Equal(new WorkflowRunInfo(42, string.Empty, null, null), await Make(runner).GetRunAsync(42, None));
    }

    [Theory]
    [InlineData("2026-01-02")]
    [InlineData("2026-01-02T03:04:05")]
    [InlineData("2026-01-02T03:04:05Z\n")]
    [InlineData("")]
    public async Task AStartTimeThatIsNotAnInstantIsNull(string started)
    {
        var json = JsonSerializer.Serialize(new { id = 42, status = "completed", run_started_at = started });

        var run = await Make(FakeGhRunner.Returning(json)).GetRunAsync(42, None);

        Assert.Null(run!.RunStartedAt);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-5)]
    public async Task ARunIdThatIsNotPositiveIsRejectedBeforeGhRuns(long id)
    {
        var runner = FakeGhRunner.Returning("{}");

        await Assert.ThrowsAsync<ArgumentOutOfRangeException>(() => Make(runner).GetRunAsync(id, None));
        Assert.Empty(runner.Calls);
    }

    [Theory]
    [InlineData("")]
    [InlineData("octo")]
    [InlineData("octo/../engine")]
    [InlineData("octo/engine/extra")]
    public void AnInvalidEngineRepositoryIsRejected(string repository)
    {
        Assert.Throws<ArgumentException>(() => new GhWorkflowRuns(FakeGhRunner.Returning("{}"), repository));
    }

    [Fact]
    public async Task CancellationPropagates()
    {
        var runner = new FakeGhRunner(_ => throw new OperationCanceledException());

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Make(runner).GetRunAsync(42, None));
    }
}
