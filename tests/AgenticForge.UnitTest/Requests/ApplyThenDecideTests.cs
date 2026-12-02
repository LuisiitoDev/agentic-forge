using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Application.Requests;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// The two use cases chained through in-memory ports: the run id on the outcome of <see cref="ApplyTransition"/> is what
/// <see cref="DecideAfterAgentRun"/> needs to read the finished run and decide what follows.
/// </summary>
public class ApplyThenDecideTests
{
    private const string Bot = "forge[bot]";
    private const long RunId = 77;
    private static readonly RequestRef Request = new("o/r", 12);
    private static readonly AgentWait Wait = new(TimeSpan.FromSeconds(20), 9, TimeSpan.FromSeconds(5400));

    [Fact]
    public async Task TheRunIdOfTheApplyOutcomeFeedsTheDecisionThatFollows()
    {
        var log = new List<string>();
        var github = new FakeGitHubReader();
        github.Labels.UnionWith(["forge"]);
        github.Comments[12] = [new IssueComment(Bot, "2026-12-01T09:05:00Z", "## BA result: complete\n\n```json\n{}\n```\n")];
        var dispatcher = new RecordingAgentDispatcher(log)
        {
            Outcome = new AgentRunOutcome(AgentRunStatus.Completed, "success", new DateTimeOffset(2026, 12, 1, 9, 0, 0, TimeSpan.Zero), RunId),
        };
        var runs = new FakeWorkflowRunsForAgentRun();
        runs.Runs[RunId] = new WorkflowRunInfo(RunId, "completed", "success", "2026-12-01T09:00:00Z");

        var applied = await new ApplyTransition(github, new RecordingGitHubWriter(github, log), dispatcher, Bot)
            .ExecuteAsync(Request, StageRules.StartRequest(true, new HashSet<StateLabel>()), Wait, null, CancellationToken.None);
        var decision = await new DecideAfterAgentRun(github, runs, new FakeResultReader(), Bot)
            .ExecuteAsync(Request, Stage.Ba, applied.Run!.RunId!.Value, CancellationToken.None);

        Assert.Equal(ApplyKind.Dispatched, applied.Kind);
        Assert.Equal(RunId, applied.Run.RunId);
        Assert.Equal(Outcome.Dispatch, decision.Transition.Outcome);
        Assert.Equal(Stage.Planner, decision.Transition.Dispatch);
    }
}
