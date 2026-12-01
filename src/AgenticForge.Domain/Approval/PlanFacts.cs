using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Approval;

/// <summary>
/// What the Planner's latest trusted result says. <paramref name="DeclaredPaths"/> is null when the list cannot be
/// read (orchestrate.py:413-419). Counts are the raw YAML text of `tasks.app` and `tasks.infra`.
/// </summary>
public sealed record PlanFacts(AgentStatus Status, string AppTasks, string InfraTasks, IReadOnlyList<string>? DeclaredPaths);

