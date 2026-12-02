using System.Collections.Generic;

namespace AgenticForge.Domain.Changes;

/// <summary>
/// The two Python `str` behaviours the change validator depends on and .NET does not share: `splitlines()` and `strip()`.
/// Kept apart so the validator stays identical in verdicts to validate_changes.py.
/// </summary>
internal static class PythonText
{
    /// <summary>
    /// Python `str.splitlines()`: splits on \n, \r, \r\n, \v, \f, \x1c-\x1e, \x85, \u2028 and \u2029, drops the separators
    /// and gives no trailing empty line.
    /// </summary>
    public static IReadOnlyList<string> SplitLines(string text)
    {
        List<string> lines = [];
        int start = 0;
        for (int i = 0; i < text.Length; i++)
        {
            char c = text[i];
            if (!IsLineBreak(c))
            {
                continue;
            }

            lines.Add(text[start..i]);
            if (c == '\r' && i + 1 < text.Length && text[i + 1] == '\n')
            {
                i++;
            }

            start = i + 1;
        }

        if (start < text.Length)
        {
            lines.Add(text[start..]);
        }

        return lines;
    }

    /// <summary>
    /// Python `str.strip()`: removes leading and trailing whitespace. Python also counts \x1c-\x1f as whitespace, which
    /// .NET does not.
    /// </summary>
    public static string Strip(string text)
    {
        int start = 0;
        int end = text.Length;
        while (start < end && IsSpace(text[start]))
        {
            start++;
        }

        while (end > start && IsSpace(text[end - 1]))
        {
            end--;
        }

        return text[start..end];
    }

    private static bool IsLineBreak(char c) =>
        c is '\n' or '\r' or '\v' or '\f' or '\x1c' or '\x1d' or '\x1e' or '\x85' or '\u2028' or '\u2029';

    internal static bool IsSpace(char c) => char.IsWhiteSpace(c) || c is >= '\x1c' and <= '\x1f';
}
