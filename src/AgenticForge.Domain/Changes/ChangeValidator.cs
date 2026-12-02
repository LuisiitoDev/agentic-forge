using System;
using System.Collections.Generic;
using System.Text;
using AgenticForge.Domain.Guard;
using AgenticForge.Domain.Paths;

namespace AgenticForge.Domain.Changes;

/// <summary>
/// Validates the changes an agent made before anything is published (validate_changes.py `validate`, ADR-0030, ADR-0026).
/// Pure: it takes plain values and returns the reasons for refusal, empty when the change is acceptable. Paths and patch
/// are untrusted data. A reason names the kind of a secret, never its value.
/// </summary>
public static class ChangeValidator
{
    /// <summary>The most changed files accepted.</summary>
    public const int MaxFiles = 500;

    /// <summary>The largest patch accepted, in bytes (5 MiB).</summary>
    public const int MaxPatchBytes = 5 * 1024 * 1024;

    /// <summary>The reasons to refuse the change, in the order the Python gives them; empty when it is acceptable.</summary>
    /// <param name="agent">`planner`, `coder` or any other agent, which may not change files.</param>
    /// <param name="issue">The request number: ASCII digits only, otherwise the only reason is `bad issue`.</param>
    /// <param name="paths">The changed paths; empty entries are skipped and not counted.</param>
    /// <param name="allowed">Coder only: newline-separated paths of the approved plan, files or directories.</param>
    /// <param name="patchBytes">The patch, decoded as UTF-8 with replacement.</param>
    /// <param name="literals">Exact credential values the engine holds, searched in the added lines.</param>
    public static IReadOnlyList<string> Validate(
        string agent,
        string? issue,
        IEnumerable<string> paths,
        string? allowed = "",
        byte[]? patchBytes = null,
        IEnumerable<string?>? literals = null)
    {
        if (!IsDigits(issue))
        {
            return ["bad issue"];
        }

        patchBytes ??= [];
        List<string> reasons = [];
        List<string> prefixes = [];
        foreach (string line in PythonText.SplitLines(allowed ?? string.Empty))
        {
            string prefix = RepoPath.ScopeOf(PythonText.Strip(line));
            if (prefix.Length > 0)
            {
                prefixes.Add(prefix);
            }
        }

        string requestFolder = $".forge/requests/{issue}/";
        int count = 0;
        foreach (string p in paths)
        {
            if (p.Length == 0)
            {
                continue;
            }

            count++;
            if (p.StartsWith('/') || new RepoPath(p).IsTraversal || p.Contains('\\') || HasControlCharacter(p))
            {
                reasons.Add($"unsafe path: {p}");
                continue;
            }

            if (Array.IndexOf(p.Split('/'), ".git") >= 0)
            {
                reasons.Add($"touches .git: {p}");
                continue;
            }

            if (p == ".github" || p.StartsWith(".github/", StringComparison.Ordinal))
            {
                reasons.Add($"touches .github: {p}");
                continue;
            }

            if (agent == "planner")
            {
                if (!p.StartsWith(requestFolder, StringComparison.Ordinal))
                {
                    reasons.Add($"outside .forge/requests/{issue}/: {p}");
                }
            }
            else if (agent == "coder")
            {
                if (p == ".forge" || p.StartsWith(".forge/", StringComparison.Ordinal))
                {
                    reasons.Add($"touches .forge: {p}");
                }
                else if (!prefixes.Exists(a => p == a || p.StartsWith(a + "/", StringComparison.Ordinal)))
                {
                    reasons.Add($"outside the paths the approved plan declares: {p}");
                }
            }
            else
            {
                reasons.Add($"{agent} may not change files: {p}");
            }
        }

        if (count > MaxFiles)
        {
            reasons.Add($"too many changed files ({count})");
        }

        if (patchBytes.Length > MaxPatchBytes)
        {
            reasons.Add("patch larger than 5 MiB");
        }

        string text = Encoding.UTF8.GetString(patchBytes);
        if (PatchText.HasSymlinkOrSubmodule(text))
        {
            reasons.Add("the change contains a symlink or a submodule");
        }

        string added = PatchText.AddedLines(text);
        if (InvisibleText.Has(added))
        {
            reasons.Add("the change adds invisible or bidirectional control characters");
        }

        foreach (string kind in SecretScanner.Find(added, literals))
        {
            reasons.Add($"the change adds what looks like {kind}");
        }

        return reasons;
    }

    private static bool IsDigits(string? issue)
    {
        if (string.IsNullOrEmpty(issue))
        {
            return false;
        }

        foreach (char c in issue)
        {
            if (c is < '0' or > '9')
            {
                return false;
            }
        }

        return true;
    }

    private static bool HasControlCharacter(string path)
    {
        foreach (char c in path)
        {
            if (c < 32 || c == 127)
            {
                return true;
            }
        }

        return false;
    }
}
