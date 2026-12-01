namespace AgenticForge.Infrastructure.AgentResults;

public sealed record AgentResultReading(bool IsRefused, string? Json, string? RefusalCode)
{
    public static AgentResultReading Accepted(string json) => new(false, json, null);

    public static AgentResultReading Refused(string code) => new(true, null, code);
}
