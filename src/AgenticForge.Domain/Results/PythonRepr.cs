using System.Globalization;
using System.Text;

namespace AgenticForge.Domain.Results;

/// <summary>Python's <c>repr()</c> of a <c>str</c>, so the refusal reasons read as they did in result_block.py.</summary>
internal static class PythonRepr
{
    internal static string Of(string text)
    {
        char quote = text.Contains('\'') && !text.Contains('"') ? '"' : '\'';
        StringBuilder sb = new();
        sb.Append(quote);
        for (int i = 0; i < text.Length; i++)
        {
            int cp = text[i];
            if (char.IsHighSurrogate(text[i]) && i + 1 < text.Length && char.IsLowSurrogate(text[i + 1]))
            {
                cp = char.ConvertToUtf32(text[i], text[i + 1]);
                i++;
            }

            Append(sb, cp, quote);
        }

        sb.Append(quote);
        return sb.ToString();
    }

    private static void Append(StringBuilder sb, int cp, char quote)
    {
        if (cp == quote || cp == '\\')
        {
            sb.Append('\\').Append((char)cp);
        }
        else if (cp == '\t')
        {
            sb.Append("\\t");
        }
        else if (cp == '\n')
        {
            sb.Append("\\n");
        }
        else if (cp == '\r')
        {
            sb.Append("\\r");
        }
        else if (cp is >= 0x20 and < 0x7f || (cp >= 0x7f && IsPrintable(cp)))
        {
            sb.Append(char.ConvertFromUtf32(cp));
        }
        else if (cp <= 0xff)
        {
            sb.Append(CultureInfo.InvariantCulture, $"\\x{cp:x2}");
        }
        else if (cp <= 0xffff)
        {
            sb.Append(CultureInfo.InvariantCulture, $"\\u{cp:x4}");
        }
        else
        {
            sb.Append(CultureInfo.InvariantCulture, $"\\U{cp:x8}");
        }
    }

    /// <summary>Python's <c>str.isprintable()</c> for one code point above U+007E.</summary>
    private static bool IsPrintable(int cp)
    {
        if (cp is >= 0xd800 and <= 0xdfff)
        {
            return false;
        }

        UnicodeCategory category = CharUnicodeInfo.GetUnicodeCategory(cp);
        return category is not (UnicodeCategory.Control or UnicodeCategory.Format or UnicodeCategory.Surrogate
            or UnicodeCategory.PrivateUse or UnicodeCategory.OtherNotAssigned or UnicodeCategory.LineSeparator
            or UnicodeCategory.ParagraphSeparator or UnicodeCategory.SpaceSeparator);
    }
}
