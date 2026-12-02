using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Paths;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// Third use case, read-only: when the Coder's work is ready for review, decide whether the Reviewer may start. It is
/// <c>start_review</c> of <c>orchestrate.py</c> (lines 430-456) without its writes: nothing is blocked, posted or
/// dispatched. The decision itself is <see cref="ReviewGate"/>; this class only gathers its facts through the ports.
/// </summary>
/// <remarks>
/// Order, as in the orchestrator: no open plan pull request is a block (<see cref="Reason.NoPlanPullRequestForReview"/>,
/// nothing else is read); then the changed files of that pull request and the approved plan's paths are read and the gate
/// decides (unreadable files, unreadable plan, scope, sensitive paths); then ADR-0047 decision 7 binds the review to the
/// plan commit; unlike <see cref="DecideApproval"/>, which needs the head to equal it, the review accepts the Coder's own commits.
/// <para>
/// Trust is by author: the approved plan is the newest comment by the bot login that starts with the Planner heading, on the
/// issue or the plan pull request. Any other comment is untrusted data and is never read. A trusted Planner comment the
/// reader refuses, whose block names another agent than its heading, or whose paths cannot be read, gives no paths, which
/// the gate blocks on (invariant 6, fail closed). The facts are taken from that one comment; nothing is merged from an
/// older one.
/// </para>
/// <para>
/// Plan binding: when that comment's first non-blank line under the heading is `Plan commit: &lt;40 hex&gt;`, the plan pull
/// request head must equal it, or descend from it through commits made only by the engine identity (the Coder's passes, as
/// <c>plan_binding_reasons</c> of <c>deliver.py</c> binds the Coder). Otherwise the review is refused
/// (<see cref="PlanBindingRefusal"/>): the commit is not an ancestor, a commit by another identity follows it, or the
/// history cannot be read (fail closed). The binding is checked only after the gate allows, so every gate block keeps the
/// reason the orchestrator gives. Left for later: every write.
/// </para>
/// </remarks>
public sealed class DecideReviewStart
{
    private readonly IGitHubReader _github;
    private readonly IAgentResultReader _results;
    private readonly IPlanBranchHistory _history;
    private readonly SensitivePaths _sensitive;
    private readonly string _botLogin;

    /// <summary>
    /// Creates the use case. <paramref name="botLogin"/> is the exact login of the engine's bot; <paramref name="sensitive"/>
    /// holds the engine's sensitive paths.
    /// </summary>
    public DecideReviewStart(IGitHubReader github, IAgentResultReader results, IPlanBranchHistory history, SensitivePaths sensitive, string botLogin)
    {
        _github = github ?? throw new ArgumentNullException(nameof(github));
        _results = results ?? throw new ArgumentNullException(nameof(results));
        _history = history ?? throw new ArgumentNullException(nameof(history));
        _sensitive = sensitive ?? throw new ArgumentNullException(nameof(sensitive));
        _botLogin = botLogin ?? throw new ArgumentNullException(nameof(botLogin));
    }

    /// <summary>Reads the facts of the request's implementation and decides whether the Reviewer may start.</summary>
    public async Task<ReviewStartOutcome> ExecuteAsync(RequestRef request, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);

        var plan = await _github.FindOpenPlanPullRequestAsync(request, cancellationToken).ConfigureAwait(false);
        if (plan is null)
        {
            return ReviewStartOutcome.NoPlanPullRequest();
        }

        var changed = await _github.GetChangedFilesAsync(request.Repository, plan.Number, cancellationToken).ConfigureAwait(false);
        var planner = await LatestPlannerAsync(request, plan, cancellationToken).ConfigureAwait(false);
        var facts = new ReviewFacts(
            changed,
            planner is null ? null : ApprovedPathsOf(planner),
            request.Issue.ToString(CultureInfo.InvariantCulture),
            _sensitive);

        var gate = ReviewGate.Evaluate(facts);
        var binding = gate.Next.Outcome == Outcome.Dispatch ? await BindingRefusalOfAsync(request, planner, plan, cancellationToken).ConfigureAwait(false) : null;
        return ReviewStartOutcome.Decided(gate, facts, binding);
    }

    /// <summary>The newest trusted Planner comment of the issue and the plan pull request, or null (orchestrate.py:319-339).</summary>
    private async Task<IssueComment?> LatestPlannerAsync(RequestRef request, PullRequestInfo plan, CancellationToken cancellationToken)
    {
        var comments = new List<IssueComment>(
            await _github.GetCommentsAsync(request.Repository, request.Issue, cancellationToken).ConfigureAwait(false));
        comments.AddRange(await _github.GetCommentsAsync(request.Repository, plan.Number, cancellationToken).ConfigureAwait(false));

        // A stable sort, so of two results with the same time the later one read wins, as Python's sort does.
        return comments
            .Where(c => string.Equals(c.Author, _botLogin, StringComparison.Ordinal) && ResultTrust.StageOf(c.Body) == Stage.Planner)
            .OrderBy(c => c.CreatedAt, StringComparer.Ordinal)
            .LastOrDefault();
    }

    /// <summary>The approved plan's paths, or null when the result is not accepted or its list cannot be read.</summary>
    private IReadOnlyList<string>? ApprovedPathsOf(IssueComment planner)
    {
        var reading = _results.Read(planner.Body);
        var agrees = reading.IsValid && string.Equals(reading.Agent, nameof(Stage.Planner), StringComparison.OrdinalIgnoreCase);
        return agrees ? reading.Plan?.Paths : null;
    }

    /// <summary>ADR-0047 decision 7: the plan pull request head must be the plan commit the trusted Planner comment names, or descend from it by engine commits only.</summary>
    private async Task<PlanBindingRefusal?> BindingRefusalOfAsync(
        RequestRef request, IssueComment? planner, PullRequestInfo plan, CancellationToken cancellationToken)
    {
        var claim = planner is null ? PlanCommitClaim.Absent : PlanCommitClaim.Read(planner.Body);
        if (!claim.IsPresent)
        {
            return null;
        }

        if (claim.IsMalformed)
        {
            return PlanBindingRefusal.PlanCommitMalformed;
        }

        if (claim.Matches(plan.HeadSha))
        {
            return null;
        }

        var relation = await _history.GetRelationAsync(request.Repository, claim.Sha!, plan.HeadSha, cancellationToken).ConfigureAwait(false);
        if (relation is null)
        {
            return PlanBindingRefusal.HistoryUnreadable;
        }

        if (!relation.PlanCommitIsAncestor)
        {
            return PlanBindingRefusal.NotDescendant;
        }

        return relation.OnlyEngineCommitsSince ? null : PlanBindingRefusal.CommitsByOthers;
    }
}
