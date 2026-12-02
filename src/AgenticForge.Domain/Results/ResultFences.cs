using System;
using System.Collections.Generic;
using AgenticForge.Domain.Changes;

namespace AgenticForge.Domain.Results;

/// <summary>
/// Finds the code fences of a result as CommonMark does: a fence opens with three or more backticks and closes with at
/// least as many and no label, so a shorter fence inside a longer one is content (result_block.py <c>_fences</c>).
/// </summary>
public static class ResultFences
{
    /// <summary>
    /// The closed fences, in order, or null when one is never closed: every reader would disagree on where it ends.
    /// </summary>
    public static IReadOnlyList<ResultFence>? Scan(IReadOnlyList<string> lines)
    {
        ArgumentNullException.ThrowIfNull(lines);
        List<ResultFence> found = [];
        int i = 0;
        while (i < lines.Count)
        {
            int ticks = LeadingBackticks(lines[i]);
            if (ticks < 3)
            {
                i++;
                continue;
            }

            string info = PythonText.Strip(lines[i][ticks..]).ToLowerInvariant();
            List<string> content = [];
            i++;
            while (i < lines.Count && !Closes(lines[i], ticks))
            {
                content.Add(lines[i]);
                i++;
            }

            if (i >= lines.Count)
            {
                return null;
            }

            i++;
            found.Add(new ResultFence(info, content, i));
        }

        return found;
    }

    private static bool Closes(string line, int ticks)
    {
        int count = LeadingBackticks(line);
        if (count < 3 || count < ticks)
        {
            return false;
        }

        for (int i = count; i < line.Length; i++)
        {
            if (!PythonText.IsSpace(line[i]))
            {
                return false;
            }
        }

        return true;
    }

    private static int LeadingBackticks(string line)
    {
        int n = 0;
        while (n < line.Length && line[n] == '`')
        {
            n++;
        }

        return n;
    }
}
