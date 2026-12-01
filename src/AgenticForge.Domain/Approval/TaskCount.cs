namespace AgenticForge.Domain.Approval;

/// <summary>
/// The orchestrator only compares a task count with zero, and `as_count` reads anything that is not a digit string as
/// zero (orchestrate.py:151-152). This is that comparison, without parsing an integer.
/// </summary>
public static class TaskCount
{
    /// <summary>True when the text is `[0-9]+` and is not all zeros, i.e. `as_count(text) > 0`.</summary>
    public static bool IsPositive(string? text)
    {
        if (string.IsNullOrEmpty(text))
        {
            return false;
        }

        foreach (var c in text)
        {
            if (c is < '0' or > '9')
            {
                return false;
            }
        }

        foreach (var c in text)
        {
            if (c != '0')
            {
                return true;
            }
        }

        return false;
    }
}
