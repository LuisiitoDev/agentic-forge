using System;
using System.Collections.Generic;
using AgenticForge.Application.Intake;

namespace AgenticForge.Cli.Intake;

/// <summary>
/// Reads the intake environment variables (docs/intake-spec.md): EVENT_NAME ACTION REPO SENDER SENDER_TYPE ISSUE IS_PR
/// LABEL ISSUE_LABELS BOT_LOGIN DELIVERY. A missing variable reads as empty, as in intake.cs.
/// </summary>
public static class IntakeEnvironment
{
    /// <summary>Maps the variables to the event. IS_PR is true only for the text `true`; ISSUE_LABELS is one label per line.</summary>
    public static IntakeEvent Read(IReadOnlyDictionary<string, string> env)
    {
        ArgumentNullException.ThrowIfNull(env);
        string Get(string key) => env.TryGetValue(key, out var value) ? value : string.Empty;

        return new IntakeEvent(
            Get("EVENT_NAME"),
            Get("ACTION"),
            Get("REPO"),
            Get("SENDER"),
            Get("SENDER_TYPE"),
            Get("ISSUE"),
            Get("IS_PR") == "true",
            Get("LABEL"),
            Get("ISSUE_LABELS").Split('\n'),
            Get("BOT_LOGIN"),
            Get("DELIVERY"));
    }
}
