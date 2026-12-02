using System.Collections.Generic;
using AgenticForge.Domain.Intake;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>
/// The intake decision against the corpus of test_intake.py (Decide) and test_char_intake.py (B-INTK-005, 016, 017, 018):
/// equal inputs, equal one-line outputs, including the reason texts and the payload JSON.
/// </summary>
public class IntakeRulesTests
{
    private static string Kind(string line) => line.Split(' ', 2)[0];

    private static (string, string) Kv(string k, string v) => (k, v);

    // ---- test_labels

    [Theory]
    [InlineData("forge", "")]
    [InlineData("ready-for-dev", "")]
    [InlineData("retry", "forge\nblocked")]
    public void Handled_labels_dispatch(string label, string labels) =>
        Assert.Equal("dispatch", Kind(IntakeCase.Dec(Kv("LABEL", label), Kv("ISSUE_LABELS", labels))));

    [Fact]
    public void Retry_without_forge_is_ignored() =>
        Assert.Equal("ignore label is not on a request", IntakeCase.Dec(Kv("LABEL", "retry"), Kv("ISSUE_LABELS", "blocked")));

    [Theory]
    [InlineData("bug")]
    [InlineData("forge:claude")]
    [InlineData("not-forge")]
    [InlineData("forge ")]
    [InlineData("Forge")]
    [InlineData("")]
    public void Other_labels_are_ignored(string label) =>
        Assert.Equal("ignore label not handled", IntakeCase.Dec(Kv("LABEL", label)));

    // ---- test_events

    [Theory]
    [InlineData("issues", "opened")]
    [InlineData("issues", "unlabeled")]
    [InlineData("issue_comment", "edited")]
    [InlineData("push", "labeled")]
    [InlineData("", "labeled")]
    [InlineData("issue_comment", "created")]
    public void Other_events_are_ignored(string eventName, string action) =>
        Assert.Equal(
            "ignore event not handled",
            IntakeCase.Dec(Kv("EVENT_NAME", eventName), Kv("ACTION", action), Kv("ISSUE_LABELS", "forge")));

    // ---- test_clarified

    [Fact]
    public void Clarified_on_a_request_dispatches_with_its_label()
    {
        var r = IntakeCase.Dec(Kv("LABEL", "clarified"), Kv("ISSUE_LABELS", "bug\nforge\nneeds-clarification"));
        Assert.Equal("dispatch", Kind(r));
        Assert.Equal("clarified", IntakeCase.Payload(r)["label"]!.GetValue<string>());
    }

    [Theory]
    [InlineData("bug")]
    [InlineData("forge:claude")]
    [InlineData("not-forge")]
    public void Clarified_needs_the_forge_label_whole(string labels) =>
        Assert.Equal("ignore label is not on a request", IntakeCase.Dec(Kv("LABEL", "clarified"), Kv("ISSUE_LABELS", labels)));

    [Fact]
    public void Pull_requests_are_ignored()
    {
        Assert.Equal("ignore pull request", IntakeCase.Dec(Kv("LABEL", "clarified"), Kv("ISSUE_LABELS", "forge"), Kv("IS_PR", "true")));
        Assert.Equal("ignore pull request", IntakeCase.Dec(Kv("IS_PR", "true")));
    }

    // ---- test_bots, B-INTK-018

    [Theory]
    [InlineData("alice", "Bot", "my-forge[bot]")]
    [InlineData("someone[bot]", "User", "my-forge[bot]")]
    [InlineData("MY-FORGE[bot]", "User", "my-forge[bot]")]
    [InlineData("forgebot", "User", "forgebot")]
    [InlineData("x[bot]", "User", "my-forge[bot]")]
    public void Bots_are_ignored(string sender, string senderType, string botLogin) =>
        Assert.Equal(
            "ignore sender is a bot",
            IntakeCase.Dec(Kv("SENDER", sender), Kv("SENDER_TYPE", senderType), Kv("BOT_LOGIN", botLogin)));

    [Fact]
    public void A_bracket_elsewhere_is_a_malformed_sender() =>
        Assert.Equal("ignore malformed sender", IntakeCase.Dec(Kv("SENDER", "a[b]"), Kv("SENDER_TYPE", "User")));

    // ---- test_no_allowlist_here

    [Theory]
    [InlineData("other/repo")]
    [InlineData("ME/APP")]
    public void Any_well_formed_repository_is_forwarded(string repo) =>
        Assert.Equal("dispatch", Kind(IntakeCase.Dec(Kv("REPO", repo))));

    [Theory]
    [InlineData("app")]
    [InlineData("me/app/extra")]
    [InlineData("me/a pp")]
    [InlineData("/app")]
    [InlineData("me/")]
    [InlineData("me/app;x")]
    [InlineData("me/app\n")]
    public void Malformed_repositories_are_ignored(string repo) =>
        Assert.Equal("ignore malformed target", IntakeCase.Dec(Kv("REPO", repo)));

    // ---- test_malformed_values

    [Theory]
    [InlineData("abc")]
    [InlineData("0")]
    [InlineData("007")]
    [InlineData("-1")]
    [InlineData("")]
    [InlineData("1 2")]
    [InlineData("7.5")]
    [InlineData("7\n")]
    [InlineData("99999999999999999999")]
    public void Malformed_issue_numbers_are_ignored(string issue) =>
        Assert.Equal("ignore malformed issue number", IntakeCase.Dec(Kv("ISSUE", issue)));

    [Theory]
    [InlineData("a b")]
    [InlineData("a\"b")]
    [InlineData("x$(touch /tmp/x)")]
    [InlineData("x`touch /tmp/x`")]
    [InlineData("a\nb")]
    [InlineData("a;b")]
    [InlineData("")]
    [InlineData("alice\n")]
    public void Malformed_senders_are_ignored_without_echo(string sender)
    {
        var line = IntakeCase.Dec(Kv("SENDER", sender));
        Assert.Equal("ignore malformed sender", line);
        foreach (var leak in new[] { "$(", "`", "touch", "a b" })
        {
            Assert.DoesNotContain(leak, line);
        }
    }

    // ---- test_payload

    [Fact]
    public void The_payload_has_the_contract_shape()
    {
        var r = IntakeCase.Dec(Kv("LABEL", "forge"), Kv("DELIVERY", "run-9-2"));
        Assert.Equal(
            "dispatch {\"event\":\"issues\",\"action\":\"labeled\",\"target\":\"me/app\",\"issue\":7," +
            "\"sender\":\"alice\",\"delivery\":\"run-9-2\",\"label\":\"forge\"}",
            r);

        r = IntakeCase.Dec(Kv("LABEL", "clarified"), Kv("ISSUE_LABELS", "forge"), Kv("SENDER", "bob"), Kv("REPO", "Me/App"));
        Assert.Equal(
            "dispatch {\"event\":\"issues\",\"action\":\"labeled\",\"target\":\"Me/App\",\"issue\":7," +
            "\"sender\":\"bob\",\"delivery\":\"run-1-1\",\"label\":\"clarified\"}",
            r);
    }

    [Fact]
    public void The_issue_is_a_number_in_the_payload() =>
        Assert.Equal(7L, IntakeCase.Payload(IntakeCase.Dec())["issue"]!.GetValue<long>());

    // ---- test_ignore_is_one_line_and_deterministic

    [Fact]
    public void Ignores_are_one_line_and_deterministic()
    {
        var cases = new[]
        {
            new[] { Kv("ACTION", "opened") }, new[] { Kv("SENDER_TYPE", "Bot") }, new[] { Kv("ISSUE", "x") },
            new[] { Kv("SENDER", "a\nb") },
        };
        foreach (var kw in cases)
        {
            var line = IntakeCase.Dec(kw);
            Assert.StartsWith("ignore ", line);
            Assert.DoesNotContain("\n", line);
        }

        Assert.Equal(IntakeCase.Dec(), IntakeCase.Dec());
    }

    // ---- test_char_intake: B-INTK-005, 016, 017

    [Fact]
    public void B_INTK_005_empty_sender_with_no_bot_login_is_a_malformed_sender() =>
        Assert.Equal("ignore malformed sender", IntakeCase.Dec(Kv("SENDER", ""), Kv("BOT_LOGIN", "")));

    [Fact]
    public void B_INTK_016_the_first_failing_check_gives_the_reason()
    {
        Assert.Equal("ignore sender is a bot", IntakeCase.Dec(Kv("SENDER", "bad sender[bot]"), Kv("SENDER_TYPE", "Bot")));
        Assert.Equal("ignore pull request", IntakeCase.Dec(Kv("IS_PR", "true"), Kv("LABEL", "bogus")));
        Assert.Equal("ignore malformed target", IntakeCase.Dec(Kv("REPO", "not a repo"), Kv("SENDER", "bad sender")));
        Assert.Equal("ignore malformed sender", IntakeCase.Dec(Kv("SENDER", "bad sender"), Kv("ISSUE", "0")));
        Assert.Equal("ignore malformed issue number", IntakeCase.Dec(Kv("ISSUE", "0"), Kv("LABEL", "bogus")));
    }

    [Fact]
    public void B_INTK_017_missing_keys_read_as_empty_and_never_throw()
    {
        Assert.Equal("ignore event not handled", IntakeCase.Line(new Dictionary<string, string>()));
        Assert.Equal(
            "ignore malformed target",
            IntakeCase.Line(new Dictionary<string, string> { ["EVENT_NAME"] = "issues", ["ACTION"] = "labeled" }));
    }

    // ---- beyond the corpus: the pure function never throws

    [Fact]
    public void Null_fields_do_not_throw()
    {
        var input = new IntakeInput(null!, null!, null!, null!, null!, null!, false, null!, null!, null!, null!);
        Assert.Equal(IntakeIgnoreReason.EventNotHandled, IntakeRules.Decide(input).Reason);
        Assert.Equal(IntakeIgnoreReason.EventNotHandled, IntakeRules.Decide(null!).Reason);
    }

    [Fact]
    public void The_largest_issue_number_that_fits_is_dispatched()
    {
        var d = IntakeRules.Decide(new IntakeInput(
            "issues", "labeled", "me/app", "alice", "User", "9223372036854775807", false, "forge", [], "", "d"));
        Assert.Equal(long.MaxValue, d.Payload!.Issue);
    }
}
