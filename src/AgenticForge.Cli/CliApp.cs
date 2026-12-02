using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using AgenticForge.Cli.Intake;

namespace AgenticForge.Cli;

/// <summary>Entry logic of the command line: arguments in, text and an exit code out. Holds no business rule.</summary>
public static class CliApp
{
    public const int Success = 0;
    public const int UnexpectedError = 1;
    public const int InvalidUsage = 2;

    public static int Run(string[] args, TextWriter output, TextWriter error) =>
        Run(args, output, error, ProcessEnvironment);

    /// <summary>Runs the command line against the given environment variables (the process's own for the other overload).</summary>
    public static int Run(string[] args, TextWriter output, TextWriter error, Func<IReadOnlyDictionary<string, string>> environment)
    {
        ArgumentNullException.ThrowIfNull(args);
        ArgumentNullException.ThrowIfNull(output);
        ArgumentNullException.ThrowIfNull(error);
        ArgumentNullException.ThrowIfNull(environment);
        try
        {
            if (args.Length == 1 && string.Equals(args[0], "--version", StringComparison.Ordinal))
            {
                Assembly assembly = typeof(CliApp).Assembly;
                string? version = assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion;
                output.WriteLine(version ?? assembly.GetName().Version?.ToString() ?? "unknown");
                return Success;
            }

            if (args.Length == 2 && args[0] == "intake" && args[1] == "decide")
            {
                return IntakeDecideCommand.Run(environment(), output);
            }

            if (args.Length != 0)
            {
                error.WriteLine("unknown command");
            }

            error.WriteLine("Usage: agentic-forge --version | intake decide");
            return InvalidUsage;
        }
        catch (Exception)
        {
            error.WriteLine("error: unexpected exception");
            return UnexpectedError;
        }
    }

    private static Dictionary<string, string> ProcessEnvironment()
    {
        var env = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (DictionaryEntry entry in Environment.GetEnvironmentVariables())
        {
            env[(string)entry.Key] = (string?)entry.Value ?? string.Empty;
        }

        return env;
    }
}
