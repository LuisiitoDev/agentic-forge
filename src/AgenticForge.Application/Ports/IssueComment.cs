namespace AgenticForge.Application.Ports;

/// <summary>A comment as read from GitHub. <paramref name="Author"/> is null when the account is gone; <paramref name="CreatedAt"/> is ISO 8601 UTC.</summary>
public sealed record IssueComment(string? Author, string CreatedAt, string Body);
