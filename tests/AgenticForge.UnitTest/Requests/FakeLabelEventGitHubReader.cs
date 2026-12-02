using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Approval;

namespace AgenticForge.UnitTest.Requests;

/// <summary><see cref="IGitHubReader"/> that answers only the labels of the issue; any other read is a test failure.</summary>
internal sealed class FakeLabelEventGitHubReader : IGitHubReader
{
    public HashSet<string> Labels { get; } = [];

    public Task<IReadOnlySet<string>> GetLabelsAsync(RequestRef request, CancellationToken cancellationToken) =>
        Task.FromResult<IReadOnlySet<string>>(Labels);

    public Task<string> GetRequesterAsync(RequestRef request, CancellationToken cancellationToken) => throw new NotSupportedException();

    public Task<IReadOnlyList<IssueComment>> GetCommentsAsync(string repository, int number, CancellationToken cancellationToken) => throw new NotSupportedException();

    public Task<PullRequestInfo?> FindOpenPlanPullRequestAsync(RequestRef request, CancellationToken cancellationToken) => throw new NotSupportedException();

    public Task<IReadOnlyList<string>?> GetChangedFilesAsync(string repository, int pullRequest, CancellationToken cancellationToken) => throw new NotSupportedException();

    public Task<WriterFacts> GetWriterAsync(string repository, string login, CancellationToken cancellationToken) => throw new NotSupportedException();

    public Task<string> GetRoleNameAsync(string repository, string login, CancellationToken cancellationToken) => throw new NotSupportedException();
}
