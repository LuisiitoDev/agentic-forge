using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// <see cref="IAgentDispatcher"/> over the <c>gh</c> CLI, with the calls of <c>orchestrate.cs</c>: <c>gh workflow run</c>,
/// then the workflow's runs and the run itself through <c>gh api</c>. The run is found by workflow file, creation time and
/// the run name the agent workflows set (<c>forge-&lt;agent&gt;-claude OWNER/REPO#NUMBER</c>). Values travel as separate
/// arguments, never in a shell string; an invalid input throws <see cref="ArgumentException"/> before <c>gh</c> runs and a
/// failed dispatch throws <see cref="GhFailedException"/>. A failed poll is treated as "not yet", as the orchestrator does,
/// and the timeout bounds it.
/// </summary>
public sealed class GhAgentDispatcher : IAgentDispatcher
{
    private const string TimeFormat = "yyyy-MM-dd'T'HH:mm:ss'Z'";
    private static readonly TimeSpan ClockMargin = TimeSpan.FromSeconds(30);
    private static readonly Regex AgentName = new(@"\A[a-z]+\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));
    private static readonly Regex RunId = new(@"\A[0-9]{1,20}\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));
    private static readonly Regex Conclusion = new(@"\A[a-z_]{1,40}\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));
    private static readonly Regex Ref = new(@"\A[A-Za-z0-9_][A-Za-z0-9_.\-/]*\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));

    private readonly IGhRunner runner;
    private readonly string engineRepository;
    private readonly string engineRef;
    private readonly TimeProvider clock;

    /// <summary>Creates a dispatcher for the agent workflows of <paramref name="engineRepository"/> at <paramref name="engineRef"/>.</summary>
    public GhAgentDispatcher(IGhRunner runner, string engineRepository, string engineRef, TimeProvider? clock = null)
    {
        this.runner = runner ?? throw new ArgumentNullException(nameof(runner));
        if (!GhInputs.IsRepository(engineRepository))
        {
            throw new ArgumentException("The engine repository is not owner/name.", nameof(engineRepository));
        }

        if (!IsRef(engineRef))
        {
            throw new ArgumentException("The engine ref is not a plain branch or tag name.", nameof(engineRef));
        }

        this.engineRepository = engineRepository;
        this.engineRef = engineRef;
        this.clock = clock ?? TimeProvider.System;
    }

    /// <inheritdoc />
    public async Task<AgentRunOutcome> DispatchAndAwaitAsync(AgentDispatch dispatch, AgentWait wait, CancellationToken cancellationToken)
    {
        Check(dispatch, wait);
        var since = clock.GetUtcNow();
        var begun = clock.GetTimestamp();

        await DispatchAsync(dispatch, cancellationToken).ConfigureAwait(false);

        string? id = null;
        for (var attempt = 0; attempt < wait.FindAttempts && id is null; attempt++)
        {
            id = await FindRunAsync(dispatch, since, cancellationToken).ConfigureAwait(false);
            if (id is null)
            {
                await Task.Delay(wait.PollInterval, clock, cancellationToken).ConfigureAwait(false);
            }
        }

        if (id is null)
        {
            return new AgentRunOutcome(AgentRunStatus.NotStarted, string.Empty, null, null);
        }

        var runId = long.Parse(id, NumberStyles.None, CultureInfo.InvariantCulture);
        while (true)
        {
            var completed = await ReadRunAsync(id, cancellationToken).ConfigureAwait(false);
            if (completed is not null)
            {
                return new AgentRunOutcome(AgentRunStatus.Completed, completed.Value.Conclusion, completed.Value.StartedAt, runId);
            }

            if (clock.GetElapsedTime(begun) >= wait.Timeout)
            {
                return new AgentRunOutcome(AgentRunStatus.TimedOut, string.Empty, null, runId);
            }

            await Task.Delay(wait.PollInterval, clock, cancellationToken).ConfigureAwait(false);
        }
    }

    private static bool IsRef(string? value) =>
        value is { Length: > 0 and <= 200 } && Ref.IsMatch(value) && !value.Contains("..", StringComparison.Ordinal) &&
        !value.EndsWith('/') && !value.EndsWith(".lock", StringComparison.Ordinal);

    private static string Number(int value) => value.ToString(CultureInfo.InvariantCulture);

    private static void Check(AgentDispatch dispatch, AgentWait wait)
    {
        ArgumentNullException.ThrowIfNull(dispatch);
        ArgumentNullException.ThrowIfNull(wait);
        ArgumentNullException.ThrowIfNull(dispatch.Request);
        if (dispatch.Agent is null || !AgentName.IsMatch(dispatch.Agent))
        {
            throw new ArgumentException("The agent name is not lower-case letters.", nameof(dispatch));
        }

        if (dispatch.Request.Issue <= 0 || !GhInputs.IsRepository(dispatch.Request.Repository))
        {
            throw new ArgumentException("The request is not owner/name and a positive issue number.", nameof(dispatch));
        }

        if (dispatch.Thread <= 0 || dispatch.PullRequest is <= 0)
        {
            throw new ArgumentException("The thread and the pull request must be positive numbers.", nameof(dispatch));
        }

        if (dispatch.Branch is not null && !IsRef(dispatch.Branch))
        {
            throw new ArgumentException("The branch is not a plain branch name.", nameof(dispatch));
        }

        if (wait.PollInterval < TimeSpan.Zero || wait.FindAttempts < 1 || wait.Timeout <= TimeSpan.Zero)
        {
            throw new ArgumentException("The wait needs a non-negative interval, at least one attempt and a positive timeout.", nameof(wait));
        }
    }

    private async Task DispatchAsync(AgentDispatch dispatch, CancellationToken cancellationToken)
    {
        var repository = dispatch.Request.Repository;
        var arguments = new List<string>
        {
            "workflow", "run", $"forge-{dispatch.Agent}-claude.yml", "--repo", engineRepository, "--ref", engineRef,
            "-f", $"target={repository}", "-f", $"issue={Number(dispatch.Request.Issue)}", "-f", $"thread={Number(dispatch.Thread)}",
            "-f", $"target_repo_name={repository[(repository.IndexOf('/', StringComparison.Ordinal) + 1)..]}",
        };

        if (dispatch.PullRequest is { } pullRequest)
        {
            arguments.AddRange(["-f", $"pr={Number(pullRequest)}"]);
        }

        if (dispatch.Branch is { } branch)
        {
            arguments.AddRange(["-f", $"ref={branch}"]);
        }

        var result = await runner.RunAsync(arguments, cancellationToken).ConfigureAwait(false);
        if (!result.Succeeded)
        {
            throw new GhFailedException("dispatch agent workflow", result);
        }
    }

    private async Task<string?> FindRunAsync(AgentDispatch dispatch, DateTimeOffset since, CancellationToken cancellationToken)
    {
        var margin = (since - ClockMargin).UtcDateTime.ToString(TimeFormat, CultureInfo.InvariantCulture);

        // Every interpolated value was validated in Check: the title holds only letters, digits and . _ - / #, so it cannot leave the jq string.
        var title = $"forge-{dispatch.Agent}-claude {dispatch.Request.Repository}#{Number(dispatch.Request.Issue)}";
        var filter = $"[.workflow_runs[] | select(.display_title == \"{title}\" and .created_at >= \"{margin}\")] | sort_by(.created_at) | last | .id // empty";
        var result = await runner.RunAsync(
            ["api", $"repos/{engineRepository}/actions/workflows/forge-{dispatch.Agent}-claude.yml/runs?event=workflow_dispatch&per_page=30", "--jq", filter],
            cancellationToken).ConfigureAwait(false);

        var id = result.StdOut.Trim();
        return result.Succeeded && RunId.IsMatch(id) ? id : null;
    }

    private async Task<(string Conclusion, DateTimeOffset? StartedAt)?> ReadRunAsync(string id, CancellationToken cancellationToken)
    {
        const string Filter = ".status + \" \" + (.conclusion // \"-\") + \" \" + (.run_started_at // \"-\")";
        var result = await runner.RunAsync(["api", $"repos/{engineRepository}/actions/runs/{id}", "--jq", Filter], cancellationToken).ConfigureAwait(false);
        if (!result.Succeeded)
        {
            return null;
        }

        var parts = result.StdOut.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length != 3 || parts[0] != "completed")
        {
            return null;
        }

        // The conclusion is GitHub's text: keep it only when it has the shape of one, otherwise report none.
        var conclusion = parts[1] != "-" && Conclusion.IsMatch(parts[1]) ? parts[1] : string.Empty;
        DateTimeOffset? startedAt = DateTimeOffset.TryParseExact(parts[2], TimeFormat, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal, out var parsed) ? parsed : null;
        return (conclusion, startedAt);
    }
}
