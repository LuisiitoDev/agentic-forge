using System.Collections.Generic;

namespace AgenticForge.Application.Ports;

/// <summary>
/// What a validated Planner result says that an approval needs, as plain values so the Application never parses the
/// contract (AR-06). <paramref name="Paths"/> is null when the list cannot be read. The counts are the decimal text of
/// <c>tasks.app</c> and <c>tasks.infra</c>, empty when the key is absent; the Domain compares them with zero.
/// </summary>
public sealed record PlanSummary(IReadOnlyList<string>? Paths, string AppTasks, string InfraTasks);
