using System.Collections.Generic;
using System.Linq;
using AgenticForge.Domain.Guard;

namespace AgenticForge.Application.Requests;

/// <summary>The texts the engine itself writes around an agent's result (deliver.py <c>rejected_result</c> and the publish tail).</summary>
internal static class DeliveryTexts
{
    private const int ListedRiskyFiles = 30;

    /// <summary>The blocked result the engine posts instead of an agent result it refuses. The reasons are listed one per line.</summary>
    /// <remarks>
    /// A reason can carry a file name, which is untrusted. One that could render as Markdown or HTML, or break its line, is
    /// shown as a code span. deliver.py does not do this.
    /// </remarks>
    internal static string Rejected(string title, string agent, IEnumerable<string> reasons)
    {
        var bullets = string.Join("\n", reasons.Select(r => $"- {Inert(r)}"));
        return $"## {title} result: blocked\n\n```yaml\nstatus: blocked\n```\n\n"
            + $"The engine did not publish the changes of the {agent} agent:\n\n{bullets}\n";
    }

    /// <summary>The comment with `Plan commit: &lt;sha&gt;` inserted directly under its first line (ADR-0047 decision 7).</summary>
    internal static string WithPlanCommit(string comment, string headSha)
    {
        var end = comment.IndexOf('\n', System.StringComparison.Ordinal);
        var first = end < 0 ? comment : comment[..end];
        var rest = end < 0 ? string.Empty : comment[(end + 1)..];
        return $"{first}\nPlan commit: {headSha}\n{rest}";
    }

    /// <summary>The comment followed by the files a human should read closely, or unchanged when there are none.</summary>
    internal static string WithRiskyFiles(string comment, IReadOnlyList<string> risky)
    {
        if (risky.Count == 0)
        {
            return comment;
        }

        var listing = string.Join("\n", risky.Take(ListedRiskyFiles).Select(p => $"- {CodeSpan.Wrap(p)}"));
        return comment + "\n### Files to review closely\n\nThese files change dependencies, builds, CI or scripts, "
            + $"so a change here can run code. Read them before approving:\n\n{listing}\n";
    }

    private static string Inert(string reason) =>
        reason.Any(c => c is '`' or '@' or '[' or '<' or '&' || char.IsControl(c)) ? CodeSpan.Wrap(reason) : reason;
}
