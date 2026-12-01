namespace AgenticForge.Domain.Workflow;

/// <summary>The four agent stages. The roles are fixed; there is no infrastructure agent (ADR-0023).</summary>
public enum Stage
{
    Ba,
    Planner,
    Coder,
    Reviewer,
}
