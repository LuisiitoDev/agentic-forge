using System;
using System.Text;
using System.Text.RegularExpressions;

namespace AgenticForge.Domain.Contracts;

/// <summary>
/// Runs a JSON Schema <c>pattern</c> (ECMA-262 semantics) on .NET. The difference that matters here: in ECMA-262 <c>$</c>
/// matches only at the end of the input, while .NET also matches before a final newline. So <c>^[0-9]+$</c> would accept
/// "12\n". This class rewrites each <c>$</c> outside a character class to <c>\z</c>.
/// </summary>
internal static class EcmaPattern
{
    private static readonly TimeSpan MatchTimeout = TimeSpan.FromSeconds(1);

    /// <summary>Compiles the pattern with ECMA end-of-input semantics. Throws <see cref="ArgumentException"/> if it is invalid.</summary>
    internal static Regex Compile(string pattern) =>
        new(ToDotNet(pattern), RegexOptions.CultureInvariant, MatchTimeout);

    internal static bool IsMatch(string pattern, string text) => Compile(pattern).IsMatch(text);

    internal static string ToDotNet(string pattern)
    {
        StringBuilder translated = new();
        bool inClass = false;
        for (int i = 0; i < pattern.Length; i++)
        {
            char c = pattern[i];
            if (c == '\\' && i + 1 < pattern.Length)
            {
                translated.Append(c).Append(pattern[++i]);
                continue;
            }

            if (inClass)
            {
                inClass = c != ']';
                translated.Append(c);
                continue;
            }

            if (c == '[')
            {
                inClass = true;
            }

            translated.Append(c == '$' ? @"\z" : c.ToString());
        }

        return translated.ToString();
    }
}
