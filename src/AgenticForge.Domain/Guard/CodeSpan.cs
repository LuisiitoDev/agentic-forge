using System;
using System.Linq;

namespace AgenticForge.Domain.Guard;

/// <summary>
/// Shows untrusted text, such as a file name, in a comment as a Markdown code span, where no mention, image or HTML is
/// rendered. The delimiter is longer than any run of backticks in the text, so the text cannot close the span.
/// </summary>
public static class CodeSpan
{
    /// <summary>The text as a one-line code span. Control characters, which could start a new line, become `?`.</summary>
    public static string Wrap(string text)
    {
        ArgumentNullException.ThrowIfNull(text);

        var line = new string(text.Select(c => char.IsControl(c) ? '?' : c).ToArray());
        var longest = 0;
        var run = 0;
        foreach (var c in line)
        {
            run = c == '`' ? run + 1 : 0;
            longest = Math.Max(longest, run);
        }

        var fence = new string('`', longest + 1);
        var pad = line.StartsWith('`') || line.EndsWith('`') ? " " : string.Empty;
        return $"{fence}{pad}{line}{pad}{fence}";
    }
}
