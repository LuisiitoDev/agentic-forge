namespace AgenticForge.Application.Ports;

/// <summary>
/// What <see cref="IChangePublisher"/> is asked to publish, as plain values (deliver.py <c>publish</c>). The changes have
/// already been validated by the use case; the adapter still re-checks the pull request it pushes to.
/// </summary>
/// <param name="Agent">`planner` or `coder`, lower case. It names the commit message and decides where the patch goes.</param>
/// <param name="Request">The request the changes belong to.</param>
/// <param name="PullRequest">The plan pull request number, or null for a Planner's first pass (the plan branch and pull request do not exist yet).</param>
/// <param name="Branch">The plan pull request's head branch, empty when <paramref name="PullRequest"/> is null.</param>
/// <param name="Patch">The unified diff to apply, as the agent wrote it (untrusted data).</param>
public sealed record ChangePublication(string Agent, RequestRef Request, int? PullRequest, string Branch, byte[] Patch);
