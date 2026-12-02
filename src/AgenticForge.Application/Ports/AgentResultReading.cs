using System.Collections.Generic;

namespace AgenticForge.Application.Ports;

/// <summary>
/// The outcome of reading a result comment (ADR-0047): the validated result, or the reasons it was refused
/// (invariant 6, fail closed). Application-owned; the adapter maps the contract types to it.
/// </summary>
public sealed record AgentResultReading
{
    private AgentResultReading(string? payload, string? agent, string? status, PlanSummary? plan, IReadOnlyList<ResultRefusal> refusals)
    {
        Payload = payload;
        Agent = agent;
        Status = status;
        Plan = plan;
        Refusals = refusals;
    }

    /// <summary>True when the comment was accepted.</summary>
    public bool IsValid => Refusals.Count == 0;

    /// <summary>The complete validated result as JSON text. Null when refused.</summary>
    public string? Payload { get; }

    /// <summary>The role named by the heading, lower case. Null when refused.</summary>
    public string? Agent { get; }

    /// <summary>The status, equal in the heading and the block. Null when refused.</summary>
    public string? Status { get; }

    /// <summary>The plan facts of an accepted Planner result (paths and task counts). Null for another role, or when refused.</summary>
    public PlanSummary? Plan { get; }

    /// <summary>Why the comment was refused. Empty when accepted.</summary>
    public IReadOnlyList<ResultRefusal> Refusals { get; }

    /// <summary>An accepted reading. <paramref name="plan"/> is given for a Planner result.</summary>
    public static AgentResultReading Accepted(string payload, string agent, string status, PlanSummary? plan = null) =>
        new(payload, agent, status, plan, []);

    /// <summary>A refused reading. <paramref name="refusals"/> must not be empty.</summary>
    public static AgentResultReading Refused(IReadOnlyList<ResultRefusal> refusals) => new(null, null, null, null, refusals);
}
