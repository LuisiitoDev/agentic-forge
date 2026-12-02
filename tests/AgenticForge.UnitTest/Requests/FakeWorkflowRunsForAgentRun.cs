using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>In-memory <see cref="IWorkflowRuns"/>: runs keyed by id; an unknown id is a failed lookup (null).</summary>
internal sealed class FakeWorkflowRunsForAgentRun : IWorkflowRuns
{
    public Dictionary<long, WorkflowRunInfo> Runs { get; } = [];

    public Task<WorkflowRunInfo?> GetRunAsync(long runId, CancellationToken cancellationToken) =>
        Task.FromResult(Runs.GetValueOrDefault(runId));
}
