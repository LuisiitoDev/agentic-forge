using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using Xunit;

namespace AgenticForge.Infrastructure.Tests;

public sealed class CliExitCodeTests
{
    [Fact]
    public async Task VersionPrintsOneLineAndExitsSuccessfully()
    {
        (int exitCode, string standardOutput, string standardError) = await RunCliAsync("--version");

        Assert.Equal(0, exitCode);
        Assert.False(string.IsNullOrWhiteSpace(standardOutput));
        Assert.Single(standardOutput.Split(Environment.NewLine, StringSplitOptions.RemoveEmptyEntries));
        Assert.Empty(standardError);
    }

    [Fact]
    public async Task MissingArgumentsPrintUsageAndExitWithUsageCode()
    {
        (int exitCode, string standardOutput, string standardError) = await RunCliAsync();

        Assert.Equal(2, exitCode);
        Assert.Empty(standardOutput);
        Assert.Contains("Usage:", standardError, StringComparison.Ordinal);
    }

    [Fact]
    public async Task UnknownCommandPrintsErrorAndUsage()
    {
        (int exitCode, string standardOutput, string standardError) = await RunCliAsync("unknown-command");

        Assert.Equal(2, exitCode);
        Assert.Empty(standardOutput);
        Assert.Contains("unknown command", standardError, StringComparison.Ordinal);
        Assert.Contains("Usage:", standardError, StringComparison.Ordinal);
    }

    [Fact]
    public void UnexpectedExceptionPrintsOneLineWithoutStackTrace()
    {
        using StringWriter error = new();

        int exitCode = AgenticForge.Cli.CliApp.Run(["--version"], new ThrowingWriter(), error);

        Assert.Equal(1, exitCode);
        string text = error.ToString();
        Assert.StartsWith("error:", text, StringComparison.Ordinal);
        Assert.Single(text.Split(Environment.NewLine, StringSplitOptions.RemoveEmptyEntries));
        Assert.DoesNotContain(" at ", text, StringComparison.Ordinal);
    }

    private sealed class ThrowingWriter : StringWriter
    {
        public override void WriteLine(string? value) => throw new IOException("simulated failure");
    }

    private static async Task<(int ExitCode, string StandardOutput, string StandardError)> RunCliAsync(params string[] arguments)
    {
        using Process process = StartCli(arguments);
        Task<string> standardOutputTask = process.StandardOutput.ReadToEndAsync();
        Task<string> standardErrorTask = process.StandardError.ReadToEndAsync();

        await process.WaitForExitAsync();
        return (process.ExitCode, await standardOutputTask, await standardErrorTask);
    }

    private static Process StartCli(params string[] arguments)
    {
        string assemblyPath = Path.GetFullPath(Path.Combine(
            AppContext.BaseDirectory,
            "../../../../../src/AgenticForge.Cli/bin/Release/net10.0/agentic-forge.dll"));
        ProcessStartInfo startInfo = new("dotnet")
        {
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        startInfo.ArgumentList.Add(assemblyPath);
        foreach (string argument in arguments)
        {
            startInfo.ArgumentList.Add(argument);
        }

        return Process.Start(startInfo) ?? throw new InvalidOperationException("Could not start the CLI process.");
    }
}
