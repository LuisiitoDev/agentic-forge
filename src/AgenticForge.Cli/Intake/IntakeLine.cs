using System;
using System.Text.Json.Nodes;
using AgenticForge.Application.Intake;

namespace AgenticForge.Cli.Intake;

/// <summary>The one line the intake prints (intake.cs): `dispatch &lt;payload json&gt;` or `ignore &lt;reason&gt;`.</summary>
public static class IntakeLine
{
    /// <summary>Renders the answer. The payload keeps the field order of intake.cs and the issue is a JSON number.</summary>
    public static string Render(IntakeAnswer answer)
    {
        ArgumentNullException.ThrowIfNull(answer);
        if (answer.Dispatch is not { } p)
        {
            return "ignore " + answer.IgnoreReason;
        }

        var payload = new JsonObject
        {
            ["event"] = p.Event,
            ["action"] = p.Action,
            ["target"] = p.Target,
            ["issue"] = p.Issue,
            ["sender"] = p.Sender,
            ["delivery"] = p.Delivery,
            ["label"] = p.Label,
        };
        return "dispatch " + payload.ToJsonString();
    }
}
