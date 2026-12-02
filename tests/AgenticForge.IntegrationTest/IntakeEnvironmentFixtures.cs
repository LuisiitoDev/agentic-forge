using System.Collections.Generic;

namespace AgenticForge.IntegrationTest;

/// <summary>The DEFAULTS of test_intake.py: the environment of a valid `forge` label event.</summary>
internal static class IntakeEnvironmentFixtures
{
    public static Dictionary<string, string> Defaults() => new()
    {
        ["EVENT_NAME"] = "issues", ["ACTION"] = "labeled", ["REPO"] = "me/app", ["SENDER"] = "alice",
        ["SENDER_TYPE"] = "User", ["ISSUE"] = "7", ["IS_PR"] = "false", ["LABEL"] = "forge", ["ISSUE_LABELS"] = "",
        ["BOT_LOGIN"] = "my-forge[bot]", ["DELIVERY"] = "run-1-1",
    };

    public static Dictionary<string, string> With(params (string Key, string Value)[] changes)
    {
        var env = Defaults();
        foreach (var (key, value) in changes)
        {
            env[key] = value;
        }

        return env;
    }
}
