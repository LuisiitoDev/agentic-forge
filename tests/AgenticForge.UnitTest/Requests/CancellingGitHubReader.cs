using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Approval;

namespace AgenticForge.UnitTest.Requests;

/// <summary>An <see cref="IGitHubReader"/> over <see cref="FakeGitHubReader"/> whose labels lookup honours the cancellation token.</summary>
internal sealed class CancellingGitHubReader(FakeGitHubReader inner) : IGitHubReader
{
    public Task<IReadOnlySet<string>> GetLabelsAsync(RequestRef request, CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        return inner.GetLabelsAsync(request, cancellationToken);
    }

    public Task<string> GetRequesterAsync(RequestRef request, CancellationToken cancellationToken) =>
        inner.GetRequesterAsync(request, cancellationToken);

    public Task<IReadOnlyList<IssueComment>> GetCommentsAsync(string repository, int number, CancellationToken cancellationToken) =>
        inner.GetCommentsAsync(repository, number, cancellationToken);

    public Task<PullRequestInfo?> FindOpenPlanPullRequestAsync(RequestRef request, CancellationToken cancellationToken) =>
        inner.FindOpenPlanPullRequestAsync(request, cancellationToken);

    public Task<IReadOnlyList<string>?> GetChangedFilesAsync(string repository, int pullRequest, CancellationToken cancellationToken) =>
        inner.GetChangedFilesAsync(repository, pullRequest, cancellationToken);

    public Task<WriterFacts> GetWriterAsync(string repository, string login, CancellationToken cancellationToken) =>
        inner.GetWriterAsync(repository, login, cancellationToken);

    public Task<string> GetRoleNameAsync(string repository, string login, CancellationToken cancellationToken) =>
        inner.GetRoleNameAsync(repository, login, cancellationToken);
}
