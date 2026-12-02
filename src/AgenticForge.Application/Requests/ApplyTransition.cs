using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// Fourth use case and the first that writes: it performs a Domain <see cref="Transition"/> as the orchestrator does after a
/// decision. The order is the orchestrator's: consume the signal label, ensure the labels, remove <c>ready-for-dev</c>, apply
/// the state, post the comment, then dispatch the agent and await its run (ADR-0018).
/// </summary>
/// <remarks>
/// Idempotent (invariant 7). The current labels are read first and a label is written only when it makes a difference. A
/// comment is not posted again when the engine's own comment with the same body is already there after the last comment
/// that is not the engine's (so a later round, after a new agent or human comment, posts again); the engine's comments are
/// those by <c>botLogin</c> that start with the marker. An agent is not dispatched again when the labels already show the
/// state its dispatch set (a <c>Set</c> label present, a <c>Remove</c> label gone); a <c>Clear</c> leaves no such trace, so a
/// dispatch after it is never skipped.
/// Fail closed (invariant 6). A write that fails throws, after a best-effort move of the request to <c>blocked</c> so it does
/// not look as if it were going on; a repeated apply then sets the state again and dispatches. A run that did not start or
/// did not complete is a <see cref="ApplyKind.Blocked"/> outcome with the state <c>blocked</c> and its comment. A plan
/// pull request the thread needs but cannot be found blocks before anything is written.
/// Untrusted text never reaches a comment: the texts are fixed, and the few facts they name are checked first
/// (<see cref="ApplyContext"/>). Left for later: the review gate, the stage limit and the hand-off of a long wait.
/// </remarks>
public sealed class ApplyTransition
{
    private static readonly string[] AllLabels = ["forge", "ready-for-dev", "clarified", "retry"];

    private readonly IGitHubReader _reader;
    private readonly IGitHubWriter _writer;
    private readonly IAgentDispatcher _dispatcher;
    private readonly string _botLogin;

    /// <summary>Creates the use case. <paramref name="botLogin"/> is the exact login of the engine's bot, whose comments carry the marker.</summary>
    public ApplyTransition(IGitHubReader reader, IGitHubWriter writer, IAgentDispatcher dispatcher, string botLogin)
    {
        _reader = reader ?? throw new ArgumentNullException(nameof(reader));
        _writer = writer ?? throw new ArgumentNullException(nameof(writer));
        _dispatcher = dispatcher ?? throw new ArgumentNullException(nameof(dispatcher));
        _botLogin = botLogin ?? throw new ArgumentNullException(nameof(botLogin));
    }

    /// <summary>Performs the transition and says what was done.</summary>
    public async Task<ApplyOutcome> ExecuteAsync(
        RequestRef request,
        Transition transition,
        AgentWait wait,
        ApplyContext? context,
        CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);
        ArgumentNullException.ThrowIfNull(transition);
        ArgumentNullException.ThrowIfNull(wait);
        context ??= ApplyContext.None;
        if (context.ConsumedLabel is not (null or "clarified" or "retry"))
        {
            throw new ArgumentException("Only the signal labels `clarified` and `retry` are consumed.", nameof(context));
        }

        var labels = new LabelEdits(_writer, request, await _reader.GetLabelsAsync(request, cancellationToken).ConfigureAwait(false));
        try
        {
            return await RunAsync(request, transition, wait, context, labels, cancellationToken).ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            await TryBlockAsync(labels, cancellationToken).ConfigureAwait(false);
            throw;
        }
    }

    private async Task<ApplyOutcome> RunAsync(
        RequestRef request, Transition transition, AgentWait wait, ApplyContext context, LabelEdits labels, CancellationToken ct)
    {
        // A signal, consumed at once (orchestrate.py:645, 604), even when the decision ignores the event.
        if (context.ConsumedLabel is { } consumed)
        {
            await labels.RemoveAsync(consumed, ct).ConfigureAwait(false);
        }

        if (transition.Outcome == Outcome.Ignored)
        {
            return Result(ApplyKind.Ignored, labels, reason: transition.Reason);
        }

        // The plan pull request a thread needs is looked up before the first write: without it nothing is half done.
        var plan = transition.Outcome == Outcome.Dispatch && transition.Thread == ResultThread.PlanPullRequest
            ? await _reader.FindOpenPlanPullRequestAsync(request, ct).ConfigureAwait(false)
            : null;
        if (transition.Outcome == Outcome.Dispatch && transition.Thread == ResultThread.PlanPullRequest && plan is null)
        {
            return await ApplyBlockedAsync(request, labels, Reason.NoPullRequest, context, ct).ConfigureAwait(false);
        }

        var alreadySet = ShowsApplied(transition.State, labels);

        if (transition.EnsureLabels)
        {
            await EnsureLabelsAsync(request, ct).ConfigureAwait(false);
        }

        if (transition.RemoveReadyForDev)
        {
            await labels.RemoveAsync("ready-for-dev", ct).ConfigureAwait(false);
        }

        await labels.ApplyAsync(transition.State, ct).ConfigureAwait(false);

        switch (transition.Outcome)
        {
            case Outcome.Blocked:
                return await CommentBlockedAsync(request, labels, TransitionTexts.Blocked(transition.Reason, request.Issue, context), transition.Reason, null, ct)
                    .ConfigureAwait(false);
            case Outcome.Review:
                return Result(ApplyKind.ReviewPending, labels);
            case Outcome.Hold:
                var held = transition.PostClarificationQuestions
                    ? await PostOnceAsync(request, TransitionTexts.Questions, ct).ConfigureAwait(false)
                    : (Posted: false, Present: false);
                return Result(ApplyKind.Held, labels, held);
            default:
                break;
        }

        var dispatch = new AgentDispatch(
            transition.Dispatch!.Value.ToString().ToLowerInvariant(),
            request,
            plan?.Number ?? request.Issue,
            plan?.Number,
            plan is null ? null : $"forge/issue-{request.Issue}");

        if (alreadySet)
        {
            return Result(ApplyKind.AlreadyDispatched, labels, dispatch: dispatch);
        }

        var run = await _dispatcher.DispatchAndAwaitAsync(dispatch, wait, ct).ConfigureAwait(false);
        if (run.Status == AgentRunStatus.Completed)
        {
            return Result(ApplyKind.Dispatched, labels, dispatch: dispatch, run: run);
        }

        var text = run.Status == AgentRunStatus.NotStarted
            ? TransitionTexts.RunNotStarted(dispatch.Agent, request.Repository, request.Issue, context)
            : TransitionTexts.RunTimedOut(dispatch.Agent, wait.Timeout, context);
        await labels.ApplyAsync(StateEffect.Set(StateLabel.Blocked), ct).ConfigureAwait(false);
        return await CommentBlockedAsync(request, labels, text, Reason.None, run.Status, ct, dispatch).ConfigureAwait(false);
    }

    /// <summary>A decision already blocked before anything was written: the same writes a block has.</summary>
    private async Task<ApplyOutcome> ApplyBlockedAsync(RequestRef request, LabelEdits labels, Reason reason, ApplyContext context, CancellationToken ct)
    {
        await labels.ApplyAsync(StateEffect.Set(StateLabel.Blocked), ct).ConfigureAwait(false);
        return await CommentBlockedAsync(request, labels, TransitionTexts.Blocked(reason, request.Issue, context), reason, null, ct)
            .ConfigureAwait(false);
    }

    private async Task<ApplyOutcome> CommentBlockedAsync(
        RequestRef request,
        LabelEdits labels,
        string text,
        Reason reason,
        AgentRunStatus? runFailure,
        CancellationToken ct,
        AgentDispatch? dispatch = null)
    {
        var comment = await PostOnceAsync(request, text, ct).ConfigureAwait(false);
        return Result(ApplyKind.Blocked, labels, comment, reason: reason, runFailure: runFailure, dispatch: dispatch);
    }

    /// <summary>True when the labels already show a dispatch's state effect applied; only a Set or a Remove leaves such a trace.</summary>
    private static bool ShowsApplied(StateEffect effect, LabelEdits labels) => effect.Kind switch
    {
        StateEffectKind.Set => labels.Has(StateLabels.Name(effect.Label!.Value)),
        StateEffectKind.Remove => !labels.Has(StateLabels.Name(effect.Label!.Value)),
        _ => false,
    };

    private async Task EnsureLabelsAsync(RequestRef request, CancellationToken ct)
    {
        foreach (var name in AllLabels.Concat(Enum.GetValues<StateLabel>().Select(StateLabels.Name)))
        {
            await _writer.EnsureLabelAsync(request.Repository, name, ct).ConfigureAwait(false);
        }
    }

    /// <summary>Posts the comment unless the engine's identical comment is already in the tail of the thread.</summary>
    private async Task<(bool Posted, bool Present)> PostOnceAsync(RequestRef request, string body, CancellationToken ct)
    {
        var comments = await _reader.GetCommentsAsync(request.Repository, request.Issue, ct).ConfigureAwait(false);
        var ordered = comments.OrderBy(c => c.CreatedAt, StringComparer.Ordinal).ToList();
        var lastOther = ordered.FindLastIndex(c => !IsEngine(c));
        if (ordered.Skip(lastOther + 1).Any(c => string.Equals(c.Body, body, StringComparison.Ordinal)))
        {
            return (false, true);
        }

        await _writer.CommentAsync(request, body, ct).ConfigureAwait(false);
        return (true, false);
    }

    private bool IsEngine(IssueComment comment) =>
        string.Equals(comment.Author, _botLogin, StringComparison.Ordinal) && TransitionTexts.IsMarked(comment.Body);

    /// <summary>After a failed write: the request is marked blocked so it does not look as if it were going on. Failures here are swallowed; the first one is rethrown by the caller.</summary>
    private static async Task TryBlockAsync(LabelEdits labels, CancellationToken ct)
    {
        try
        {
            await labels.ApplyAsync(StateEffect.Set(StateLabel.Blocked), ct).ConfigureAwait(false);
        }
#pragma warning disable CA1031 // Best effort: the original failure is the one that surfaces.
        catch (Exception)
#pragma warning restore CA1031
        {
        }
    }

    private static ApplyOutcome Result(
        ApplyKind kind,
        LabelEdits labels,
        (bool Posted, bool Present) comment = default,
        Reason reason = Reason.None,
        AgentRunStatus? runFailure = null,
        AgentDispatch? dispatch = null,
        AgentRunOutcome? run = null) =>
        new()
        {
            Kind = kind,
            Reason = reason,
            RunFailure = runFailure,
            LabelsAdded = [.. labels.Added],
            LabelsRemoved = [.. labels.Removed],
            CommentPosted = comment.Posted,
            CommentAlreadyPresent = comment.Present,
            Dispatch = dispatch,
            Run = run,
        };
}
