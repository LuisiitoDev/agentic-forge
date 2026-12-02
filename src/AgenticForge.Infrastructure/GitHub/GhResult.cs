namespace AgenticForge.Infrastructure.GitHub;

/// <summary>What one <c>gh</c> invocation produced. Both streams are untrusted text.</summary>
public sealed record GhResult(int ExitCode, string StdOut, string StdErr)
{
    /// <summary>True when <c>gh</c> exited with zero.</summary>
    public bool Succeeded => ExitCode == 0;
}
