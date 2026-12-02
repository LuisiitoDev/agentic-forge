using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Approval;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// <see cref="IGitHubReader"/> over the <c>gh</c> CLI, with the same API calls as <c>orchestrate.cs</c>. Everything read is
/// untrusted data. A call that fails, or output that is not what was asked for, gives the port's null or empty value;
/// nothing is guessed and nothing throws for an unknown (except cancellation).
/// </summary>
public sealed class GhGitHubReader : IGitHubReader
{
    private const int MaxRole = 100;
    private readonly IGhRunner runner;

    /// <summary>Creates a reader that runs <c>gh</c> through <paramref name="runner"/>.</summary>
    public GhGitHubReader(IGhRunner runner)
    {
        this.runner = runner ?? throw new ArgumentNullException(nameof(runner));
    }

    /// <inheritdoc />
    public async Task<IReadOnlySet<string>> GetLabelsAsync(RequestRef request, CancellationToken cancellationToken)
    {
        var empty = new HashSet<string>(StringComparer.Ordinal);
        if (!IsValid(request))
        {
            return empty;
        }

        var output = await TryAsync(cancellationToken, "api", $"repos/{request.Repository}/issues/{request.Issue}/labels", "--paginate", "--jq", ".[].name | @json").ConfigureAwait(false);
        var names = output is null ? null : GhJson.ParseStrings(output);
        return names is null ? empty : new HashSet<string>(names, StringComparer.Ordinal);
    }

    /// <inheritdoc />
    public async Task<string> GetRequesterAsync(RequestRef request, CancellationToken cancellationToken)
    {
        if (!IsValid(request))
        {
            return string.Empty;
        }

        var output = await TryAsync(cancellationToken, "api", $"repos/{request.Repository}/issues/{request.Issue}", "--jq", ".user.login").ConfigureAwait(false);
        var login = output?.Trim();
        return GhInputs.IsLogin(login) ? login! : string.Empty;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<IssueComment>> GetCommentsAsync(string repository, int number, CancellationToken cancellationToken)
    {
        if (!GhInputs.IsRepository(repository) || number <= 0)
        {
            return [];
        }

        var output = await TryAsync(cancellationToken, "api", $"repos/{repository}/issues/{number}/comments", "--paginate", "--jq", ".[]").ConfigureAwait(false);
        var values = output is null ? null : GhJson.ParseValues(output);
        if (values is null)
        {
            return [];
        }

        var comments = new List<IssueComment>(values.Count);
        foreach (var value in values)
        {
            var createdAt = GhJson.Text(value, "created_at");
            if (createdAt is null)
            {
                return [];
            }

            var author = value.TryGetProperty("user", out var user) ? GhJson.Text(user, "login") : null;
            comments.Add(new IssueComment(author, createdAt, GhJson.Text(value, "body") ?? string.Empty));
        }

        return comments;
    }

    /// <inheritdoc />
    public async Task<PullRequestInfo?> FindOpenPlanPullRequestAsync(RequestRef request, CancellationToken cancellationToken)
    {
        if (!IsValid(request))
        {
            return null;
        }

        var owner = request.Repository[..request.Repository.IndexOf('/', StringComparison.Ordinal)];
        var output = await TryAsync(
            cancellationToken,
            "api",
            $"repos/{request.Repository}/pulls?head={owner}:forge/issue-{request.Issue}&state=open",
            "--jq",
            ".[0] // empty | {number: .number, sha: .head.sha}").ConfigureAwait(false);
        if (string.IsNullOrWhiteSpace(output))
        {
            return null;
        }

        var values = GhJson.ParseValues(output);
        if (values is not { Count: 1 } || values[0].ValueKind != JsonValueKind.Object)
        {
            return null;
        }

        var item = values[0];
        var sha = GhJson.Text(item, "sha");
        if (!item.TryGetProperty("number", out var number) || number.ValueKind != JsonValueKind.Number
            || !number.TryGetInt32(out var n) || n <= 0 || !GhInputs.IsSha(sha))
        {
            return null;
        }

        return new PullRequestInfo(n, sha!);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<string>?> GetChangedFilesAsync(string repository, int pullRequest, CancellationToken cancellationToken)
    {
        if (!GhInputs.IsRepository(repository) || pullRequest <= 0)
        {
            return null;
        }

        var output = await TryAsync(cancellationToken, "api", $"repos/{repository}/pulls/{pullRequest}/files", "--paginate", "--jq", ".[].filename | @json").ConfigureAwait(false);
        var names = output is null ? null : GhJson.ParseStrings(output);
        return names?.FindAll(name => name.Length > 0);
    }

    /// <inheritdoc />
    public async Task<WriterFacts> GetWriterAsync(string repository, string login, CancellationToken cancellationToken)
    {
        if (!GhInputs.IsLogin(login) || !GhInputs.IsRepository(repository))
        {
            return new WriterFacts(login ?? string.Empty, null, null);
        }

        var type = await TryAsync(cancellationToken, "api", $"users/{login}", "--jq", ".type").ConfigureAwait(false);
        var permission = await TryAsync(cancellationToken, "api", $"repos/{repository}/collaborators/{login}/permission", "--jq", ".permission").ConfigureAwait(false);
        return new WriterFacts(login, Word(type), Word(permission));
    }

    /// <inheritdoc />
    public async Task<string> GetRoleNameAsync(string repository, string login, CancellationToken cancellationToken)
    {
        if (!GhInputs.IsLogin(login) || !GhInputs.IsRepository(repository))
        {
            return string.Empty;
        }

        var output = await TryAsync(cancellationToken, "api", $"repos/{repository}/collaborators/{login}/permission", "--jq", ".role_name").ConfigureAwait(false);
        return Word(output) ?? string.Empty;
    }

    private static bool IsValid(RequestRef request) =>
        request is not null && request.Issue > 0 && GhInputs.IsRepository(request.Repository);

    /// <summary>A trimmed single-line value, or null when empty, too long or holding control characters.</summary>
    private static string? Word(string? output)
    {
        var text = output?.Trim();
        if (string.IsNullOrEmpty(text) || text.Length > MaxRole)
        {
            return null;
        }

        foreach (var c in text)
        {
            if (char.IsControl(c))
            {
                return null;
            }
        }

        return text;
    }

    /// <summary>Runs <c>gh</c>; the standard output when it succeeded, otherwise null (including when it could not start).</summary>
    private async Task<string?> TryAsync(CancellationToken cancellationToken, params string[] arguments)
    {
        try
        {
            var result = await runner.RunAsync(arguments, cancellationToken).ConfigureAwait(false);
            return result.Succeeded ? result.StdOut : null;
        }
        catch (Exception ex) when (ex is InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            return null;
        }
    }
}
