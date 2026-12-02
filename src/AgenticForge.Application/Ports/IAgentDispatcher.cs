using System.Threading;
using System.Threading.Tasks;

namespace AgenticForge.Application.Ports;

/// <summary>
/// Starts an agent run and waits for it (ADR-0018). It reads only what the wait needs: whether the run appeared, whether it
/// completed and its conclusion. A failure to start the run throws; a run that never appears or never completes is an
/// outcome, not an exception. Cancellation throws <see cref="System.OperationCanceledException"/>.
/// </summary>
public interface IAgentDispatcher
{
    /// <summary>Dispatches <paramref name="dispatch"/>, then waits as <paramref name="wait"/> allows for its run to complete.</summary>
    Task<AgentRunOutcome> DispatchAndAwaitAsync(AgentDispatch dispatch, AgentWait wait, CancellationToken cancellationToken);
}
