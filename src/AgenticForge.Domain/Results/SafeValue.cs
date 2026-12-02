using System;
using System.Collections.Generic;
using System.Globalization;
using AgenticForge.Domain.Changes;

namespace AgenticForge.Domain.Results;

/// <summary>
/// The safe-character subset of ADR-0047 decision 4: a path or task id the legacy YAML readers can carry exactly. Anything
/// else is refused at delivery (result_block.py <c>_unsafe_value</c>).
/// </summary>
public static class SafeValue
{
    private const string UnsafeChars = "\"'#,[]";

    /// <summary>Why the value cannot be written to the legacy YAML exactly, or null when it can.</summary>
    public static string? WhyUnsafe(string value)
    {
        ArgumentNullException.ThrowIfNull(value);
        if (value.Length == 0)
        {
            return "is empty";
        }

        if (value != PythonText.Strip(value))
        {
            return "starts or ends with whitespace";
        }

        if (value.StartsWith('-'))
        {
            return "starts with '-'";
        }

        for (int i = 0; i < value.Length; i++)
        {
            int cp = value[i];
            if (char.IsHighSurrogate(value[i]) && i + 1 < value.Length && char.IsLowSurrogate(value[i + 1]))
            {
                cp = char.ConvertToUtf32(value[i], value[i + 1]);
                i++;
            }

            if (cp < 0x80 && UnsafeChars.Contains((char)cp, StringComparison.Ordinal))
            {
                return $"contains {PythonRepr.Of(((char)cp).ToString())}";
            }

            UnicodeCategory category = cp is >= 0xd800 and <= 0xdfff ? UnicodeCategory.Surrogate : CharUnicodeInfo.GetUnicodeCategory(cp);
            if (category is UnicodeCategory.Control or UnicodeCategory.Format or UnicodeCategory.Surrogate or UnicodeCategory.PrivateUse
                    or UnicodeCategory.OtherNotAssigned or UnicodeCategory.LineSeparator or UnicodeCategory.ParagraphSeparator
                || (category == UnicodeCategory.SpaceSeparator && cp != ' '))
            {
                return string.Create(CultureInfo.InvariantCulture, $"contains the control or invisible character U+{cp:X4}");
            }
        }

        return null;
    }

    /// <summary>The refusal reasons for each unsafe value of the list named <paramref name="key"/>.</summary>
    public static IEnumerable<string> Reasons(string key, IEnumerable<string> values)
    {
        ArgumentNullException.ThrowIfNull(key);
        ArgumentNullException.ThrowIfNull(values);
        foreach (string value in values)
        {
            string? why = WhyUnsafe(value);
            if (why is not null)
            {
                yield return $"a value of '{key}' {why}: {PythonRepr.Of(value)}";
            }
        }
    }
}
