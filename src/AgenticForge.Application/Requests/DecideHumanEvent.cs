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
/// Third use case, read-only: decide a human `forge` (start) or `clarified` (resume) label event. It is
/// <c>handle_human</c>, <c>start_request</c> and <c>resume_after_clarification</c> of <c>orchestrate.py</c>
/// (lines 459-469, 537-554 and 624-650) without their writes: no label is removed, nothing is dispatched and nothing is
/// posted. The decisions are <see cref="HumanEventGate"/> and <see cref="StageRules"/>; this class gathers their facts.
/// </summary>
/// <remarks>
/// Order, as in the orchestrator: the Domain gate first (only `issues/labeled` for the four labels, then the label event
/// confirmed, then a human writer sender), then the request's own labels. The sender's writer facts are read only when the
/// event got past the two checks before it, so an unrelated or unconfirmed event reads nothing. A `ready-for-dev` or
/// `retry` event is an accepted human event of another route and is reported as <see cref="HumanEventVerdict.OtherRoute"/>
/// without reading the request.
/// <para>
/// Trust: the sender and label are claims of the event and are never trusted; the sender must be a human writer according
/// to GitHub. Resume reads only comments by the bot login whose body starts with a BA or Planner result heading
/// (<see cref="ResultTrust"/>); every other comment is untrusted data and ignored, and no result text is parsed (the resume
/// depends only on which agent spoke last, as in the orchestrator). A failed lookup is a null or empty fact, which refuses.
/// </para>
/// <para>
/// Idempotency: start is ignored while the request holds any of the in-progress state labels, resume while it is not
/// waiting for clarification, so a repeated event changes nothing once the first has been performed. The `clarified`
/// signal is reported as consumed even when the resume is ignored, as the orchestrator removes it before checking.
/// Left for later: the ADR-0031 confirmation itself, the approval and retry routes, and every write.
/// </para>
/// </remarks>
public sealed class DecideHumanEvent
{
    private readonly IGitHubReader _github;
    private readonly string _botLogin;

    /// <summary>Creates the use case. <paramref name="botLogin"/> is the exact login of the engine's bot.</summary>
    public DecideHumanEvent(IGitHubReader github, string botLogin)
    {
        _github = github ?? throw new ArgumentNullException(nameof(github));
        _botLogin = botLogin ?? throw new ArgumentNullException(nameof(botLogin));
    }

    /// <summary>Decides <paramref name="humanEvent"/> on <paramref name="request"/>.</summary>
    public async Task<HumanEventOutcome> ExecuteAsync(RequestRef request, HumanEvent humanEvent, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);
        ArgumentNullException.ThrowIfNull(humanEvent);

        // The gate decides the event and the label before the sender, so a sender with no known rights stands in first:
        // only when that is all that stops the event are the sender's rights read.
        var gate = HumanEventGate.Evaluate(
            humanEvent.EventAction, humanEvent.Label, humanEvent.LabelConfirmed, new WriterFacts(humanEvent.Sender, null, null));
        if (gate.Reason == Reason.SenderNotAuthorised)
        {
            var writer = await _github.GetWriterAsync(request.Repository, humanEvent.Sender, cancellationToken).ConfigureAwait(false);
            gate = HumanEventGate.Evaluate(humanEvent.EventAction, humanEvent.Label, humanEvent.LabelConfirmed, writer);
        }

        if (gate.Route == HumanRoute.Ignored)
        {
            return HumanEventOutcome.Ignored(HumanRoute.Ignored, gate.Reason);
        }

        return gate.Route switch
        {
            HumanRoute.StartRequest => await StartAsync(request, gate, cancellationToken).ConfigureAwait(false),
            HumanRoute.Resume => await ResumeAsync(request, gate, cancellationToken).ConfigureAwait(false),
            _ => HumanEventOutcome.OtherRoute(gate.Route, gate.ConsumedLabel),
        };
    }

    private async Task<HumanEventOutcome> StartAsync(RequestRef request, HumanDecision gate, CancellationToken cancellationToken)
    {
        var labels = await _github.GetLabelsAsync(request, cancellationToken).ConfigureAwait(false);
        var transition = StageRules.StartRequest(labels.Contains("forge"), StateLabelsOn(labels));
        return HumanEventOutcome.FromTransition(gate.Route, gate.ConsumedLabel, transition);
    }

    private async Task<HumanEventOutcome> ResumeAsync(RequestRef request, HumanDecision gate, CancellationToken cancellationToken)
    {
        var labels = await _github.GetLabelsAsync(request, cancellationToken).ConfigureAwait(false);
        if (!labels.Contains(StateLabels.Name(StateLabel.NeedsClarification)))
        {
            return HumanEventOutcome.FromTransition(
                gate.Route, gate.ConsumedLabel, StageRules.Resume(false, null, null, false));
        }

        // Results live on the issue and, once it exists, on the plan pull request (orchestrate.py:327-333).
        var plan = await _github.FindOpenPlanPullRequestAsync(request, cancellationToken).ConfigureAwait(false);
        var comments = new List<IssueComment>(
            await _github.GetCommentsAsync(request.Repository, request.Issue, cancellationToken).ConfigureAwait(false));
        if (plan is not null)
        {
            comments.AddRange(await _github.GetCommentsAsync(request.Repository, plan.Number, cancellationToken).ConfigureAwait(false));
        }

        var results = comments.Select(c => new ResultComment(c.Author, c.CreatedAt, c.Body, string.Empty)).ToList();
        var transition = StageRules.Resume(
            true,
            ResultTrust.Latest(results, _botLogin, Stage.Ba),
            ResultTrust.Latest(results, _botLogin, Stage.Planner),
            plan is not null);
        return HumanEventOutcome.FromTransition(gate.Route, gate.ConsumedLabel, transition);
    }

    private static HashSet<StateLabel> StateLabelsOn(IReadOnlySet<string> labels) =>
        Enum.GetValues<StateLabel>().Where(label => labels.Contains(StateLabels.Name(label))).ToHashSet();
}
