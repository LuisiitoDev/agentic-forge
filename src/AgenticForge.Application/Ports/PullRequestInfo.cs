namespace AgenticForge.Application.Ports;

/// <summary>A pull request of the target repository: its number and the commit at its head (the plan commit binding, ADR-0047 decision 7).</summary>
public sealed record PullRequestInfo(int Number, string HeadSha);
