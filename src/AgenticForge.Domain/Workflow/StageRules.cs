using System;
using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Workflow;

/// <summary>Stage transitions: what an agent's result, a retry, a launch, a start and a resume decide (DR-001 to DR-009).</summary>
public static class StageRules
{
    /// <summary>handle_agent (orchestrate.py:657-694) and its fresh-result check (653-655, 661-664).</summary>
    public static Transition AfterRun(AgentRun run)
    {
        // DR-001: a run that did not end `success` blocks the stage (orchestrate.py:658-660).
        if (!string.Equals(run.Conclusion, "success", StringComparison.Ordinal))
        {
            return Transition.Block(Reason.RunEnded);
        }

        // DR-002: no trusted result, or one older than the run (string comparison of ISO timestamps, 655).
        if (run.Latest is null || string.CompareOrdinal(run.Latest.CreatedAt, run.RunStartedAt) < 0)
        {
            return Transition.Block(Reason.NoResult);
        }

        var status = run.Latest.Status;

        // DR-003: the (stage, status) pair decides (orchestrate.py:667-694).
        return (run.Stage, status) switch
        {
            (Stage.Ba, AgentStatus.Complete) =>
                Transition.Send(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning)),

            (Stage.Planner, AgentStatus.ReadyForReview) when !run.PlanPrExists => Transition.Block(Reason.NoPullRequest),
            (Stage.Planner, AgentStatus.ReadyForReview) =>
                Transition.Hold(StateEffect.Set(StateLabel.SpecReview), removeReadyForDev: true),

            (Stage.Coder, AgentStatus.ReadyForReview) => new Transition
            {
                Outcome = Outcome.Review,
                Thread = ResultThread.PlanPullRequest,
            },

            (Stage.Reviewer, AgentStatus.Pass) => Transition.Hold(StateEffect.Set(StateLabel.NeedsReview)),

            (Stage.Reviewer, AgentStatus.ChangesRequested) =>
                Transition.Send(Stage.Planner, ResultThread.PlanPullRequest, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true),

            (Stage.Ba or Stage.Planner, AgentStatus.NeedsClarification) => new Transition
            {
                Outcome = Outcome.Hold,
                State = StateEffect.Set(StateLabel.NeedsClarification),
                PostClarificationQuestions = true,
            },

            (_, AgentStatus.Blocked) => Transition.Block(Reason.AgentBlocked),

            _ => Transition.Block(Reason.UnknownStatus),
        };
    }

    /// <summary>
    /// Facts for <see cref="Retry"/>: the state labels on the issue, the newest trusted result of any stage, whether the
    /// plan PR exists and whether `ready-for-dev` is on the issue.
    /// </summary>
    public sealed record RetryFacts(
        IReadOnlySet<StateLabel> PresentStateLabels,
        TrustedResult? Newest,
        bool PlanPrExists,
        bool ReadyForDevPresent);

    /// <summary>retry (orchestrate.py:597-622). The `retry` label is consumed by the caller first (see <see cref="HumanEventGate"/>).</summary>
    public static Transition Retry(RetryFacts facts)
    {
        if (!facts.PresentStateLabels.Contains(StateLabel.Blocked))
        {
            return Transition.Ignore(Reason.NotBlocked);
        }

        if (facts.Newest is null)
        {
            return Launch(Stage.Ba, facts.PlanPrExists, facts.ReadyForDevPresent);
        }

        var newest = facts.Newest;
        if (newest.Status == AgentStatus.Blocked)
        {
            return Launch(newest.Stage, facts.PlanPrExists, facts.ReadyForDevPresent);
        }

        // The next-stage table (orchestrate.py:611-612).
        var next = (newest.Stage, newest.Status) switch
        {
            (Stage.Ba, AgentStatus.Complete) => (Stage?)Stage.Planner,
            (Stage.Planner, AgentStatus.ReadyForReview) => Stage.Coder,
            (Stage.Coder, AgentStatus.ReadyForReview) => Stage.Reviewer,
            (Stage.Reviewer, AgentStatus.ChangesRequested) => Stage.Planner,
            _ => null,
        };
        if (next is not null)
        {
            return Launch(next.Value, facts.PlanPrExists, facts.ReadyForDevPresent);
        }

        if (newest.Stage == Stage.Reviewer && newest.Status == AgentStatus.Pass)
        {
            return Transition.Hold(StateEffect.Set(StateLabel.NeedsReview));
        }

        // Any agent (orchestrate.py:619-620). Unlike handle_agent, no question comment is posted (Q-8).
        if (newest.Status == AgentStatus.NeedsClarification)
        {
            return Transition.Hold(StateEffect.Set(StateLabel.NeedsClarification));
        }

        return Transition.Block(Reason.NoStageToContinue);
    }

    /// <summary>launch (orchestrate.py:570-595): runs one stage again with the arguments it has at this point.</summary>
    public static Transition Launch(Stage stage, bool planPrExists, bool readyForDevPresent) => stage switch
    {
        Stage.Ba => Transition.Send(Stage.Ba, ResultThread.Issue, StateEffect.Clear),

        // A new plan needs a new approval: `ready-for-dev` is removed first (orchestrate.py:577).
        Stage.Planner => Transition.Send(
            Stage.Planner,
            planPrExists ? ResultThread.PlanPullRequest : ResultThread.Issue,
            StateEffect.Set(StateLabel.Planning),
            removeReadyForDev: true),

        // The Coder runs only for an approved plan: `ready-for-dev` must still be on the issue (orchestrate.py:584-587).
        Stage.Coder when !planPrExists || !readyForDevPresent => Transition.Hold(StateEffect.Set(StateLabel.SpecReview)),
        Stage.Coder => Transition.Send(Stage.Coder, ResultThread.PlanPullRequest, StateEffect.Clear),

        _ when !planPrExists => Transition.Block(Reason.NoPlanPullRequestForReview),
        _ => new Transition { Outcome = Outcome.Review, Thread = ResultThread.PlanPullRequest, State = StateEffect.Clear },
    };

    /// <summary>
    /// Facts for <see cref="StartRequest"/>: whether `forge` is on the issue and which state labels are present.
    /// </summary>
    public static Transition StartRequest(bool forgePresent, IReadOnlySet<StateLabel> presentStateLabels)
    {
        if (!forgePresent)
        {
            return Transition.Ignore(Reason.ForgeLabelGone);
        }

        if (presentStateLabels.Any(StateLabels.InProgressAtStart.Contains))
        {
            return Transition.Ignore(Reason.InProgress);
        }

        return new Transition
        {
            Outcome = Outcome.Dispatch,
            Dispatch = Stage.Ba,
            Thread = ResultThread.Issue,
            State = StateEffect.Clear,
            EnsureLabels = true,
        };
    }

    /// <summary>
    /// resume_after_clarification (orchestrate.py:537-554). The Planner is resumed when its trusted result is newer
    /// than BA's, else BA. Only a Planner resume sets `planning`; a BA resume removes `needs-clarification`.
    /// </summary>
    public static Transition Resume(bool needsClarificationPresent, TrustedResult? ba, TrustedResult? planner, bool planPrExists)
    {
        if (!needsClarificationPresent)
        {
            return Transition.Ignore(Reason.NotWaitingForClarification);
        }

        var resumePlanner = planner is not null && (ba is null || string.CompareOrdinal(planner.CreatedAt, ba.CreatedAt) > 0);
        return resumePlanner
            ? Transition.Send(
                Stage.Planner,
                planPrExists ? ResultThread.PlanPullRequest : ResultThread.Issue,
                StateEffect.Set(StateLabel.Planning))
            : Transition.Send(Stage.Ba, ResultThread.Issue, StateEffect.Remove(StateLabel.NeedsClarification));
    }
}
