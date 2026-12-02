using System;
using System.Linq;
using System.Text.RegularExpressions;

namespace AgenticForge.Domain.Changes;

/// <summary>What the validator reads out of a patch's text (validate_changes.py `added_lines` and `_BAD_MODE`).</summary>
public static class PatchText
{
    // Symlinks (120000) and submodules (160000) are never accepted. Multiline `$` matches before "\n" only, as Python's.
    private static readonly Regex BadMode = new(
        "^((new file|deleted file|new|old) mode (120000|160000)|index [0-9a-f.]+ (120000|160000))$",
        RegexOptions.Multiline | RegexOptions.CultureInvariant,
        TimeSpan.FromSeconds(1));

    /// <summary>
    /// The lines a patch adds, the only text the agent wrote: lines starting with `+` but not `+++`, without that `+`,
    /// joined by "\n". The patch is split on "\n" only, as git does, so form feed, vertical tab, lone CR, NEL and the
    /// Unicode line and paragraph separators stay inside the added line and are scanned with it (ME-60). A line added with
    /// content starting `++` is taken for a header and is not returned.
    /// </summary>
    public static string AddedLines(string patchText) =>
        string.Join(
            "\n",
            patchText.Split('\n')
                .Where(l => l.StartsWith('+') && !l.StartsWith("+++", StringComparison.Ordinal))
                .Select(l => l[1..]));

    /// <summary>True when a header line sets the mode of a symlink (120000) or a submodule (160000).</summary>
    public static bool HasSymlinkOrSubmodule(string patchText) => BadMode.IsMatch(patchText);
}
