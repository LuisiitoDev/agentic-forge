using System.Collections.Generic;
using System.Text.Json.Nodes;
using AgenticForge.Domain.Intake;

namespace AgenticForge.UnitTest;

/// <summary>
/// Test helper: the environment-shaped rows of test_intake.py and test_char_intake.py, mapped to the input record, and
/// the decision rendered as the one line intake.cs prints (`ignore &lt;reason&gt;` or `dispatch &lt;json&gt;`).
/// </summary>
internal static class IntakeCase
{
    /// <summary>DEFAULTS of test_intake.py.</summary>
    public static Dictionary<string, string> Defaults() => new()
    {
        ["EVENT_NAME"] = "issues", ["ACTION"] = "labeled", ["REPO"] = "me/app", ["SENDER"] = "alice",
        ["SENDER_TYPE"] = "User", ["ISSUE"] = "7", ["IS_PR"] = "false", ["LABEL"] = "forge", ["ISSUE_LABELS"] = "",
        ["BOT_LOGIN"] = "my-forge[bot]", ["DELIVERY"] = "run-1-1",
    };

    /// <summary>The defaults with the changes applied, as `dec(**kw)` does.</summary>
    public static string Dec(params (string Key, string Value)[] changes)
    {
        var env = Defaults();
        foreach (var (k, v) in changes)
        {
            env[k] = v;
        }

        return Line(env);
    }

    /// <summary>What intake.cs prints for the environment; a missing key reads as empty.</summary>
    public static string Line(IReadOnlyDictionary<string, string> env)
    {
        string G(string k) => env.TryGetValue(k, out var v) ? v : string.Empty;
        var input = new IntakeInput(
            G("EVENT_NAME"), G("ACTION"), G("REPO"), G("SENDER"), G("SENDER_TYPE"), G("ISSUE"), G("IS_PR") == "true",
            G("LABEL"), G("ISSUE_LABELS").Split('\n'), G("BOT_LOGIN"), G("DELIVERY"));
        return Render(IntakeRules.Decide(input));
    }

    /// <summary>The decision as the line of intake.cs.</summary>
    public static string Render(IntakeDecision d)
    {
        if (d.Outcome == IntakeOutcome.Ignore)
        {
            return "ignore " + IntakeIgnoreReasons.Text(d.Reason);
        }

        var p = d.Payload!;
        var json = new JsonObject
        {
            ["event"] = p.Event, ["action"] = p.Action, ["target"] = p.Target, ["issue"] = p.Issue,
            ["sender"] = p.Sender, ["delivery"] = p.Delivery, ["label"] = p.Label,
        };
        return "dispatch " + json.ToJsonString();
    }

    /// <summary>The payload of a dispatch line, parsed.</summary>
    public static JsonObject Payload(string line) => JsonNode.Parse(line["dispatch ".Length..])!.AsObject();
}
