using System.Collections.Generic;
using AgenticForge.Domain.Approval;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.Domain.Tests;

/// <summary>
/// Stage transitions and state labels (DR-001 to DR-012). Each row's comment gives the Python outcome at 470a3f9 and the
/// baseline row it reproduces. Expected transitions are written out field by field.
/// </summary>
public class WorkflowRulesTests
{
    private const string RunStarted = "2026-12-01T09:00:00Z";
    private const string Fresh = "2026-12-01T09:30:00Z";
    private const string Stale = "2026-12-01T08:00:00Z";

    private static readonly string[] ExpectedLabelNames =
        ["needs-clarification", "planning", "spec-review", "needs-review", "blocked"];

    private static AgentRun Run(Stage stage, AgentStatus status, bool planPr = true, string conclusion = "success") =>
        new(conclusion, stage, new TrustedResult(stage, Fresh, status), RunStarted, planPr);

    private static Transition Dispatch(Stage stage, ResultThread thread, StateEffect state, bool removeReadyForDev = false) => new()
    {
        Outcome = Outcome.Dispatch,
        Dispatch = stage,
        Thread = thread,
        State = state,
        RemoveReadyForDev = removeReadyForDev,
    };

    private static Transition Hold(StateEffect state, bool removeReadyForDev = false) => new()
    {
        Outcome = Outcome.Hold,
        State = state,
        RemoveReadyForDev = removeReadyForDev,
    };

    private static Transition Blocked(Reason reason) => new()
    {
        Outcome = Outcome.Blocked,
        Reason = reason,
        State = StateEffect.Set(StateLabel.Blocked),
    };

    private static Transition Ignored(Reason reason) => new() { Outcome = Outcome.Ignored, Reason = reason };

    private static Transition Review() => new() { Outcome = Outcome.Review, Thread = ResultThread.PlanPullRequest };

    private static Transition Questions() => new()
    {
        Outcome = Outcome.Hold,
        State = StateEffect.Set(StateLabel.NeedsClarification),
        PostClarificationQuestions = true,
    };

    // ---- DR-001 and DR-003: handle_agent (orchestrate.py:657-694)

    public static TheoryData<AgentRun, Transition> AfterRunRows()
    {
        var d = new TheoryData<AgentRun, Transition>();

        // DR-001: conclusion not success (orchestrate.py:658-660; B-ORCH-112)
        d.Add(Run(Stage.Ba, AgentStatus.Complete, conclusion: "failure"), Blocked(Reason.RunEnded));
        d.Add(Run(Stage.Ba, AgentStatus.Complete, conclusion: "cancelled"), Blocked(Reason.RunEnded));

        // DR-002: stale or missing result (orchestrate.py:661-664; B-ORCH-113)
        d.Add(new AgentRun("success", Stage.Ba, new TrustedResult(Stage.Ba, Stale, AgentStatus.Complete), RunStarted, true), Blocked(Reason.NoResult));
        d.Add(new AgentRun("success", Stage.Ba, null, RunStarted, true), Blocked(Reason.NoResult));

        // DR-003 (orchestrate.py:669-671; B-ORCH-114)
        d.Add(Run(Stage.Ba, AgentStatus.Complete), Dispatch(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning)));

        // orchestrate.py:673-676; B-ORCH-115
        d.Add(Run(Stage.Planner, AgentStatus.ReadyForReview, planPr: false), Blocked(Reason.NoPullRequest));

        // orchestrate.py:677-678; B-ORCH-116. Removes ready-for-dev: a new plan needs a new approval (DR-006)
        d.Add(Run(Stage.Planner, AgentStatus.ReadyForReview), Hold(StateEffect.Set(StateLabel.SpecReview), removeReadyForDev: true));

        // orchestrate.py:679-680; B-ORCH-117
        d.Add(Run(Stage.Coder, AgentStatus.ReadyForReview), Review());

        // orchestrate.py:681-682; B-ORCH-118
        d.Add(Run(Stage.Reviewer, AgentStatus.Pass), Hold(StateEffect.Set(StateLabel.NeedsReview)));

        // orchestrate.py:683-687; B-ORCH-119. Replan on the plan PR; ready-for-dev removed (DR-006)
        d.Add(Run(Stage.Reviewer, AgentStatus.ChangesRequested), Dispatch(Stage.Planner, ResultThread.PlanPullRequest, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true));

        // orchestrate.py:688-690; B-ORCH-120 (questions posted)
        d.Add(Run(Stage.Ba, AgentStatus.NeedsClarification), Questions());
        d.Add(Run(Stage.Planner, AgentStatus.NeedsClarification), Questions());

        // orchestrate.py:691-692; B-ORCH-121
        d.Add(Run(Stage.Coder, AgentStatus.Blocked), Blocked(Reason.AgentBlocked));

        // orchestrate.py:693-694; B-ORCH-122: coder/needs-clarification is not a stage pair
        d.Add(Run(Stage.Coder, AgentStatus.NeedsClarification), Blocked(Reason.UnknownStatus));
        d.Add(Run(Stage.Reviewer, AgentStatus.Complete), Blocked(Reason.UnknownStatus));

        // orchestrate.py:667-694; B-ORCH-122: an unparsed or misspelt status is unknown (the Python compares exactly)
        d.Add(Run(Stage.Ba, AgentStatus.Unknown), Blocked(Reason.UnknownStatus));

        return d;
    }

    [Theory]
    [MemberData(nameof(AfterRunRows))]
    public void AfterRunRoutesTheStageAndStatusLikeHandleAgent(AgentRun run, Transition expected) =>
        Assert.Equal(expected, StageRules.AfterRun(run));

    // ---- DR-004: retry (orchestrate.py:597-622)

    private static StageRules.RetryFacts Retry(
        TrustedResult? newest,
        bool blocked = true,
        bool planPr = true,
        bool readyForDev = true) =>
        new(blocked ? new HashSet<StateLabel> { StateLabel.Blocked } : new HashSet<StateLabel>(), newest, planPr, readyForDev);

    public static TheoryData<StageRules.RetryFacts, Transition> RetryRows()
    {
        var d = new TheoryData<StageRules.RetryFacts, Transition>();

        // orchestrate.py:601-603; B-ORCH-096
        d.Add(Retry(new TrustedResult(Stage.Ba, Fresh, AgentStatus.Complete), blocked: false), Ignored(Reason.NotBlocked));

        // orchestrate.py:604-607; B-ORCH-097 (no trusted result: BA again)
        d.Add(Retry(null), Dispatch(Stage.Ba, ResultThread.Issue, StateEffect.Clear));

        // orchestrate.py:613-614; B-ORCH-098 (a blocked newest result relaunches its own stage)
        d.Add(Retry(new TrustedResult(Stage.Ba, Fresh, AgentStatus.Blocked)), Dispatch(Stage.Ba, ResultThread.Issue, StateEffect.Clear));

        // orchestrate.py:611, 615-616, 576-582; B-ORCH-099 ba/complete -> planner (no PR: issue thread, ready-for-dev removed)
        d.Add(
            Retry(new TrustedResult(Stage.Ba, Fresh, AgentStatus.Complete), planPr: false),
            Dispatch(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true));

        // orchestrate.py:611, 615-616, 583-589; B-ORCH-099 planner/ready-for-review -> coder (approved and ready-for-dev present)
        d.Add(
            Retry(new TrustedResult(Stage.Planner, Fresh, AgentStatus.ReadyForReview)),
            Dispatch(Stage.Coder, ResultThread.PlanPullRequest, StateEffect.Clear));

        // orchestrate.py:585-587; B-ORCH-105 (coder not approved: stays for approval, no dispatch)
        d.Add(
            Retry(new TrustedResult(Stage.Planner, Fresh, AgentStatus.ReadyForReview), readyForDev: false),
            Hold(StateEffect.Set(StateLabel.SpecReview)));

        // orchestrate.py:611, 615-616, 594-595; B-ORCH-099 coder/ready-for-review -> reviewer; review gate runs
        d.Add(
            Retry(new TrustedResult(Stage.Coder, Fresh, AgentStatus.ReadyForReview)),
            new Transition { Outcome = Outcome.Review, Thread = ResultThread.PlanPullRequest, State = StateEffect.Clear });

        // orchestrate.py:591-593; B-ORCH-107 (reviewer launch with no plan PR)
        d.Add(
            Retry(new TrustedResult(Stage.Coder, Fresh, AgentStatus.ReadyForReview), planPr: false),
            Blocked(Reason.NoPlanPullRequestForReview));

        // orchestrate.py:611, 615-616, 576-582; B-ORCH-099 reviewer/changes-requested -> planner on the plan PR
        d.Add(
            Retry(new TrustedResult(Stage.Reviewer, Fresh, AgentStatus.ChangesRequested)),
            Dispatch(Stage.Planner, ResultThread.PlanPullRequest, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true));

        // orchestrate.py:617-618; B-ORCH-100
        d.Add(Retry(new TrustedResult(Stage.Reviewer, Fresh, AgentStatus.Pass)), Hold(StateEffect.Set(StateLabel.NeedsReview)));

        // orchestrate.py:619-620; B-ORCH-101 (any agent; no question comment, unlike handle_agent)
        d.Add(Retry(new TrustedResult(Stage.Coder, Fresh, AgentStatus.NeedsClarification)), Hold(StateEffect.Set(StateLabel.NeedsClarification)));

        // orchestrate.py:621-622; B-ORCH-102 (coder/complete has no next stage)
        d.Add(Retry(new TrustedResult(Stage.Coder, Fresh, AgentStatus.Complete)), Blocked(Reason.NoStageToContinue));

        return d;
    }

    [Theory]
    [MemberData(nameof(RetryRows))]
    public void RetryContinuesFromTheNewestTrustedResult(StageRules.RetryFacts facts, Transition expected) =>
        Assert.Equal(expected, StageRules.Retry(facts));

    // ---- DR-005: launch (orchestrate.py:570-595)

    public static TheoryData<Stage, bool, bool, Transition> LaunchRows()
    {
        var d = new TheoryData<Stage, bool, bool, Transition>();

        // orchestrate.py:572-575; B-ORCH-103
        d.Add(Stage.Ba, true, true, Dispatch(Stage.Ba, ResultThread.Issue, StateEffect.Clear));

        // orchestrate.py:576-578, 582; B-ORCH-104 (no PR: issue thread)
        d.Add(Stage.Planner, false, false, Dispatch(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true));

        // orchestrate.py:580; B-ORCH-104 (PR exists: plan PR thread)
        d.Add(Stage.Planner, true, true, Dispatch(Stage.Planner, ResultThread.PlanPullRequest, StateEffect.Set(StateLabel.Planning), removeReadyForDev: true));

        // orchestrate.py:588-589; B-ORCH-106
        d.Add(Stage.Coder, true, true, Dispatch(Stage.Coder, ResultThread.PlanPullRequest, StateEffect.Clear));

        // orchestrate.py:585-587; B-ORCH-105 (ready-for-dev absent)
        d.Add(Stage.Coder, true, false, Hold(StateEffect.Set(StateLabel.SpecReview)));

        // orchestrate.py:591-593; B-ORCH-107 (no PR)
        d.Add(Stage.Reviewer, false, true, Blocked(Reason.NoPlanPullRequestForReview));

        // orchestrate.py:594-595; B-ORCH-108 (PR exists: review gate)
        d.Add(Stage.Reviewer, true, true, new Transition { Outcome = Outcome.Review, Thread = ResultThread.PlanPullRequest, State = StateEffect.Clear });

        return d;
    }

    [Theory]
    [MemberData(nameof(LaunchRows))]
    public void LaunchRunsTheStageWithTheArgumentsItHasNow(Stage stage, bool planPr, bool readyForDev, Transition expected) =>
        Assert.Equal(expected, StageRules.Launch(stage, planPr, readyForDev));

    // ---- DR-007: human-event gate (orchestrate.py:624-650, 556-567)

    private static readonly WriterFacts Writer = new("bob", "User", "write");

    public static TheoryData<string, string, bool, WriterFacts, HumanRoute, Reason, string?> HumanRows()
    {
        var d = new TheoryData<string, string, bool, WriterFacts, HumanRoute, Reason, string?>();

        // orchestrate.py:625-627; B-ORCH-060 (not a handled label: planning is not a human event)
        d.Add("issues/edited", "forge", true, Writer, HumanRoute.Ignored, Reason.NotAHumanEvent, null);
        d.Add("issues/labeled", "planning", true, Writer, HumanRoute.Ignored, Reason.NotAHumanEvent, null);

        // orchestrate.py:629-631; B-ORCH-061
        d.Add("issues/labeled", "forge", false, Writer, HumanRoute.Ignored, Reason.LabelNotConfirmed, null);

        // orchestrate.py:632-634; B-ORCH-062, B-ORCH-043 (a Bot account is refused)
        d.Add("issues/labeled", "forge", true, new WriterFacts("forge[bot]", "Bot", "write"), HumanRoute.Ignored, Reason.SenderNotAuthorised, null);

        // orchestrate.py:637-640; B-ORCH-063
        d.Add("issues/labeled", "forge", true, Writer, HumanRoute.StartRequest, Reason.None, null);
        d.Add("issues/labeled", "ready-for-dev", true, Writer, HumanRoute.Approve, Reason.None, null);

        // orchestrate.py:641-644; B-ORCH-088 (clarified is consumed first)
        d.Add("issues/labeled", "clarified", true, Writer, HumanRoute.Resume, Reason.None, "clarified");

        // orchestrate.py:645-646; B-ORCH-063 (retry is consumed first)
        d.Add("issues/labeled", "retry", true, Writer, HumanRoute.Retry, Reason.None, "retry");

        return d;
    }

    [Theory]
    [MemberData(nameof(HumanRows))]
    public void HumanEventRoutesOnlyConfirmedWriterLabelEvents(
        string action, string label, bool confirmed, WriterFacts sender, HumanRoute route, Reason reason, string? consumed)
    {
        var decision = HumanEventGate.Evaluate(action, label, confirmed, sender);
        Assert.Equal(route, decision.Route);
        Assert.Equal(reason, decision.Reason);
        Assert.Equal(consumed, decision.ConsumedLabel);
    }

    // ---- DR-008: start request (orchestrate.py:459-467)

    public static TheoryData<bool, IReadOnlySet<StateLabel>, Transition> StartRows()
    {
        var d = new TheoryData<bool, IReadOnlySet<StateLabel>, Transition>();

        // orchestrate.py:460-462; B-ORCH-065
        d.Add(false, new HashSet<StateLabel>(), Ignored(Reason.ForgeLabelGone));

        // orchestrate.py:463-465; B-ORCH-066 (each in-progress label blocks a start)
        d.Add(true, new HashSet<StateLabel> { StateLabel.NeedsClarification }, Ignored(Reason.InProgress));
        d.Add(true, new HashSet<StateLabel> { StateLabel.Planning }, Ignored(Reason.InProgress));
        d.Add(true, new HashSet<StateLabel> { StateLabel.SpecReview }, Ignored(Reason.InProgress));
        d.Add(true, new HashSet<StateLabel> { StateLabel.NeedsReview }, Ignored(Reason.InProgress));

        // orchestrate.py:463-468; B-ORCH-067 (blocked is not in progress: a restart is allowed)
        d.Add(true, new HashSet<StateLabel> { StateLabel.Blocked }, new Transition
        {
            Outcome = Outcome.Dispatch,
            Dispatch = Stage.Ba,
            Thread = ResultThread.Issue,
            State = StateEffect.Clear,
            EnsureLabels = true,
        });

        return d;
    }

    [Theory]
    [MemberData(nameof(StartRows))]
    public void StartRequestOnlyWhenNoRequestIsInProgress(bool forge, IReadOnlySet<StateLabel> present, Transition expected) =>
        Assert.Equal(expected, StageRules.StartRequest(forge, present));

    // ---- DR-009: resume after clarification (orchestrate.py:537-554)

    [Fact]
    public void ResumeIgnoredWhenNotWaitingForClarification() =>
        // orchestrate.py:538-539; B-ORCH-084
        Assert.Equal(Ignored(Reason.NotWaitingForClarification), StageRules.Resume(false, null, null, true));

    [Fact]
    public void ResumePlannerWhenItsResultIsNewerThanBa() =>
        // orchestrate.py:543-552; B-ORCH-085, B-ORCH-086 (plan PR: plan PR thread)
        Assert.Equal(
            Dispatch(Stage.Planner, ResultThread.PlanPullRequest, StateEffect.Set(StateLabel.Planning)),
            StageRules.Resume(
                true,
                new TrustedResult(Stage.Ba, "2026-12-01T09:00:00Z", AgentStatus.Complete),
                new TrustedResult(Stage.Planner, "2026-12-01T10:00:00Z", AgentStatus.Complete),
                planPrExists: true));

    [Fact]
    public void ResumePlannerWhenThereIsNoBaResult() =>
        // orchestrate.py:541-543; B-ORCH-086 (no plan PR: issue thread)
        Assert.Equal(
            Dispatch(Stage.Planner, ResultThread.Issue, StateEffect.Set(StateLabel.Planning)),
            StageRules.Resume(true, null, new TrustedResult(Stage.Planner, Fresh, AgentStatus.Complete), planPrExists: false));

    [Fact]
    public void ResumeBaWhenBaResultIsNotOlderThanThePlanner() =>
        // orchestrate.py:543 (planner not strictly newer); B-ORCH-087 (BA removes needs-clarification only)
        Assert.Equal(
            Dispatch(Stage.Ba, ResultThread.Issue, StateEffect.Remove(StateLabel.NeedsClarification)),
            StageRules.Resume(
                true,
                new TrustedResult(Stage.Ba, "2026-12-01T10:00:00Z", AgentStatus.Complete),
                new TrustedResult(Stage.Planner, "2026-12-01T10:00:00Z", AgentStatus.Complete),
                planPrExists: true));

    [Fact]
    public void ResumeBaWhenThereIsNoPlannerResult() =>
        // orchestrate.py:553-554; B-ORCH-087
        Assert.Equal(
            Dispatch(Stage.Ba, ResultThread.Issue, StateEffect.Remove(StateLabel.NeedsClarification)),
            StageRules.Resume(true, new TrustedResult(Stage.Ba, Fresh, AgentStatus.NeedsClarification), null, planPrExists: true));

    // ---- DR-011 and DR-012: state labels (orchestrate.py:53, 296-305, 359-364)

    public static TheoryData<IReadOnlySet<StateLabel>, StateEffect, StateLabel[]> StateRows()
    {
        var d = new TheoryData<IReadOnlySet<StateLabel>, StateEffect, StateLabel[]>();

        // orchestrate.py:296-301; B-ORCH-020 (set on an empty issue)
        d.Add(new HashSet<StateLabel>(), StateEffect.Set(StateLabel.Planning), [StateLabel.Planning]);

        // orchestrate.py:298-301; B-ORCH-020 (two state labels present: set leaves exactly the target)
        d.Add(
            new HashSet<StateLabel> { StateLabel.Planning, StateLabel.SpecReview },
            StateEffect.Set(StateLabel.Blocked),
            [StateLabel.Blocked]);

        // orchestrate.py:303-305; B-ORCH-021
        d.Add(new HashSet<StateLabel> { StateLabel.NeedsReview }, StateEffect.Clear, []);

        // orchestrate.py:545, 553 (remove_label of one state label); B-ORCH-017
        d.Add(
            new HashSet<StateLabel> { StateLabel.NeedsClarification, StateLabel.Blocked },
            StateEffect.Remove(StateLabel.NeedsClarification),
            [StateLabel.Blocked]);

        return d;
    }

    [Theory]
    [MemberData(nameof(StateRows))]
    public void StateLabelsAfterAnEffectAreExactlyTheExpectedSet(IReadOnlySet<StateLabel> present, StateEffect effect, StateLabel[] expected)
    {
        var after = StateLabels.After(present, effect);
        Assert.Equal(new HashSet<StateLabel>(expected), after);
    }

    [Fact]
    public void BlockedSetsTheBlockedLabelAndPostsAReason() =>
        // orchestrate.py:359-364; B-ORCH-039, B-ORCH-012
        Assert.Equal(StateEffect.Set(StateLabel.Blocked), Transition.Block(Reason.RunEnded).State);

    [Fact]
    public void StateLabelNamesMatchTheOrchestrator() =>
        // orchestrate.py:53; B-ORCH-020
        Assert.Equal(
            ExpectedLabelNames,
            new[]
            {
                StateLabels.Name(StateLabel.NeedsClarification),
                StateLabels.Name(StateLabel.Planning),
                StateLabels.Name(StateLabel.SpecReview),
                StateLabels.Name(StateLabel.NeedsReview),
                StateLabels.Name(StateLabel.Blocked),
            });
}
