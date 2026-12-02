using System;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// <see cref="IGitHubWriter"/> over the <c>gh</c> CLI, with the same API calls as <c>orchestrate.cs</c>. Values travel as
/// separate arguments, label names and bodies as <c>-f</c> fields, never in a shell string. A failed write throws
/// <see cref="GhFailedException"/>; an invalid input throws <see cref="ArgumentException"/> before <c>gh</c> runs.
/// </summary>
public sealed class GhGitHubWriter : IGitHubWriter
{
    private const string LabelColor = "5319e7";
    private readonly IGhRunner runner;

    /// <summary>Creates a writer that runs <c>gh</c> through <paramref name="runner"/>.</summary>
    public GhGitHubWriter(IGhRunner runner)
    {
        this.runner = runner ?? throw new ArgumentNullException(nameof(runner));
    }

    /// <inheritdoc />
    public async Task AddLabelAsync(RequestRef request, string label, CancellationToken cancellationToken)
    {
        Check(request, label);
        await RunAsync("add label", cancellationToken, "api", "-X", "POST", $"repos/{request.Repository}/issues/{request.Issue}/labels", "-f", $"labels[]={label}").ConfigureAwait(false);
    }

    /// <inheritdoc />
    public async Task RemoveLabelAsync(RequestRef request, string label, CancellationToken cancellationToken)
    {
        Check(request, label);
        var path = $"repos/{request.Repository}/issues/{request.Issue}/labels/{Uri.EscapeDataString(label)}";
        var result = await runner.RunAsync(["api", "-X", "DELETE", path], cancellationToken).ConfigureAwait(false);

        // To verify against GitHub: a label that is not on the issue answers HTTP 404, which is not an error here.
        if (!result.Succeeded && !Mentions(result, "HTTP 404"))
        {
            throw new GhFailedException("remove label", result);
        }
    }

    /// <inheritdoc />
    public async Task EnsureLabelAsync(string repository, string label, CancellationToken cancellationToken)
    {
        if (!GhInputs.IsRepository(repository))
        {
            throw new ArgumentException("The repository is not owner/name.", nameof(repository));
        }

        CheckLabel(label);
        var result = await runner.RunAsync(["api", "-X", "POST", $"repos/{repository}/labels", "-f", $"name={label}", "-f", $"color={LabelColor}"], cancellationToken).ConfigureAwait(false);

        // To verify against GitHub: creating an existing label answers HTTP 422 with the code "already_exists".
        if (!result.Succeeded && !Mentions(result, "already_exists"))
        {
            throw new GhFailedException("ensure label", result);
        }
    }

    /// <inheritdoc />
    public async Task CommentAsync(RequestRef request, string body, CancellationToken cancellationToken)
    {
        CheckRequest(request);
        ArgumentException.ThrowIfNullOrEmpty(body);
        await RunAsync("comment", cancellationToken, "api", "-X", "POST", $"repos/{request.Repository}/issues/{request.Issue}/comments", "-f", $"body={body}").ConfigureAwait(false);
    }

    private static bool Mentions(GhResult result, string text) =>
        result.StdErr.Contains(text, StringComparison.Ordinal) || result.StdOut.Contains(text, StringComparison.Ordinal);

    private static void Check(RequestRef request, string label)
    {
        CheckRequest(request);
        CheckLabel(label);
    }

    private static void CheckRequest(RequestRef request)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (request.Issue <= 0 || !GhInputs.IsRepository(request.Repository))
        {
            throw new ArgumentException("The request is not owner/name and a positive issue number.", nameof(request));
        }
    }

    private static void CheckLabel(string label)
    {
        if (!GhInputs.IsLabel(label))
        {
            throw new ArgumentException("The label is blank, too long or holds control characters.", nameof(label));
        }
    }

    private async Task RunAsync(string operation, CancellationToken cancellationToken, params string[] arguments)
    {
        var result = await runner.RunAsync(arguments, cancellationToken).ConfigureAwait(false);
        if (!result.Succeeded)
        {
            throw new GhFailedException(operation, result);
        }
    }
}
