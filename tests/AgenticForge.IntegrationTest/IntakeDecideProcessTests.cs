using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading.Tasks;
using Xunit;

namespace AgenticForge.IntegrationTest;

/// <summary>`intake decide` through the built Cli: the environment in, one line and the exit code out.</summary>
public sealed class IntakeDecideProcessTests
{
    [Fact]
    public async Task DispatchLineAndExitCodeZero()
    {
        (int code, string output, string error) = await RunAsync(IntakeEnvironmentFixtures.Defaults(), "intake", "decide");

        Assert.Equal(0, code);
        Assert.Equal(
            "dispatch {\"event\":\"issues\",\"action\":\"labeled\",\"target\":\"me/app\",\"issue\":7," +
            "\"sender\":\"alice\",\"delivery\":\"run-1-1\",\"label\":\"forge\"}\n",
            output.Replace("\r\n", "\n", StringComparison.Ordinal));
        Assert.Empty(error);
    }

    [Fact]
    public async Task IgnoreLineAndExitCodeZero()
    {
        (int code, string output, string error) = await RunAsync(
            IntakeEnvironmentFixtures.With(("LABEL", "retry"), ("ISSUE_LABELS", "blocked")), "intake", "decide");

        Assert.Equal(0, code);
        Assert.Equal("ignore label is not on a request\n", output.Replace("\r\n", "\n", StringComparison.Ordinal));
        Assert.Empty(error);
    }

    [Fact]
    public async Task EmptyEnvironmentIgnoresTheEvent()
    {
        (int code, string output, _) = await RunAsync([], "intake", "decide");

        Assert.Equal(0, code);
        Assert.Equal("ignore event not handled\n", output.Replace("\r\n", "\n", StringComparison.Ordinal));
    }

    [Fact]
    public async Task ExtraArgumentsAreInvalidUsage()
    {
        (int code, string output, string error) = await RunAsync(IntakeEnvironmentFixtures.Defaults(), "intake", "decide", "extra");

        Assert.Equal(2, code);
        Assert.Empty(output);
        Assert.Contains("Usage:", error, StringComparison.Ordinal);
    }

    private static async Task<(int ExitCode, string Output, string Error)> RunAsync(
        Dictionary<string, string> env, params string[] arguments)
    {
        ProcessStartInfo startInfo = new("dotnet")
        {
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        startInfo.ArgumentList.Add(CliLocator.AssemblyPath);
        foreach (string argument in arguments)
        {
            startInfo.ArgumentList.Add(argument);
        }

        // Only the given intake variables: nothing of the ambient environment may change the answer.
        foreach (string key in new[] { "EVENT_NAME", "ACTION", "REPO", "SENDER", "SENDER_TYPE", "ISSUE", "IS_PR", "LABEL", "ISSUE_LABELS", "BOT_LOGIN", "DELIVERY" })
        {
            startInfo.Environment.Remove(key);
        }

        foreach ((string key, string value) in env)
        {
            startInfo.Environment[key] = value;
        }

        using Process process = Process.Start(startInfo) ?? throw new InvalidOperationException("Could not start the CLI process.");
        Task<string> output = process.StandardOutput.ReadToEndAsync();
        Task<string> error = process.StandardError.ReadToEndAsync();
        await process.WaitForExitAsync();
        return (process.ExitCode, await output, await error);
    }
}
