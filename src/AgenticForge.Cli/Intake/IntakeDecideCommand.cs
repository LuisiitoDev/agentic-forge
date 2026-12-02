using System;
using System.Collections.Generic;
using System.IO;
using AgenticForge.Application.Intake;

namespace AgenticForge.Cli.Intake;

/// <summary>
/// `intake decide`: reads the intake environment, prints one line and exits 0, for a dispatch and for an ignore alike
/// (intake.cs). It sends nothing. Holds no rule; the decision is <see cref="DecideIntake"/>.
/// </summary>
public static class IntakeDecideCommand
{
    /// <summary>Runs the command against the environment and writes the one line.</summary>
    public static int Run(IReadOnlyDictionary<string, string> env, TextWriter output)
    {
        ArgumentNullException.ThrowIfNull(env);
        ArgumentNullException.ThrowIfNull(output);
        output.WriteLine(IntakeLine.Render(DecideIntake.Execute(IntakeEnvironment.Read(env))));
        return CliApp.Success;
    }
}
