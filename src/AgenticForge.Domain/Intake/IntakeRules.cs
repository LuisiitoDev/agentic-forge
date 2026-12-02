using System;
using System.Globalization;
using System.Linq;

namespace AgenticForge.Domain.Intake;

/// <summary>
/// The intake decision (docs/intake-spec.md, ADR-0015), ported from `Intake.Decide` of intake.cs. It is an early filter,
/// never the security boundary: the orchestrator holds the only allowlist (ADR-0032). Pure: it never throws, never
/// echoes an input in a reason, and has no access to issue titles, bodies or comment text.
/// </summary>
public static class IntakeRules
{
    // The labels a person adds to act on a request: start it, approve its plan, say the questions are answered, or
    // continue from the stage that stopped (ADR-0033).
    private static readonly string[] Labels = ["forge", "ready-for-dev", "clarified", "retry"];

    // These count only on an issue labeled `forge`.
    private static readonly string[] OnARequest = ["clarified", "retry"];

    /// <summary>Decides what to do with one issue event. The checks run in a fixed order; the first failure is the reason.</summary>
    public static IntakeDecision Decide(IntakeInput input)
    {
        if (input is null)
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.EventNotHandled);
        }

        var eventName = input.EventName ?? string.Empty;
        var action = input.Action ?? string.Empty;
        var repo = input.Repo ?? string.Empty;
        var sender = input.Sender ?? string.Empty;
        var issueText = input.Issue ?? string.Empty;
        var label = input.Label ?? string.Empty;

        // Labels are the only trigger (ADR-0029): a comment never starts anything.
        if (eventName != "issues" || action != "labeled")
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.EventNotHandled);
        }

        // Loop prevention: nothing the engine's own bot does may start a stage.
        var lowerSender = sender.ToLowerInvariant();
        var bot = (input.BotLogin ?? string.Empty).ToLowerInvariant();
        if (input.SenderType == "Bot"
            || lowerSender.EndsWith("[bot]", StringComparison.Ordinal)
            || (bot.Length > 0 && lowerSender == bot))
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.SenderIsBot);
        }

        // No allowlist here (ADR-0032).
        if (!IsRepo(repo))
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.MalformedTarget);
        }

        if (!IsLogin(sender))
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.MalformedSender);
        }

        if (!IsPositiveNumber(issueText))
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.MalformedIssueNumber);
        }

        if (input.IsPullRequest)
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.PullRequest);
        }

        if (!Labels.Contains(label, StringComparer.Ordinal))
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.LabelNotHandled);
        }

        // `clarified` and `retry` count only on a request: the label `forge` itself, matched whole.
        if (OnARequest.Contains(label, StringComparer.Ordinal)
            && !(input.IssueLabels ?? []).Contains("forge", StringComparer.Ordinal))
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.LabelNotOnARequest);
        }

        // The issue is a number in the payload; one too large for 64 bits is malformed (intake.cs).
        if (!long.TryParse(issueText, NumberStyles.None, CultureInfo.InvariantCulture, out var issue))
        {
            return IntakeDecision.Ignore(IntakeIgnoreReason.MalformedIssueNumber);
        }

        return IntakeDecision.Dispatch(new DispatchPayload(
            eventName, action, repo, issue, sender, input.Delivery ?? string.Empty, label));
    }

    // [A-Za-z0-9._-]+/[A-Za-z0-9._-]+, whole string.
    private static bool IsRepo(string s)
    {
        var slash = s.IndexOf('/', StringComparison.Ordinal);
        if (slash <= 0 || slash == s.Length - 1)
        {
            return false;
        }

        return s.Where((c, i) => i != slash).All(c => IsAsciiAlnum(c) || c is '.' or '_' or '-');
    }

    // [A-Za-z0-9-]+(\[bot\])?, whole string.
    private static bool IsLogin(string s)
    {
        const string suffix = "[bot]";
        var body = s.EndsWith(suffix, StringComparison.Ordinal) ? s[..^suffix.Length] : s;
        return body.Length > 0 && body.All(c => IsAsciiAlnum(c) || c == '-');
    }

    // [1-9][0-9]*, whole string.
    private static bool IsPositiveNumber(string s) =>
        s.Length > 0 && s[0] is >= '1' and <= '9' && s.All(c => c is >= '0' and <= '9');

    private static bool IsAsciiAlnum(char c) => c is (>= 'a' and <= 'z') or (>= 'A' and <= 'Z') or (>= '0' and <= '9');
}
