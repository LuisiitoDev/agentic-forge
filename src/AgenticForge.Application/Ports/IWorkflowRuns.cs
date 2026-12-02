using System.Threading;
using System.Threading.Tasks;

namespace AgenticForge.Application.Ports;

/// <summary>
/// Reads the agent workflow runs of the engine repository (orchestrate.py <c>await_run</c>, lines 730-744). Read-only: it
/// never starts, cancels or re-runs a run. A lookup that fails is reported as null, never guessed.
/// </summary>
public interface IWorkflowRuns
{
    /// <summary>The run with this id, or null when it cannot be read.</summary>
    Task<WorkflowRunInfo?> GetRunAsync(long runId, CancellationToken cancellationToken);
}
