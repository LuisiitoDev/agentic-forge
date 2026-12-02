using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// What <see cref="DetermineNextStep"/> decided: the Domain transition, and the facts it was decided from so the caller can
/// log or show them. Nothing has been written when this is returned.
/// </summary>
/// <param name="Transition">The ordered decision (dispatch an agent, hold, block or ignore).</param>
/// <param name="Facts">The request facts read through the ports.</param>
public sealed record NextStepDecision(Transition Transition, RetryFacts Facts);
