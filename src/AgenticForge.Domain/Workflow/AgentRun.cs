namespace AgenticForge.Domain.Workflow;

/// <summary>
/// Facts about a finished agent run, gathered by the Application: its conclusion, the latest trusted result of that
/// stage, the run's start time (ISO 8601 UTC) and whether the plan pull request exists.
/// </summary>
public sealed record AgentRun(string Conclusion, Stage Stage, TrustedResult? Latest, string RunStartedAt, bool PlanPrExists);
