using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// First use case, read-only: from a request's labels, the bot's result comments and the plan pull request, decide the
/// stage the request is at and the agent to dispatch next. It is the `retry` decision of <c>orchestrate.py</c>
/// (<c>retry</c>, lines 597-622) without its writes: the `retry` label is not consumed, nothing is dispatched,
/// no label is changed and nothing is posted. The decision itself is <see cref="StageRules.Retry"/>.
/// </summary>
/// <remarks>
/// Trust is by author: only a comment by the bot login that starts with a stage heading is a result
/// (<see cref="ResultTrust"/>). Every other comment is untrusted data and is never given to the result reader. A trusted
/// comment the reader refuses, or whose block names another agent than its heading, counts with an unknown status, which
/// the Domain blocks on (invariant 6, fail closed). Left for later use cases: handling an agent run (fresh-result
/// check), approval, the review gate, starting a request, resuming after clarification, and every write.
/// </remarks>
public sealed class DetermineNextStep
{
    private const string ReadyForDevLabel = "ready-for-dev";

    private readonly IGitHubReader _github;
    private readonly IAgentResultReader _results;
    private readonly string _botLogin;

    /// <summary>Creates the use case. <paramref name="botLogin"/> is the exact login of the engine's bot.</summary>
    public DetermineNextStep(IGitHubReader github, IAgentResultReader results, string botLogin)
    {
        _github = github ?? throw new ArgumentNullException(nameof(github));
        _results = results ?? throw new ArgumentNullException(nameof(results));
        _botLogin = botLogin ?? throw new ArgumentNullException(nameof(botLogin));
    }

    /// <summary>Reads the request's facts and decides what comes next for it.</summary>
    public async Task<NextStepDecision> ExecuteAsync(RequestRef request, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);

        var labels = await _github.GetLabelsAsync(request, cancellationToken).ConfigureAwait(false);
        var plan = await _github.FindOpenPlanPullRequestAsync(request, cancellationToken).ConfigureAwait(false);

        // Results live on the issue and, once it exists, on the plan pull request (orchestrate.py:327-333).
        var comments = new List<IssueComment>(
            await _github.GetCommentsAsync(request.Repository, request.Issue, cancellationToken).ConfigureAwait(false));
        if (plan is not null)
        {
            comments.AddRange(await _github.GetCommentsAsync(request.Repository, plan.Number, cancellationToken).ConfigureAwait(false));
        }

        var trusted = ResultTrust.Trusted(comments.Select(ToResultComment), _botLogin);
        var newest = trusted.Count == 0 ? null : trusted[^1];
        var facts = new RetryFacts(StateLabelsOn(labels), newest, plan is not null, labels.Contains(ReadyForDevLabel));
        return new NextStepDecision(StageRules.Retry(facts), facts);
    }

    private static HashSet<StateLabel> StateLabelsOn(IReadOnlySet<string> labels) =>
        Enum.GetValues<StateLabel>().Where(label => labels.Contains(StateLabels.Name(label))).ToHashSet();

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
