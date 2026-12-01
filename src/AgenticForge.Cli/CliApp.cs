using System;
using System.IO;
using System.Reflection;

namespace AgenticForge.Cli;

/// <summary>Entry logic of the command line: arguments in, text and an exit code out. Holds no business rule.</summary>
public static class CliApp
{
    public const int Success = 0;
    public const int UnexpectedError = 1;
    public const int InvalidUsage = 2;

    public static int Run(string[] args, TextWriter output, TextWriter error)
    {
        ArgumentNullException.ThrowIfNull(args);
        ArgumentNullException.ThrowIfNull(output);
        ArgumentNullException.ThrowIfNull(error);
        try
        {
            if (args.Length == 1 && string.Equals(args[0], "--version", StringComparison.Ordinal))
            {
                Assembly assembly = typeof(CliApp).Assembly;
                string? version = assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion;
                output.WriteLine(version ?? assembly.GetName().Version?.ToString() ?? "unknown");
                return Success;
            }

            if (args.Length != 0)
            {
                error.WriteLine("unknown command");
            }

            error.WriteLine("Usage: agentic-forge --version");
            return InvalidUsage;
        }
        catch (Exception)
        {
            error.WriteLine("error: unexpected exception");
            return UnexpectedError;
        }
    }
}
