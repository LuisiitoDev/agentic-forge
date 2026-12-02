using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// Runs the real <c>gh</c> executable with <see cref="ProcessStartInfo.ArgumentList"/>, so no argument is ever parsed by a
/// shell. A token, when given, travels in <c>GH_TOKEN</c> of the child's environment, never in an argument.
/// </summary>
public sealed class GhProcessRunner : IGhRunner
{
    private readonly string? token;

    /// <summary>Creates a runner. Without <paramref name="token"/> the child inherits the caller's environment as is.</summary>
    public GhProcessRunner(string? token = null)
    {
        this.token = token;
    }

    /// <inheritdoc />
    public async Task<GhResult> RunAsync(IReadOnlyList<string> arguments, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(arguments);
        var info = new ProcessStartInfo("gh")
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
        };
        foreach (var argument in arguments)
        {
            info.ArgumentList.Add(argument);
        }

        info.Environment["GH_PROMPT_DISABLED"] = "1";
        if (!string.IsNullOrEmpty(token))
        {
            info.Environment["GH_TOKEN"] = token;
        }

        using var process = Process.Start(info) ?? throw new InvalidOperationException("could not start gh");
        var stdout = process.StandardOutput.ReadToEndAsync(cancellationToken);
        var stderr = process.StandardError.ReadToEndAsync(cancellationToken);
        try
        {
            await process.WaitForExitAsync(cancellationToken).ConfigureAwait(false);
        }
        catch (OperationCanceledException)
        {
            process.Kill(entireProcessTree: true);
            throw;
        }

        return new GhResult(process.ExitCode, await stdout.ConfigureAwait(false), await stderr.ConfigureAwait(false));
    }
}
