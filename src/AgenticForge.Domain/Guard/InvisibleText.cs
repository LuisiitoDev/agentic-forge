using System;
using System.Text.RegularExpressions;

namespace AgenticForge.Domain.Guard;

/// <summary>
/// Detects zero-width and bidirectional controls, the BOM and the Unicode "tag" block that can spell hidden ASCII
/// (guard.py `has_invisible`, ADR-0026). The tag block is outside the BMP, so it is matched as a surrogate pair.
/// </summary>
public static class InvisibleText
{
    private static readonly Regex Invisible = new(
        "[​-‏‪-‮⁠-⁤⁦-⁩﻿]|\uDB40[\uDC00-\uDC7F]",
        RegexOptions.CultureInvariant,
        TimeSpan.FromSeconds(1));

    /// <summary>True when the text holds an invisible or bidirectional control character. Null counts as empty.</summary>
    public static bool Has(string? text) => Invisible.IsMatch(text ?? string.Empty);
}
