using System;
using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// <see cref="IWorkflowRuns"/> over the <c>gh</c> CLI: one <c>gh api repos/&lt;engine&gt;/actions/runs/&lt;id&gt;</c> call, as
/// <c>orchestrate.cs</c> reads a run's status, conclusion and start time. A failed call, malformed output or a run whose id
/// differs from the one asked is null, never a guess; only cancellation throws. The status and conclusion are GitHub's text
/// and are kept only when they have the shape of one (<c>[a-z_]+</c>), and the start time only when it is an ISO 8601 instant.
/// An invalid engine repository or a run id that is not positive is a caller bug and throws <see cref="ArgumentException"/>.
/// </summary>
public sealed class GhWorkflowRuns : IWorkflowRuns
{
    private static readonly Regex Word = new(@"\A[a-z_]{1,40}\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));

    // An instant names its zone: <c>K</c> alone would also accept a time with none.
    private static readonly Regex Zone = new(@"(?:Z|[+-][0-9]{2}:[0-9]{2})\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));

    private static readonly string[] InstantFormats = ["yyyy-MM-dd'T'HH:mm:ssK", "yyyy-MM-dd'T'HH:mm:ss.FFFFFFFK"];

    private readonly IGhRunner runner;
    private readonly string engineRepository;

    /// <summary>Creates a reader for the runs of <paramref name="engineRepository"/>.</summary>
    public GhWorkflowRuns(IGhRunner runner, string engineRepository)
    {
        this.runner = runner ?? throw new ArgumentNullException(nameof(runner));
        if (!GhInputs.IsRepository(engineRepository))
        {
            throw new ArgumentException("The engine repository is not owner/name.", nameof(engineRepository));
        }

        this.engineRepository = engineRepository;
    }

    /// <inheritdoc />
    public async Task<WorkflowRunInfo?> GetRunAsync(long runId, CancellationToken cancellationToken)
    {
        if (runId <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(runId), "The run id must be positive.");
        }

        GhResult result;
        try
        {
            result = await runner.RunAsync(["api", $"repos/{engineRepository}/actions/runs/{runId.ToString(CultureInfo.InvariantCulture)}"], cancellationToken).ConfigureAwait(false);
        }
        catch (Exception e) when (e is not OperationCanceledException)
        {
            return null;
        }

        return result.Succeeded ? Parse(result.StdOut, runId) : null;
    }

    private static WorkflowRunInfo? Parse(string output, long runId)
    {
        var values = GhJson.ParseValues(output);
        if (values is not { Count: 1 } || values[0].ValueKind != JsonValueKind.Object)
        {
            return null;
        }

        var run = values[0];
        if (!run.TryGetProperty("id", out var id) || id.ValueKind != JsonValueKind.Number || !id.TryGetInt64(out var found) || found != runId)
        {
            return null;
        }

        return new WorkflowRunInfo(found, Shaped(GhJson.Text(run, "status")) ?? string.Empty, Shaped(GhJson.Text(run, "conclusion")), Instant(GhJson.Text(run, "run_started_at")));
    }

    private static string? Shaped(string? value) => value is not null && Word.IsMatch(value) ? value : null;

    private static string? Instant(string? value) =>
        value is not null && Zone.IsMatch(value) && DateTimeOffset.TryParseExact(value, InstantFormats, CultureInfo.InvariantCulture, DateTimeStyles.None, out _) ? value : null;
}
