using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Approval;

namespace AgenticForge.UnitTest.Requests;

/// <summary>In-memory <see cref="IGitHubReader"/>: labels, a plan pull request and comments keyed by thread number.</summary>
internal sealed class FakeGitHubReader : IGitHubReader
{
    public HashSet<string> Labels { get; } = [];

    public PullRequestInfo? PlanPullRequest { get; set; }

    public Dictionary<int, List<IssueComment>> Comments { get; } = [];

    public Task<IReadOnlySet<string>> GetLabelsAsync(RequestRef request, CancellationToken cancellationToken) =>
        Task.FromResult<IReadOnlySet<string>>(Labels);

    public Task<string> GetRequesterAsync(RequestRef request, CancellationToken cancellationToken) => Task.FromResult("requester");

    public Task<IReadOnlyList<IssueComment>> GetCommentsAsync(string repository, int number, CancellationToken cancellationToken) =>
        Task.FromResult<IReadOnlyList<IssueComment>>(Comments.TryGetValue(number, out var list) ? list : []);

    public Task<PullRequestInfo?> FindOpenPlanPullRequestAsync(RequestRef request, CancellationToken cancellationToken) =>
        Task.FromResult(PlanPullRequest);

    public Task<IReadOnlyList<string>?> GetChangedFilesAsync(string repository, int pullRequest, CancellationToken cancellationToken) =>
        Task.FromResult<IReadOnlyList<string>?>(null);

    public Task<WriterFacts> GetWriterAsync(string repository, string login, CancellationToken cancellationToken) =>
        throw new NotSupportedException();

    public Task<string> GetRoleNameAsync(string repository, string login, CancellationToken cancellationToken) =>
        throw new NotSupportedException();
}
