using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Approval;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// Second use case, read-only: when `ready-for-dev` is added to a request, decide whether the approval is honoured. It is
/// the `approve` decision of <c>orchestrate.py</c> (<c>handle_human</c> and <c>approve</c>, lines 372-393 and 470-535)
/// without its writes: no label is removed, nothing is posted and nothing is dispatched. The decision itself is
/// <see cref="ApprovalPolicy"/>; this class only gathers its facts through the ports.
/// </summary>
/// <remarks>
/// Order, as in the orchestrator: the approver must be a human with write access (otherwise the event is ignored and
/// nothing else is read), then the policy decides, then ADR-0047 decision 7 binds the approval to the plan commit.
/// <para>
/// Trust is by author: the plan is the newest comment by the bot login that starts with the Planner heading, on the issue
/// or the plan pull request. Any other comment is untrusted data and is never read. A trusted Planner comment the reader
/// refuses, or whose block names another agent than its heading, is a plan with an unknown status, which the policy
/// refuses (invariant 6, fail closed). The facts are taken from that one comment; nothing is merged from an older one.
/// </para>
/// <para>
/// Plan binding: the line `Plan commit: &lt;40 hex&gt;` is the first non-blank line under the heading of that same trusted
/// comment (<see cref="PlanCommitClaim"/>). When it is there, the plan pull request head must equal it, otherwise the
/// approval is refused (<see cref="PlanBindingRefusal.PlanCommitMismatch"/>; a line that is not 40 hex is
/// <see cref="PlanBindingRefusal.PlanCommitMalformed"/>). When the comment has no such line it is a plan posted before the
/// binding existed and is read as before. The binding is checked only after the policy accepts, so every policy refusal
/// keeps the reason the orchestrator gives. Left for later: confirming that the label event is the sender's own (ADR-0031),
/// the review gate's binding, and every write.
/// </para>
/// </remarks>
public sealed class DecideApproval
{
    private readonly IGitHubReader _github;
    private readonly IAgentResultReader _results;
    private readonly ApprovalPolicy _policy;
    private readonly string _botLogin;

    /// <summary>
    /// Creates the use case. <paramref name="botLogin"/> is the exact login of the engine's bot; <paramref name="policy"/>
    /// holds the engine's approval configuration.
    /// </summary>
    public DecideApproval(IGitHubReader github, IAgentResultReader results, ApprovalPolicy policy, string botLogin)
    {
        _github = github ?? throw new ArgumentNullException(nameof(github));
        _results = results ?? throw new ArgumentNullException(nameof(results));
        _policy = policy ?? throw new ArgumentNullException(nameof(policy));
        _botLogin = botLogin ?? throw new ArgumentNullException(nameof(botLogin));
    }

    /// <summary>Reads the facts of the approval by <paramref name="approver"/> (the label event's sender) and decides it.</summary>
    public async Task<ApprovalOutcome> ExecuteAsync(RequestRef request, string approver, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);
        ArgumentNullException.ThrowIfNull(approver);

        var writer = await _github.GetWriterAsync(request.Repository, approver, cancellationToken).ConfigureAwait(false);
        if (!HumanWriter.IsAuthorised(writer))
        {
            return ApprovalOutcome.Ignored(Reason.SenderNotAuthorised);
        }

        var labels = await _github.GetLabelsAsync(request, cancellationToken).ConfigureAwait(false);
        var requester = _policy.AllowSelfApproval
            ? string.Empty
            : await _github.GetRequesterAsync(request, cancellationToken).ConfigureAwait(false);
        var plan = await _github.FindOpenPlanPullRequestAsync(request, cancellationToken).ConfigureAwait(false);
        var planner = await LatestPlannerAsync(request, plan, cancellationToken).ConfigureAwait(false);

        var changed = plan is not null && _policy.SensitivePaths.IsConfigured
            ? await _github.GetChangedFilesAsync(request.Repository, plan.Number, cancellationToken).ConfigureAwait(false)
            : null;
        var role = _policy.SensitivePaths.IsConfigured
            ? await _github.GetRoleNameAsync(request.Repository, approver, cancellationToken).ConfigureAwait(false)
            : string.Empty;

        var facts = new ApprovalFacts(
            approver,
            labels.Contains(StateLabels.Name(StateLabel.SpecReview)),
            requester,
            plan is not null,
            planner is null ? null : PlanFactsOf(planner),
            changed,
            role);

        var decision = _policy.Evaluate(facts);
        return ApprovalOutcome.Decided(decision, facts, decision.IsApproved ? BindingRefusalOf(planner, plan) : null);
    }

    /// <summary>The newest trusted Planner comment of the issue and the plan pull request, or null (orchestrate.py:319-339).</summary>
    private async Task<IssueComment?> LatestPlannerAsync(RequestRef request, PullRequestInfo? plan, CancellationToken cancellationToken)
    {
        var comments = new List<IssueComment>(
            await _github.GetCommentsAsync(request.Repository, request.Issue, cancellationToken).ConfigureAwait(false));
        if (plan is not null)
        {
            comments.AddRange(await _github.GetCommentsAsync(request.Repository, plan.Number, cancellationToken).ConfigureAwait(false));
        }

        // A stable sort, so of two results with the same time the later one read wins, as Python's sort does.
        return comments
            .Where(c => string.Equals(c.Author, _botLogin, StringComparison.Ordinal) && ResultTrust.StageOf(c.Body) == Stage.Planner)
            .OrderBy(c => c.CreatedAt, StringComparer.Ordinal)
            .LastOrDefault();
    }

    /// <summary>The policy's view of a trusted Planner comment: unknown status and no paths when the result is not accepted.</summary>
    private PlanFacts PlanFactsOf(IssueComment planner)
    {
        var reading = _results.Read(planner.Body);
        var agrees = reading.IsValid && string.Equals(reading.Agent, nameof(Stage.Planner), StringComparison.OrdinalIgnoreCase);
        if (!agrees)
        {
            return new PlanFacts(AgentStatus.Unknown, string.Empty, string.Empty, null);
        }

        var summary = reading.Plan;
        return new PlanFacts(
            AgentStatuses.Parse(reading.Status),
            summary?.AppTasks ?? string.Empty,
            summary?.InfraTasks ?? string.Empty,
            summary?.Paths);
    }

    /// <summary>ADR-0047 decision 7: the plan pull request head must be the commit the trusted Planner comment names.</summary>
    private static PlanBindingRefusal? BindingRefusalOf(IssueComment? planner, PullRequestInfo? plan)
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

        return plan is not null && claim.Matches(plan.HeadSha) ? null : PlanBindingRefusal.PlanCommitMismatch;
    }
}
