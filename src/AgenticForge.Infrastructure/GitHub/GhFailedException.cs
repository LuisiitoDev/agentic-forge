using System;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>A write through <c>gh</c> failed. The message carries the exit code and a bounded excerpt of stderr, never an argument value.</summary>
public sealed class GhFailedException : Exception
{
    private const int MaxExcerpt = 300;

    /// <summary>Creates the exception for a failed call named by its <paramref name="operation"/>.</summary>
    public GhFailedException(string operation, GhResult result)
        : base(Describe(operation, result))
    {
        ExitCode = result.ExitCode;
    }

    /// <summary>The <c>gh</c> exit code.</summary>
    public int ExitCode { get; }

    private static string Describe(string operation, GhResult result)
    {
        var text = result.StdErr.Trim().ReplaceLineEndings(" ");
        if (text.Length > MaxExcerpt)
        {
            text = text[..MaxExcerpt] + "...";
        }

        return $"gh {operation} failed ({result.ExitCode}): {text}";
    }
}
