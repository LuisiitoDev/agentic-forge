using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Approval;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// In-memory <see cref="IGitHubReader"/>: labels, a plan pull request, comments keyed by thread number, and the
/// requester, writers, roles and changed files an approval reads. An unknown writer is a failed lookup.
/// </summary>
internal sealed class FakeGitHubReader : IGitHubReader
{
    public HashSet<string> Labels { get; } = [];

    public PullRequestInfo? PlanPullRequest { get; set; }

    public Dictionary<int, List<IssueComment>> Comments { get; } = [];

    public string Requester { get; set; } = "requester";

    public Dictionary<string, WriterFacts> Writers { get; } = [];

    public Dictionary<string, string> Roles { get; } = [];

    public IReadOnlyList<string>? ChangedFiles { get; set; }

    /// <summary>Every port call made, to show which facts a use case did and did not read.</summary>
    public List<string> Calls { get; } = [];

    public Task<IReadOnlySet<string>> GetLabelsAsync(RequestRef request, CancellationToken cancellationToken) =>
        Task.FromResult<IReadOnlySet<string>>(Labels);

    public Task<string> GetRequesterAsync(RequestRef request, CancellationToken cancellationToken)
    {
        Calls.Add(nameof(GetRequesterAsync));
        return Task.FromResult(Requester);
    }

    public Task<IReadOnlyList<IssueComment>> GetCommentsAsync(string repository, int number, CancellationToken cancellationToken) =>
        Task.FromResult<IReadOnlyList<IssueComment>>(Comments.TryGetValue(number, out var list) ? list : []);

    public Task<PullRequestInfo?> FindOpenPlanPullRequestAsync(RequestRef request, CancellationToken cancellationToken) =>
        Task.FromResult(PlanPullRequest);

    public Task<IReadOnlyList<string>?> GetChangedFilesAsync(string repository, int pullRequest, CancellationToken cancellationToken)
    {
        Calls.Add(nameof(GetChangedFilesAsync));
        return Task.FromResult(ChangedFiles);
    }

    public Task<WriterFacts> GetWriterAsync(string repository, string login, CancellationToken cancellationToken)
    {
        Calls.Add(nameof(GetWriterAsync));
        return Task.FromResult(Writers.TryGetValue(login, out var writer) ? writer : new WriterFacts(login, null, null));
    }

    public Task<string> GetRoleNameAsync(string repository, string login, CancellationToken cancellationToken)
    {
        Calls.Add(nameof(GetRoleNameAsync));
        return Task.FromResult(Roles.TryGetValue(login, out var role) ? role : string.Empty);
    }
}
