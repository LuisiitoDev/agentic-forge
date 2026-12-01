using System;
using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Workflow;

/// <summary>Stage transitions: what an agent's result, a retry, a launch, a start and a resume decide (DR-001 to DR-009).</summary>
public static class StageRules
{
    /// <summary>
    /// What a finished run decides (DR-003, orchestrate.py:667-694). The table is read in order and the first matching row
    /// decides; a status with no row blocks the request. Adding a transition means adding a row, not changing a branch.
    /// </summary>
    private static readonly RunRule[] RunRules =
    [
        new RunRule(Stage.Ba, AgentStatus.Complete, _ => Transition.Send(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning))),

        // A plan needs its PR before it can wait for approval (DR-003).
        new RunRule(Stage.Planner, AgentStatus.ReadyForReview, run => run.PlanPrExists
            ? Transition.Hold(StateEffect.Set(StateLabel.SpecReview), removeReadyForDev: true)
            : Transition.Block(Reason.NoPullRequest)),

        new RunRule(Stage.Coder, AgentStatus.ReadyForReview, _ => new Transition
        {
            Outcome = Outcome.Review,
            Thread = ResultThread.PlanPullRequest,
        }),

        new RunRule(Stage.Reviewer, AgentStatus.Pass, _ => Transition.Hold(StateEffect.Set(StateLabel.NeedsReview))),

        new RunRule(Stage.Reviewer, AgentStatus.ChangesRequested, _ =>
            Transition.Send(Stage.Planner, ResultThread.PlanPullRequest, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true)),

        new RunRule(Stage.Ba, AgentStatus.NeedsClarification, AskClarification),
        new RunRule(Stage.Planner, AgentStatus.NeedsClarification, AskClarification),

        // Any stage that reports itself blocked.
        new RunRule(null, AgentStatus.Blocked, _ => Transition.Block(Reason.AgentBlocked)),
    ];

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
        var row = RunRules.FirstOrDefault(rule => rule.Matches(run.Stage, status));
        return row?.Decide(run) ?? Transition.Block(Reason.UnknownStatus);
    }

    /// <summary>A clarification question holds the request and posts the questions (DR-003).</summary>
    private static Transition AskClarification(AgentRun run) => new()
    {
        Outcome = Outcome.Hold,
        State = StateEffect.Set(StateLabel.NeedsClarification),
        PostClarificationQuestions = true,
    };

    /// <summary>retry (orchestrate.py:597-622). The `retry` label is consumed by the caller first (see <see cref="HumanEventGate"/>).</summary>
    public static Transition Retry(RetryFacts facts) =>
        facts.PresentStateLabels.Contains(StateLabel.Blocked)
            ? RetryFrom(facts)
            : Transition.Ignore(Reason.NotBlocked);

    /// <summary>Continues from the newest trusted result: none, a blocked one, or the next stage of the table.</summary>
    private static Transition RetryFrom(RetryFacts facts) => facts.Newest switch
    {
        null => Launch(Stage.Ba, facts.PlanPrExists, facts.ReadyForDevPresent),
        { Status: AgentStatus.Blocked } blocked => Launch(blocked.Stage, facts.PlanPrExists, facts.ReadyForDevPresent),
        var newest => ContinueFrom(newest, facts),
    };

    /// <summary>
    /// The next stage (orchestrate.py:611-612); otherwise the Reviewer's pass or a clarification question holds the request
    /// (orchestrate.py:619-620). Unlike handle_agent, no question comment is posted (Q-8).
    /// </summary>
    private static Transition ContinueFrom(TrustedResult newest, RetryFacts facts) =>
        (NextStage(newest), newest.Stage, newest.Status) switch
        {
            ({ } next, _, _) => Launch(next, facts.PlanPrExists, facts.ReadyForDevPresent),
            (_, Stage.Reviewer, AgentStatus.Pass) => Transition.Hold(StateEffect.Set(StateLabel.NeedsReview)),
            (_, _, AgentStatus.NeedsClarification) => Transition.Hold(StateEffect.Set(StateLabel.NeedsClarification)),
            _ => Transition.Block(Reason.NoStageToContinue),
        };

    /// <summary>The next-stage table (orchestrate.py:611-612).</summary>
    private static Stage? NextStage(TrustedResult newest) => (newest.Stage, newest.Status) switch
    {
        (Stage.Ba, AgentStatus.Complete) => (Stage?)Stage.Planner,
        (Stage.Planner, AgentStatus.ReadyForReview) => Stage.Coder,
        (Stage.Coder, AgentStatus.ReadyForReview) => Stage.Reviewer,
        (Stage.Reviewer, AgentStatus.ChangesRequested) => Stage.Planner,
        _ => null,
    };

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
