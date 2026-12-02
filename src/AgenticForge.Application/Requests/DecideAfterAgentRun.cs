using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// Third use case, read-only: after an agent run finished, decide the next transition of the request. It is the decision of
/// <c>handle_agent</c> (<c>orchestrate.py</c> 657-694) without its writes: nothing is dispatched, labelled or posted, and
/// the same facts give the same decision however often it runs. The decision itself is <see cref="StageRules.AfterRun"/>.
/// </summary>
/// <remarks>
/// Fail closed (invariant 6). A run that is unknown, not completed, did not conclude <c>success</c>, or has no start time is
/// read as a run that ended badly; it is never read as success. A result counts only when the bot wrote it
/// (<see cref="ResultTrust"/>), its block agrees with its heading, and it is not older than the run's start; an impostor's
/// comment, a stale result or a refused one never decides success. The plan pull request is read for its comments and for the
/// Planner's need of it. Left for later: the writes and the wait for the run.
/// </remarks>
public sealed class DecideAfterAgentRun
{
    private readonly IGitHubReader _github;
    private readonly IWorkflowRuns _runs;
    private readonly IAgentResultReader _results;
    private readonly string _botLogin;

    /// <summary>Creates the use case. <paramref name="botLogin"/> is the exact login of the engine's bot.</summary>
    public DecideAfterAgentRun(IGitHubReader github, IWorkflowRuns runs, IAgentResultReader results, string botLogin)
    {
        _github = github ?? throw new ArgumentNullException(nameof(github));
        _runs = runs ?? throw new ArgumentNullException(nameof(runs));
        _results = results ?? throw new ArgumentNullException(nameof(results));
        _botLogin = botLogin ?? throw new ArgumentNullException(nameof(botLogin));
    }

    /// <summary>Reads the finished run and the request's results, and decides what comes next.</summary>
    public async Task<AgentRunDecision> ExecuteAsync(RequestRef request, Stage stage, long runId, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);

        var run = await _runs.GetRunAsync(runId, cancellationToken).ConfigureAwait(false);
        var plan = await _github.FindOpenPlanPullRequestAsync(request, cancellationToken).ConfigureAwait(false);

        // Results live on the issue and, once it exists, on the plan pull request (orchestrate.py:327-333).
        var comments = new List<IssueComment>(
            await _github.GetCommentsAsync(request.Repository, request.Issue, cancellationToken).ConfigureAwait(false));
        if (plan is not null)
        {
            comments.AddRange(await _github.GetCommentsAsync(request.Repository, plan.Number, cancellationToken).ConfigureAwait(false));
        }

        var latest = ResultTrust.Latest(comments.ConvertAll(ToResultComment), _botLogin, stage);
        var facts = new AgentRun(ConclusionOf(run), stage, latest, run?.RunStartedAt ?? string.Empty, plan is not null);
        return new AgentRunDecision(stage, StageRules.AfterRun(facts), facts);
    }

    /// <summary>The conclusion of a finished run with a start time; empty (not success) for anything else.</summary>
    private static string ConclusionOf(WorkflowRunInfo? run) =>
        run is not null
        && string.Equals(run.Status, "completed", StringComparison.Ordinal)
        && !string.IsNullOrEmpty(run.RunStartedAt)
            ? run.Conclusion ?? string.Empty
            : string.Empty;

    /// <summary>Maps a comment to the Domain's input; only a candidate trusted result is read (untrusted text is never parsed).</summary>
    private ResultComment ToResultComment(IssueComment comment)
    {
        var stage = ResultTrust.StageOf(comment.Body);
        var candidate = stage is not null && string.Equals(comment.Author, _botLogin, StringComparison.Ordinal);
        return new ResultComment(comment.Author, comment.CreatedAt, comment.Body, candidate ? StatusOf(comment.Body, stage!.Value) : string.Empty);
    }

    /// <summary>The status of an accepted result whose block agrees with its heading; empty (unknown) otherwise.</summary>
    private string StatusOf(string body, Stage stage)
    {
        var reading = _results.Read(body);
        var agrees = reading.IsValid
            && string.Equals(reading.Agent, stage.ToString(), StringComparison.OrdinalIgnoreCase);
        return agrees ? reading.Status ?? string.Empty : string.Empty;
    }
}
