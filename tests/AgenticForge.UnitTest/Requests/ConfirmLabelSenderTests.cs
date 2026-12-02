using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Application.Requests;
using Xunit;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// The third use case: confirming a label event's sender against the issue events. Parity with
/// <c>label_event_confirmed</c> of orchestrate.py:556-567 (ADR-0031).
/// </summary>
public class ConfirmLabelSenderTests
{
    private static readonly RequestRef Request = new("o/r", 12);

    private readonly FakeLabelEventGitHubReader _github = new();
    private readonly FakeIssueEvents _events = new();

    public ConfirmLabelSenderTests()
    {
        _github.Labels.UnionWith(["forge", "ready-for-dev"]);
    }

    private static IssueEvent Labeled(string? actor, string label = "ready-for-dev") => new("labeled", label, actor);

    private static IssueEvent Unlabeled(string? actor, string label = "ready-for-dev") => new("unlabeled", label, actor);

    private Task<LabelSenderOutcome> Run(string label = "ready-for-dev", string sender = "alice") =>
        new ConfirmLabelSender(_github, _events).ExecuteAsync(Request, label, sender, CancellationToken.None);

    [Fact]
    public async Task Matching_actor_is_confirmed()
    {
        _events.Events = [Labeled("alice")];

        var outcome = await Run();

        Assert.True(outcome.IsConfirmed);
        Assert.Null(outcome.Refusal);
    }

    [Theory]
    [InlineData("Alice", "alice")]
    [InlineData("alice", "ALICE")]
    [InlineData("  alice  ", "alice")]
    public async Task Logins_compare_case_insensitively_after_trimming_the_actor(string actor, string sender)
    {
        _events.Events = [Labeled(actor)];

        Assert.True((await Run(sender: sender)).IsConfirmed);
    }

    [Fact]
    public async Task Other_actor_is_refused()
    {
        _events.Events = [Labeled("mallory")];

        var outcome = await Run();

        Assert.False(outcome.IsConfirmed);
        Assert.Equal(LabelSenderRefusal.ActorMismatch, outcome.Refusal);
    }

    [Fact]
    public async Task Only_the_latest_labeled_event_counts()
    {
        _events.Events = [Labeled("alice"), Labeled("mallory")];
        Assert.Equal(LabelSenderRefusal.ActorMismatch, (await Run()).Refusal);

        _events.Events = [Labeled("mallory"), Labeled("alice")];
        Assert.True((await Run()).IsConfirmed);
    }

    [Fact]
    public async Task Label_removed_and_added_again_is_judged_by_the_latest_addition()
    {
        _events.Events = [Labeled("alice"), Unlabeled("alice"), Labeled("mallory")];

        Assert.Equal(LabelSenderRefusal.ActorMismatch, (await Run()).Refusal);
    }

    [Fact]
    public async Task An_unlabeled_event_after_the_addition_does_not_change_the_actor()
    {
        _events.Events = [Labeled("alice"), Unlabeled("mallory")];

        Assert.True((await Run()).IsConfirmed);
    }

    [Fact]
    public async Task Events_of_other_labels_are_ignored()
    {
        _events.Events = [Labeled("alice"), Labeled("mallory", "forge"), new IssueEvent("commented", null, "mallory")];

        Assert.True((await Run()).IsConfirmed);
    }

    [Fact]
    public async Task The_label_name_compares_exactly()
    {
        _github.Labels.Add("Ready-For-Dev");
        _events.Events = [Labeled("alice", "ready-for-dev")];

        Assert.Equal(LabelSenderRefusal.NoMatchingEvent, (await Run(label: "Ready-For-Dev")).Refusal);
    }

    [Fact]
    public async Task No_events_is_refused()
    {
        _events.Events = [];

        Assert.Equal(LabelSenderRefusal.NoMatchingEvent, (await Run()).Refusal);
    }

    [Fact]
    public async Task Unreadable_events_are_refused()
    {
        _events.Events = null;

        var outcome = await Run();

        Assert.False(outcome.IsConfirmed);
        Assert.Equal(LabelSenderRefusal.EventsUnreadable, outcome.Refusal);
    }

    [Fact]
    public async Task A_latest_event_without_actor_is_refused_and_no_earlier_event_is_used()
    {
        _events.Events = [Labeled("alice"), Labeled(null)];

        Assert.Equal(LabelSenderRefusal.ActorMismatch, (await Run()).Refusal);
    }

    [Fact]
    public async Task A_label_no_longer_on_the_issue_is_refused_without_reading_events()
    {
        _github.Labels.Remove("ready-for-dev");
        _events.Events = [Labeled("alice")];

        var outcome = await Run();

        Assert.Equal(LabelSenderRefusal.LabelNotOnIssue, outcome.Refusal);
        Assert.Equal(0, _events.Reads);
    }

    [Fact]
    public async Task An_empty_label_is_refused()
    {
        Assert.Equal(LabelSenderRefusal.LabelNotOnIssue, (await Run(label: string.Empty)).Refusal);
    }

    [Theory]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("alice\nmallory")]
    [InlineData("alice[bot]")]
    [InlineData("al\0ice")]
    [InlineData("alice; rm -rf /")]
    [InlineData("\"alice\"")]
    public async Task Odd_sender_strings_that_are_not_the_actor_are_refused(string sender)
    {
        _events.Events = [Labeled("alice")];

        Assert.False((await Run(sender: sender)).IsConfirmed);
    }

    [Theory]
    [InlineData("alice\nmallory")]
    [InlineData("")]
    [InlineData("\"alice\"")]
    public async Task Odd_actor_strings_never_match_a_plain_sender(string actor)
    {
        _events.Events = [Labeled(actor)];

        Assert.False((await Run()).IsConfirmed);
    }

    [Fact]
    public async Task An_odd_string_confirms_only_against_itself()
    {
        const string odd = "weird-User\"; $(x)";
        _events.Events = [Labeled(odd)];

        Assert.True((await Run(sender: odd.ToUpperInvariant())).IsConfirmed);
    }
}
