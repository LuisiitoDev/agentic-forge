using System.Collections.Generic;
using AgenticForge.Application.Ports;

namespace AgenticForge.Application.Requests;

/// <summary>
/// What <see cref="PublishChanges"/> delivers: one agent's result and changes, as plain values read from the agent job's
/// artifacts. All of it except <paramref name="Agent"/>, <paramref name="Request"/> and the branch facts is untrusted data.
/// </summary>
/// <param name="Agent">The dispatched role in lower case: `ba`, `planner`, `coder` or `reviewer`.</param>
/// <param name="Request">The request the agent worked on.</param>
/// <param name="PullRequest">The plan pull request number when there is one; null for a Planner's first pass.</param>
/// <param name="Branch">The plan pull request's head branch; empty when there is no pull request.</param>
/// <param name="Result">The agent's raw result text, starting with its heading.</param>
/// <param name="Patch">The agent's patch bytes; empty when it changed nothing.</param>
/// <param name="ChangedNames">The paths the patch changes (<c>names.txt</c>, one entry per line; empty entries are skipped).</param>
/// <param name="SecretLiterals">Exact credential values the engine holds (the write token), searched in the result and the patch.</param>
public sealed record PublishChangesRequest(
    string Agent,
    RequestRef Request,
    int? PullRequest,
    string Branch,
    string Result,
    byte[] Patch,
    IReadOnlyList<string> ChangedNames,
    IReadOnlyList<string?> SecretLiterals);
