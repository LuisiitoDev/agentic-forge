using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Domain.Approval;

namespace AgenticForge.Application.Ports;

/// <summary>
/// Reads the target repository through the <c>gh</c> CLI (ADR-0046 decision 6). Content returned is untrusted data.
/// A lookup that fails is reported as the null or empty value the Domain facts expect, never guessed.
/// </summary>
public interface IGitHubReader
{
    /// <summary>The names of the labels on the issue.</summary>
    Task<IReadOnlySet<string>> GetLabelsAsync(RequestRef request, CancellationToken cancellationToken);

    /// <summary>The login that opened the issue, or empty when it cannot be read.</summary>
    Task<string> GetRequesterAsync(RequestRef request, CancellationToken cancellationToken);

    /// <summary>The comments on an issue or pull request number of the repository, oldest first.</summary>
    Task<IReadOnlyList<IssueComment>> GetCommentsAsync(string repository, int number, CancellationToken cancellationToken);

    /// <summary>The open plan pull request of the request, or null when there is none.</summary>
    Task<PullRequestInfo?> FindOpenPlanPullRequestAsync(RequestRef request, CancellationToken cancellationToken);

    /// <summary>The paths a pull request changes, or null when they cannot be listed.</summary>
    Task<IReadOnlyList<string>?> GetChangedFilesAsync(string repository, int pullRequest, CancellationToken cancellationToken);

    /// <summary>The account type and permission of a user on the repository; null parts mean the lookup failed.</summary>
    Task<WriterFacts> GetWriterAsync(string repository, string login, CancellationToken cancellationToken);

    /// <summary>The user's <c>role_name</c> on the repository, or empty when unknown (DR-016).</summary>
    Task<string> GetRoleNameAsync(string repository, string login, CancellationToken cancellationToken);
}
