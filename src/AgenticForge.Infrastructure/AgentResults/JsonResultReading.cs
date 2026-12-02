using System.Collections.Generic;
using AgenticForge.Domain.Contracts;

namespace AgenticForge.Infrastructure.AgentResults;

/// <summary>
/// The outcome of reading a result comment: the validated AgentResult payload, or the reasons it was refused
/// (invariant 6, fail closed).
/// </summary>
public sealed record JsonResultReading
{
    private JsonResultReading(string? payload, string? agent, string? status, IReadOnlyList<ContractError> errors)
    {
        Payload = payload;
        Agent = agent;
        Status = status;
        Errors = errors;
    }

    public bool IsValid => Errors.Count == 0;

    /// <summary>The complete AgentResult JSON (schema, agent, body and the agent's block). Null when refused.</summary>
    public string? Payload { get; }

    /// <summary>The role named by the heading, lower case. Null when refused.</summary>
    public string? Agent { get; }

    /// <summary>The status, equal in the heading and the block. Null when refused.</summary>
    public string? Status { get; }

    public IReadOnlyList<ContractError> Errors { get; }

    internal static JsonResultReading Accepted(string payload, string agent, string status) => new(payload, agent, status, []);

    internal static JsonResultReading Refused(IReadOnlyList<ContractError> errors) => new(null, null, null, errors);

    internal static JsonResultReading Refused(string location, string code, string message) =>
        Refused([new ContractError(location, code, message)]);
}
