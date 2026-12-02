using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// What <see cref="DecideAfterAgentRun"/> decided: the Domain transition and the run facts it was decided from. Nothing
/// has been written when this is returned.
/// </summary>
/// <param name="Stage">The agent whose run finished.</param>
/// <param name="Transition">The ordered decision (dispatch, hold, review, or block). A block is never a success.</param>
/// <param name="Facts">The run facts as read: an unusable run reads as an empty conclusion, never as success.</param>
public sealed record AgentRunDecision(Stage Stage, Transition Transition, AgentRun Facts);
