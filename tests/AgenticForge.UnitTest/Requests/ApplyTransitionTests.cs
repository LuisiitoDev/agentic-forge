using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Application.Requests;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// The fourth use case, the first that writes: a Domain transition performed through recording ports. Parity with what the
/// orchestrator does after a decision (orchestrate.py:288-305, 359-364, 537-622, 657-694, 714-745): the order of the writes,
/// the texts, the signal labels, plus repeat, write failure and run failure cases.
/// </summary>
public class ApplyTransitionTests
{
    private const string Bot = "forge[bot]";
    private const string Marker = "<!-- forge:orchestrator -->\n";
    private const string RunUrl = "https://github.com/o/engine/actions/runs/5";
    private const string Fix = "Fix the cause, then add the label `retry` to continue from the stage that stopped, or remove and add `forge` to start over.";
    private static readonly RequestRef Request = new("o/r", 12);
    private static readonly AgentWait Wait = new(TimeSpan.FromSeconds(20), 9, TimeSpan.FromSeconds(5400));

    private readonly List<string> _log = [];
    private readonly FakeGitHubReader _reader = new();
    private readonly RecordingGitHubWriter _writer;
    private readonly RecordingAgentDispatcher _dispatcher;

    public ApplyTransitionTests()
    {
        _writer = new RecordingGitHubWriter(_reader, _log);
        _dispatcher = new RecordingAgentDispatcher(_log);
    }

    private Task<ApplyOutcome> Apply(Transition transition, ApplyContext? context = null) =>
        new ApplyTransition(_reader, _writer, _dispatcher, Bot).ExecuteAsync(Request, transition, Wait, context, CancellationToken.None);

    private static string Blocked(string reason, bool url = true) =>
        $"{Marker}**Blocked.** {reason}\n\n{(url ? $"See the orchestrator run: {RunUrl}\n\n" : string.Empty)}{Fix}";

    private static ApplyContext Ctx(string? agent = null, string? conclusion = null, string? status = null, IReadOnlyList<string>? files = null) =>
        new(Agent: agent, Conclusion: conclusion, Status: status, Files: files, RunUrl: RunUrl);

    // ---- each transition kind (the order of the effects)

    [Fact]
    public async Task Start_ensures_the_labels_clears_the_state_then_dispatches_the_ba()
    {
        _reader.Labels.UnionWith(["forge"]);

        var outcome = await Apply(StageRules.StartRequest(true, new HashSet<StateLabel>()));

        Assert.Equal(ApplyKind.Dispatched, outcome.Kind);
        Assert.Equal(
            ["ensure:forge", "ensure:ready-for-dev", "ensure:clarified", "ensure:retry", "ensure:needs-clarification", "ensure:planning",
                "ensure:spec-review", "ensure:needs-review", "ensure:blocked", "dispatch:ba"],
            _log);
        Assert.Equal(new AgentDispatch("ba", Request, 12), _dispatcher.Dispatches.Single());
        Assert.Equal(_dispatcher.Outcome, outcome.Run);
    }

    [Fact]
    public async Task Clear_removes_only_the_state_labels_that_are_present()
    {
        _reader.Labels.UnionWith(["forge", "blocked", "retry"]);

        await Apply(StageRules.Launch(Stage.Ba, false, false));

        Assert.Equal(["remove:blocked", "dispatch:ba"], _log);
        Assert.Contains("retry", _reader.Labels);
    }

    [Fact]
    public async Task Ba_complete_sets_planning_then_dispatches_the_planner_on_the_issue()
    {
        var outcome = await Apply(StageRules.AfterRun(RunOf(Stage.Ba, "complete")));

        Assert.Equal(["add:planning", "dispatch:planner"], _log);
        Assert.Equal(new AgentDispatch("planner", Request, 12), _dispatcher.Dispatches.Single());
        Assert.Equal(["planning"], outcome.LabelsAdded);
    }

    [Fact]
    public async Task Set_removes_the_other_state_labels_before_adding_its_own()
    {
        _reader.Labels.UnionWith(["needs-clarification", "blocked"]);

        await Apply(StageRules.AfterRun(RunOf(Stage.Ba, "complete")));

        Assert.Equal(["remove:needs-clarification", "remove:blocked", "add:planning", "dispatch:planner"], _log);
    }

    [Fact]
    public async Task Planner_ready_for_review_removes_ready_for_dev_first_then_sets_spec_review()
    {
        _reader.Labels.UnionWith(["ready-for-dev", "planning"]);

        var outcome = await Apply(StageRules.AfterRun(RunOf(Stage.Planner, "ready-for-review", planPr: true)));

        Assert.Equal(["remove:ready-for-dev", "remove:planning", "add:spec-review"], _log);
        Assert.Equal(ApplyKind.Held, outcome.Kind);
        Assert.Empty(_dispatcher.Dispatches);
        Assert.False(outcome.CommentPosted);
    }

    [Fact]
    public async Task Coder_ready_for_review_leaves_the_review_gate_to_the_caller()
    {
        var outcome = await Apply(StageRules.AfterRun(RunOf(Stage.Coder, "ready-for-review", planPr: true)));

        Assert.Equal(ApplyKind.ReviewPending, outcome.Kind);
        Assert.Empty(_log);
    }

    [Fact]
    public async Task Retry_review_clears_the_state_and_leaves_the_gate_to_the_caller()
    {
        _reader.Labels.UnionWith(["blocked"]);

        var outcome = await Apply(StageRules.Launch(Stage.Reviewer, true, true));

        Assert.Equal(ApplyKind.ReviewPending, outcome.Kind);
        Assert.Equal(["remove:blocked"], _log);
    }

    [Fact]
    public async Task Reviewer_pass_sets_needs_review()
    {
        _reader.Labels.UnionWith(["spec-review"]);

        await Apply(StageRules.AfterRun(RunOf(Stage.Reviewer, "pass", planPr: true)));

        Assert.Equal(["remove:spec-review", "add:needs-review"], _log);
    }

    [Fact]
    public async Task Reviewer_changes_requested_sends_the_planner_to_the_plan_pull_request()
    {
        _reader.PlanPullRequest = new PullRequestInfo(7, "abc");
        _reader.Labels.UnionWith(["ready-for-dev"]);

        await Apply(StageRules.AfterRun(RunOf(Stage.Reviewer, "changes-requested", planPr: true)));

        Assert.Equal(["remove:ready-for-dev", "add:planning", "dispatch:planner"], _log);
        Assert.Equal(new AgentDispatch("planner", Request, 7, 7, "forge/issue-12"), _dispatcher.Dispatches.Single());
    }

    [Fact]
    public async Task Clarification_sets_the_state_then_posts_the_questions()
    {
        var outcome = await Apply(StageRules.AfterRun(RunOf(Stage.Ba, "needs-clarification")));

        Assert.Equal(["add:needs-clarification", "comment"], _log);
        Assert.Equal(
            $"{Marker}**Questions above.** Answer them in a comment, then add the label `clarified` to continue.",
            Assert.Single(_writer.Bodies));
        Assert.True(outcome.CommentPosted);
    }

    [Fact]
    public async Task Retry_that_continues_from_a_question_posts_no_questions()
    {
        _reader.Labels.UnionWith(["blocked"]);
        var facts = new RetryFacts(
            new HashSet<StateLabel> { StateLabel.Blocked },
            new TrustedResult(Stage.Ba, "2026-12-01T09:00:00Z", AgentStatus.NeedsClarification),
            false,
            false);

        await Apply(StageRules.Retry(facts));

        Assert.Equal(["remove:blocked", "add:needs-clarification"], _log);
    }

    [Fact]
    public async Task Resume_of_ba_removes_the_question_label_and_dispatches_without_setting_a_state()
    {
        _reader.Labels.UnionWith(["needs-clarification"]);
        var transition = StageRules.Resume(true, null, null, false);

        await Apply(transition, new ApplyContext(ConsumedLabel: "clarified"));

        Assert.Equal(["remove:needs-clarification", "dispatch:ba"], _log);
    }

    [Fact]
    public async Task Resume_of_the_planner_sets_planning_and_dispatches_it_on_the_plan_pull_request()
    {
        _reader.PlanPullRequest = new PullRequestInfo(7, "abc");
        _reader.Labels.UnionWith(["needs-clarification"]);
        var planner = new TrustedResult(Stage.Planner, "2026-12-01T09:05:00Z", AgentStatus.NeedsClarification);

        await Apply(StageRules.Resume(true, null, planner, true));

        Assert.Equal(["remove:needs-clarification", "add:planning", "dispatch:planner"], _log);
        Assert.Equal(7, _dispatcher.Dispatches.Single().PullRequest);
    }

    // ---- the signal label

    [Theory]
    [InlineData("retry")]
    [InlineData("clarified")]
    public async Task The_signal_label_is_removed_first_even_when_the_event_is_ignored(string label)
    {
        _reader.Labels.UnionWith([label]);

        var outcome = await Apply(Transition.Ignore(Reason.NotBlocked), new ApplyContext(ConsumedLabel: label));

        Assert.Equal(ApplyKind.Ignored, outcome.Kind);
        Assert.Equal(Reason.NotBlocked, outcome.Reason);
        Assert.Equal([$"remove:{label}"], _log);
    }

    [Fact]
    public async Task The_signal_label_goes_before_any_other_write()
    {
        _reader.Labels.UnionWith(["blocked", "retry"]);

        await Apply(StageRules.Launch(Stage.Ba, false, false), new ApplyContext(ConsumedLabel: "retry"));

        Assert.Equal(["remove:retry", "remove:blocked", "dispatch:ba"], _log);
    }

    [Fact]
    public async Task Only_a_signal_label_can_be_consumed()
    {
        await Assert.ThrowsAsync<ArgumentException>(() => Apply(Transition.Ignore(Reason.NotBlocked), new ApplyContext(ConsumedLabel: "forge")));
        Assert.Empty(_log);
    }

    [Fact]
    public async Task An_ignored_transition_writes_nothing()
    {
        var outcome = await Apply(Transition.Ignore(Reason.InProgress));

        Assert.Equal(ApplyKind.Ignored, outcome.Kind);
        Assert.True(outcome.IsSuccess);
        Assert.Empty(_log);
    }

    // ---- the block texts (fail_stage)

    public static TheoryData<Reason, string?, string?, string?, string> Texts() => new()
    {
        { Reason.RunEnded, "coder", "failure", null, "The `coder` run ended with `failure`." },
        { Reason.NoResult, "planner", null, null, "The `planner` run produced no result comment." },
        { Reason.NoPullRequest, "planner", null, null, "The planner reported a plan but no pull request exists for `forge/issue-12`." },
        { Reason.AgentBlocked, "coder", null, null, "The `coder` agent reported that it is blocked. Its result comment explains why." },
        { Reason.UnknownStatus, "ba", null, "weird", "The `ba` agent reported an unknown status `weird`." },
        { Reason.NoStageToContinue, "coder", null, "complete", "The latest result is `coder/complete`, so there is no stage to continue from." },
        { Reason.NoStageToContinue, "coder", null, null, "The latest result is `coder/unknown`, so there is no stage to continue from." },
        { Reason.NoPlanPullRequestForReview, null, null, null, "There is no plan pull request to review." },
        { Reason.FilesUnreadable, null, null, null, "Could not list the files the implementation changed, so it is not reviewed." },
        { Reason.PlanUnreadable, null, null, null, "Could not read the paths of the approved plan, so the implementation is not reviewed." },
    };

    [Theory]
    [MemberData(nameof(Texts))]
    public async Task A_block_sets_blocked_and_posts_the_orchestrators_text(Reason reason, string? agent, string? conclusion, string? status, string text)
    {
        _reader.Labels.UnionWith(["planning"]);

        var outcome = await Apply(Transition.Block(reason), Ctx(agent, conclusion, status));

        Assert.Equal(["remove:planning", "add:blocked", "comment"], _log);
        Assert.Equal(Blocked(text), Assert.Single(_writer.Bodies));
        Assert.Equal(ApplyKind.Blocked, outcome.Kind);
        Assert.Equal(reason, outcome.Reason);
        Assert.False(outcome.IsSuccess);
    }

    [Fact]
    public async Task A_review_block_lists_the_files()
    {
        await Apply(Transition.Block(Reason.OutOfScope), Ctx(files: ["src/a.cs", "docs/b.md"]));

        Assert.Equal(
            Blocked("The implementation changed files outside the paths the approved plan declares (`paths` of the Planner result):\n\n- `src/a.cs`\n- `docs/b.md`"),
            Assert.Single(_writer.Bodies));
    }

    [Fact]
    public async Task A_sensitive_block_lists_at_most_ten_files()
    {
        var files = Enumerable.Range(1, 12).Select(i => $"src/auth/f{i}.cs").ToList();

        await Apply(Transition.Block(Reason.UnapprovedSensitive), Ctx(files: files));

        var body = Assert.Single(_writer.Bodies);
        Assert.Contains("- `src/auth/f10.cs`", body, StringComparison.Ordinal);
        Assert.DoesNotContain("f11.cs", body, StringComparison.Ordinal);
    }

    // ---- untrusted text

    [Fact]
    public async Task Facts_that_do_not_fit_their_shape_never_reach_the_comment()
    {
        var evil = "x`\n@everyone [click](http://evil)";

        await Apply(
            Transition.Block(Reason.OutOfScope),
            new ApplyContext(Agent: evil, Conclusion: evil, Status: evil, Files: ["ok/a.cs", evil, "bad`name"], RunUrl: "http://evil/ x"));

        var body = Assert.Single(_writer.Bodies);
        Assert.DoesNotContain("evil", body, StringComparison.Ordinal);
        Assert.DoesNotContain("@everyone", body, StringComparison.Ordinal);
        Assert.DoesNotContain("bad`name", body, StringComparison.Ordinal);
        Assert.Contains("- `ok/a.cs`", body, StringComparison.Ordinal);
        Assert.DoesNotContain("See the orchestrator run", body, StringComparison.Ordinal);
    }

    // ---- the agent run (ADR-0018)

    [Fact]
    public async Task A_run_that_did_not_start_blocks_the_request()
    {
        _dispatcher.Outcome = new AgentRunOutcome(AgentRunStatus.NotStarted, string.Empty, null, null);

        var outcome = await Apply(StageRules.AfterRun(RunOf(Stage.Ba, "complete")), Ctx());

        Assert.Equal(["add:planning", "dispatch:planner", "remove:planning", "add:blocked", "comment"], _log);
        Assert.Equal(
            Blocked("The `planner` run did not start: no run titled `forge-planner-claude o/r#12` appeared after the dispatch."),
            Assert.Single(_writer.Bodies));
        Assert.Equal(ApplyKind.Blocked, outcome.Kind);
        Assert.Equal(AgentRunStatus.NotStarted, outcome.RunFailure);
        Assert.False(outcome.IsSuccess);
    }

    [Fact]
    public async Task A_run_that_timed_out_blocks_the_request()
    {
        _dispatcher.Outcome = new AgentRunOutcome(AgentRunStatus.TimedOut, string.Empty, null, 5);

        var outcome = await Apply(StageRules.AfterRun(RunOf(Stage.Ba, "complete")), Ctx());

        Assert.Equal(Blocked("The `planner` run did not finish within 5400 seconds."), Assert.Single(_writer.Bodies));
        Assert.Equal(AgentRunStatus.TimedOut, outcome.RunFailure);
        Assert.Contains("blocked", _reader.Labels);
        Assert.DoesNotContain("planning", _reader.Labels);
        Assert.False(outcome.IsSuccess);
    }

    [Fact]
    public async Task A_completed_run_that_failed_is_returned_for_the_next_decision_not_hidden()
    {
        _dispatcher.Outcome = new AgentRunOutcome(AgentRunStatus.Completed, "failure", null, 5);

        var outcome = await Apply(StageRules.AfterRun(RunOf(Stage.Ba, "complete")));

        Assert.Equal(ApplyKind.Dispatched, outcome.Kind);
        Assert.Equal("failure", outcome.Run!.Conclusion);
        Assert.Equal(5, outcome.Run.RunId);
    }

    [Fact]
    public async Task A_thread_without_a_plan_pull_request_blocks_before_dispatching()
    {
        _reader.Labels.UnionWith(["ready-for-dev"]);

        var outcome = await Apply(StageRules.Launch(Stage.Coder, true, true), Ctx("coder"));

        Assert.Equal(ApplyKind.Blocked, outcome.Kind);
        Assert.Equal(Reason.NoPullRequest, outcome.Reason);
        Assert.Empty(_dispatcher.Dispatches);
        Assert.Equal(["add:blocked", "comment"], _log);
        Assert.Contains("No plan pull request exists for `forge/issue-12`.", Assert.Single(_writer.Bodies), StringComparison.Ordinal);
    }

    // ---- repeat (idempotent stages)

    [Fact]
    public async Task A_repeated_block_neither_relabels_nor_comments_again()
    {
        var transition = Transition.Block(Reason.NoResult);
        await Apply(transition, Ctx("coder"));
        _log.Clear();

        var second = await Apply(transition, Ctx("coder"));

        Assert.Empty(_log);
        Assert.False(second.CommentPosted);
        Assert.True(second.CommentAlreadyPresent);
        Assert.Equal(ApplyKind.Blocked, second.Kind);
        Assert.Single(_writer.Bodies);
    }

    [Fact]
    public async Task A_repeated_clarification_posts_the_questions_once()
    {
        var transition = StageRules.AfterRun(RunOf(Stage.Ba, "needs-clarification"));
        await Apply(transition);
        _log.Clear();

        var second = await Apply(transition);

        Assert.Empty(_log);
        Assert.True(second.CommentAlreadyPresent);
        Assert.Equal(ApplyKind.Held, second.Kind);
    }

    [Fact]
    public async Task A_new_round_after_another_comment_posts_the_questions_again()
    {
        var transition = StageRules.AfterRun(RunOf(Stage.Ba, "needs-clarification"));
        await Apply(transition);
        _reader.Comments[12].Add(new IssueComment("someone", "2026-12-01T11:00:00Z", "my answer"));
        _reader.Labels.Remove("needs-clarification");

        await Apply(transition);

        Assert.Equal(2, _writer.Bodies.Count);
    }

    [Fact]
    public async Task A_comment_by_someone_else_with_the_marker_does_not_count_as_the_engines()
    {
        _reader.Comments[12] = [new IssueComment("impostor", "2026-12-01T10:00:00Z", Blocked("The `coder` run produced no result comment.", url: false))];

        var outcome = await Apply(Transition.Block(Reason.NoResult), new ApplyContext(Agent: "coder"));

        Assert.True(outcome.CommentPosted);
    }

    [Fact]
    public async Task A_repeated_dispatch_that_the_labels_show_is_not_sent_twice()
    {
        var transition = StageRules.AfterRun(RunOf(Stage.Ba, "complete"));
        await Apply(transition);
        _log.Clear();

        var second = await Apply(transition);

        Assert.Empty(_log);
        Assert.Single(_dispatcher.Dispatches);
        Assert.Equal(ApplyKind.AlreadyDispatched, second.Kind);
        Assert.True(second.IsSuccess);
        Assert.Null(second.Run);
    }

    [Fact]
    public async Task A_resume_whose_label_is_gone_is_not_dispatched_again()
    {
        var transition = StageRules.Resume(true, null, null, false);
        _reader.Labels.UnionWith(["needs-clarification"]);
        await Apply(transition);

        var second = await Apply(transition);

        Assert.Single(_dispatcher.Dispatches);
        Assert.Equal(ApplyKind.AlreadyDispatched, second.Kind);
    }

    // ---- write failure (fail closed)

    [Fact]
    public async Task A_label_write_that_fails_throws_and_leaves_the_request_blocked_without_dispatching()
    {
        _writer.FailOn = "add:planning";

        await Assert.ThrowsAsync<InvalidOperationException>(() => Apply(StageRules.AfterRun(RunOf(Stage.Ba, "complete"))));
        Assert.Empty(_dispatcher.Dispatches);

        _writer.FailOn = null;
        Assert.Contains("blocked", _reader.Labels);
        Assert.DoesNotContain("planning", _reader.Labels);
    }

    [Fact]
    public async Task A_dispatch_that_fails_throws_and_the_request_is_not_left_in_planning()
    {
        _dispatcher.Throws = true;

        await Assert.ThrowsAsync<InvalidOperationException>(() => Apply(StageRules.AfterRun(RunOf(Stage.Ba, "complete"))));

        Assert.Equal(["blocked"], _reader.Labels.ToList());
        Assert.Empty(_writer.Bodies);
    }

    [Fact]
    public async Task After_a_failed_dispatch_a_repeated_apply_sets_the_state_again_and_dispatches()
    {
        var transition = StageRules.AfterRun(RunOf(Stage.Ba, "complete"));
        _dispatcher.Throws = true;
        await Assert.ThrowsAsync<InvalidOperationException>(() => Apply(transition));
        _dispatcher.Throws = false;

        var second = await Apply(transition);

        Assert.Equal(ApplyKind.Dispatched, second.Kind);
        Assert.Single(_dispatcher.Dispatches);
        Assert.Equal(["planning"], _reader.Labels.ToList());
    }

    [Fact]
    public async Task A_comment_that_fails_throws_and_the_block_stays()
    {
        _writer.FailOn = "comment";

        await Assert.ThrowsAsync<InvalidOperationException>(() => Apply(Transition.Block(Reason.NoResult), Ctx("coder")));

        Assert.Contains("blocked", _reader.Labels);
    }

    [Fact]
    public async Task A_failure_to_mark_blocked_does_not_hide_the_first_failure()
    {
        _writer.FailOn = "add:";

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(() => Apply(StageRules.AfterRun(RunOf(Stage.Ba, "complete"))));

        Assert.Contains("add:planning", ex.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task Cancellation_propagates_without_writing_more()
    {
        using var cts = new CancellationTokenSource();
        await cts.CancelAsync();
        var reader = new CancellingGitHubReader(_reader);

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new ApplyTransition(reader, _writer, _dispatcher, Bot).ExecuteAsync(Request, Transition.Block(Reason.NoResult), Wait, null, cts.Token));
        Assert.Empty(_log);
    }

    private static AgentRun RunOf(Stage stage, string status, bool planPr = false) =>
        new("success", stage, new TrustedResult(stage, "2026-12-01T09:30:00Z", AgentStatuses.Parse(status)), "2026-12-01T09:00:00Z", planPr);
}
