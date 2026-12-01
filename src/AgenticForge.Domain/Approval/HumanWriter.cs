using System;

namespace AgenticForge.Domain.Approval;

public static class HumanWriter
{
    /// <summary>
    /// A human (account type exactly `User`, not a bot) with write access, `admin` or `write` (ADR-0011,
    /// orchestrate.py:372-393). Every failed lookup or other value is refused.
    /// </summary>
    public static bool IsAuthorised(WriterFacts sender)
    {
        if (string.IsNullOrEmpty(sender.Login) || sender.AccountType is null || sender.Permission is null)
        {
            return false;
        }

        if (!string.Equals(sender.AccountType.Trim(), "User", StringComparison.Ordinal))
        {
            return false;
        }

        var permission = sender.Permission.Trim();
        return string.Equals(permission, "admin", StringComparison.Ordinal)
            || string.Equals(permission, "write", StringComparison.Ordinal);
    }
}

