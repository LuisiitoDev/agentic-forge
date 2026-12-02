namespace AgenticForge.Application.Ports;

/// <summary>
/// One agent run to start for a request. <see cref="Agent"/> is the bare agent name (<c>ba</c>, <c>planner</c>,
/// <c>coder</c>, <c>reviewer</c>); <see cref="Thread"/> is the issue or pull request where the agent posts its result.
/// </summary>
/// <param name="Agent">The agent name, lower-case letters only.</param>
/// <param name="Request">The request the agent works on.</param>
/// <param name="Thread">The issue or pull request number the result goes to.</param>
/// <param name="PullRequest">The pull request the agent works on, when it works on one.</param>
/// <param name="Branch">The branch the agent works on, when it works on one.</param>
public sealed record AgentDispatch(string Agent, RequestRef Request, int Thread, int? PullRequest = null, string? Branch = null);
