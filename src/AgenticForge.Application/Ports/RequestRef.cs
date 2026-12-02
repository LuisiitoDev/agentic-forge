namespace AgenticForge.Application.Ports;

/// <summary>Names a request: the target repository (<c>owner/name</c>) and the issue number.</summary>
public sealed record RequestRef(string Repository, int Issue);
