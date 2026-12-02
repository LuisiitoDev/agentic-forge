namespace AgenticForge.Application.Ports;

/// <summary>Reads and validates the text of an agent's result comment. Never throws on bad input: it refuses.</summary>
public interface IAgentResultReader
{
    /// <summary>Reads <paramref name="comment"/>; a null or malformed comment is a refused reading.</summary>
    AgentResultReading Read(string? comment);
}
