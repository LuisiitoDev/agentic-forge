using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// The comments of the orchestrator (<c>orchestrate.py</c> 288-289, 359-364, 681-694, 722-740). The text facts come from
/// <see cref="ApplyContext"/> and are checked against a strict shape first, so a title or a comment of the request can never
/// reach a posted comment.
/// </summary>
internal static partial class TransitionTexts
{
    /// <summary>The marker the orchestrator puts first in each comment, on its own line (orchestrate.py:52).</summary>
    internal const string Marker = "<!-- forge:orchestrator -->";

    private const int ListedFiles = 10;

    /// <summary>The clarification comment (orchestrate.py:688-689).</summary>
    internal static string Questions =>
        Mark("**Questions above.** Answer them in a comment, then add the label `clarified` to continue.");

    /// <summary>True when a comment body starts with the engine's marker line.</summary>
    internal static bool IsMarked(string body) => body.StartsWith(Marker + "\n", StringComparison.Ordinal);

    /// <summary>The blocked comment (fail_stage, orchestrate.py:359-364) for a decision's reason.</summary>
    internal static string Blocked(Reason reason, int issue, ApplyContext context) =>
        Fail(Describe(reason, issue, context), context);

    /// <summary>The blocked comment for an agent run that never appeared.</summary>
    internal static string RunNotStarted(string agent, string repository, int issue, ApplyContext context) =>
        Fail($"The `{agent}` run did not start: no run titled `forge-{agent}-claude {repository}#{issue}` appeared after the dispatch.", context);

    /// <summary>The blocked comment for an agent run that did not complete in time.</summary>
    internal static string RunTimedOut(string agent, TimeSpan timeout, ApplyContext context) =>
        Fail($"The `{agent}` run did not finish within {((long)timeout.TotalSeconds).ToString(CultureInfo.InvariantCulture)} seconds.", context);

    private static string Mark(string text) => $"{Marker}\n{text}";

    private static string Fail(string reason, ApplyContext context)
    {
        var link = ValidUrl(context.RunUrl) is { } url ? $"See the orchestrator run: {url}\n\n" : string.Empty;
        return Mark($"**Blocked.** {reason}\n\n{link}"
            + "Fix the cause, then add the label `retry` to continue from the stage that stopped, or remove "
            + "and add `forge` to start over.");
    }

    private static string Describe(Reason reason, int issue, ApplyContext context)
    {
        var agent = Word(context.Agent);
        return reason switch
        {
            Reason.RunEnded => $"The `{agent}` run ended with `{Word(context.Conclusion)}`.",
            Reason.NoResult => $"The `{agent}` run produced no result comment.",
            Reason.NoPullRequest when agent == "planner" =>
                $"The planner reported a plan but no pull request exists for `forge/issue-{issue}`.",
            Reason.NoPullRequest => $"No plan pull request exists for `forge/issue-{issue}`.",
            Reason.AgentBlocked => $"The `{agent}` agent reported that it is blocked. Its result comment explains why.",
            Reason.UnknownStatus => $"The `{agent}` agent reported an unknown status `{Word(context.Status)}`.",
            Reason.NoStageToContinue => $"The latest result is `{agent}/{Word(context.Status)}`, so there is no stage to continue from.",
            Reason.NoPlanPullRequestForReview => "There is no plan pull request to review.",
            Reason.FilesUnreadable => "Could not list the files the implementation changed, so it is not reviewed.",
            Reason.PlanUnreadable => "Could not read the paths of the approved plan, so the implementation is not reviewed.",
            Reason.OutOfScope => "The implementation changed files outside the paths the approved plan declares "
                + $"(`paths` of the Planner result):\n\n{Listing(context.Files, int.MaxValue)}",
            Reason.UnapprovedSensitive => "The implementation changed sensitive paths that the approved plan did not declare, so "
                + "no admin or maintain approver saw them. Replan with these paths and approve again:"
                + $"\n\n{Listing(context.Files, ListedFiles)}",
            _ => "The request cannot continue.",
        };
    }

    /// <summary>A bare token (lower-case letters, digits, hyphen, underscore); anything else reads as unknown.</summary>
    private static string Word(string? value) =>
        value is { Length: > 0 and <= 40 } && Token().IsMatch(value) ? value : "unknown";

    /// <summary>An https URL without whitespace, quotes or markup; anything else is left out.</summary>
    private static string? ValidUrl(string? value) =>
        value is { Length: > 0 and <= 300 } && Url().IsMatch(value) ? value : null;

    private static string Listing(IReadOnlyList<string>? files, int limit)
    {
        var builder = new StringBuilder();
        foreach (var file in (files ?? []).Where(IsListable).Take(limit))
        {
            builder.Append("- `").Append(file).Append("`\n");
        }

        return builder.ToString().TrimEnd('\n');
    }

    /// <summary>A path that cannot break out of its code span or the comment: no backtick, line break or control character.</summary>
    private static bool IsListable(string file) =>
        file.Length is > 0 and <= 300 && !file.Any(c => c == '`' || char.IsControl(c));

    [GeneratedRegex("^[a-z0-9_-]+$")]
    private static partial Regex Token();

    [GeneratedRegex(@"^https://[A-Za-z0-9._~:/?#@&=%+-]+$")]
    private static partial Regex Url();
}
