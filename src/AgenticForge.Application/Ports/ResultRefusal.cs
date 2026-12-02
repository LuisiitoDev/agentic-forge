namespace AgenticForge.Application.Ports;

/// <summary>One reason a result comment was refused: where, a stable code, and a message for the human.</summary>
public sealed record ResultRefusal(string Location, string Code, string Message);
