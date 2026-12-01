using System;

namespace AgenticForge.Domain.Workflow;

/// <summary>
/// One row of the agent-run transition table (Strategy). A row matches a status and, when <paramref name="OnStage"/> is set,
/// one stage; with no stage it matches any stage. <paramref name="Decide"/> is the strategy that gives the transition.
/// </summary>
internal sealed record RunRule(Stage? OnStage, AgentStatus OnStatus, Func<AgentRun, Transition> Decide)
{
    public bool Matches(Stage stage, AgentStatus status) =>
        status == OnStatus && (OnStage is null || OnStage == stage);
}
