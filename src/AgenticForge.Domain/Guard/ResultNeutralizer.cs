using System;
using System.Text.RegularExpressions;

namespace AgenticForge.Domain.Guard;

/// <summary>
/// What the engine posts as a comment (guard.py `neutralize_result`, ADR-0026): no image or HTML that fetches a URL when
/// someone opens the page (a way to leak data), and no @mention that notifies a stranger.
/// </summary>
public static class ResultNeutralizer
{
    private static readonly TimeSpan Timeout = TimeSpan.FromSeconds(1);

    private static readonly Regex Image = new(@"!\[([^\]]*)\]\([^)]*\)", RegexOptions.CultureInvariant, Timeout);

    private static readonly Regex HtmlTag = new(
        @"</?\s*(img|a|iframe|script|style|link|object|embed|svg|video|audio|source|form|input|meta|base)(?![\p{L}\p{N}_])[^>]*>",
        RegexOptions.CultureInvariant | RegexOptions.IgnoreCase,
        Timeout);

    // Not after a word character or a backtick (an e-mail address, a code span), and only when a name follows.
    private static readonly Regex Mention = new(@"(?<![\p{L}\p{N}_`])@(?=[A-Za-z0-9])", RegexOptions.CultureInvariant, Timeout);

    /// <summary>
    /// Images become `[image removed: description]`, fetching HTML tags are dropped, and each @mention gets a zero-width
    /// space after the `@` so it no longer notifies anyone.
    /// </summary>
    public static string Neutralize(string text)
    {
        ArgumentNullException.ThrowIfNull(text);
        string noImages = Image.Replace(text, m => $"[image removed: {(m.Groups[1].Length > 0 ? m.Groups[1].Value : "no description")}]");
        return Mention.Replace(HtmlTag.Replace(noImages, string.Empty), "@​");
    }
}
