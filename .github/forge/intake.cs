#!/usr/bin/env dotnet
// Intake decision logic (docs/intake-spec.md, ADR-0015). Run by the intake workflow; testable without GitHub.
// A .NET 10 file-based app (ADR-0034): `dotnet run intake.cs`, no project file.
//
// It turns one issue event of a target into one dispatch for the engine, or into nothing.
// It is an early filter, never the security boundary: the orchestrator holds the only allowlist (FORGE_ALLOWED_TARGETS,
// ADR-0032) and re-checks the sender and the approval policy. It never reads issue titles, bodies or comment text, and
// never echoes its inputs.
//
// Inputs (environment), see the spec for their GitHub sources:
//   EVENT_NAME ACTION REPO SENDER SENDER_TYPE ISSUE IS_PR LABEL ISSUE_LABELS BOT_LOGIN DELIVERY
// Send also needs: ENGINE_REPO DISPATCH_TOKEN
//
//   Intake.Decide(env)         returns one line: "dispatch <payload json>" or "ignore <reason>". Never throws.
//   Intake.Send(payload, env)  dispatches the payload to ENGINE_REPO. Throws ForgeError on any failure.
//
// Command line (the workflow): ISSUE_LABELS is read from LABELS_JSON (a JSON list of label names). Prints the decision
// and dispatches when it is a dispatch.
//
// Base class library only. `gh` is an external tool.
#:property PublishAot=false
#:property InvariantGlobalization=true
#:property ImplicitUsings=enable
#:property AnalysisLevel=latest

using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

#if FORGE_TEST
if (args.Length > 0 && args[0] == "--test")
    return TestHook.Serve();
#endif

return Intake.Run();

sealed class ForgeError(string message) : Exception(message);

static class Intake
{
    // The labels a person adds to act on a request: start it, approve its plan, say the questions are answered, or
    // continue from the stage that stopped (ADR-0033).
    static readonly string[] Labels = ["forge", "ready-for-dev", "clarified", "retry"];
    static readonly string[] OnARequest = ["clarified", "retry"];   // these count only on an issue labeled `forge`

    static bool Full(string pattern, string s) => Regex.IsMatch(s, @"\A(?:" + pattern + @")\z", RegexOptions.CultureInvariant);

    static string Get(IReadOnlyDictionary<string, string> env, string key) => env.TryGetValue(key, out var v) ? v : "";

    public static string Decide(IReadOnlyDictionary<string, string> env)
    {
        string G(string k) => Get(env, k);
        var ev = $"{G("EVENT_NAME")}/{G("ACTION")}";
        // Labels are the only trigger (ADR-0029): a comment never starts anything, so the target runs no workflow for it.
        if (ev != "issues/labeled")
            return "ignore event not handled";

        // Loop prevention: nothing the engine's own bot does may start a stage.
        string sender = G("SENDER").ToLowerInvariant(), bot = G("BOT_LOGIN").ToLowerInvariant();
        if (G("SENDER_TYPE") == "Bot" || sender.EndsWith("[bot]", StringComparison.Ordinal) || (bot != "" && sender == bot))
            return "ignore sender is a bot";

        // No allowlist here (ADR-0032): the orchestrator checks FORGE_ALLOWED_TARGETS before it creates any credential.
        var repo = G("REPO");
        if (!Full(@"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", repo))
            return "ignore malformed target";

        if (!Full(@"[A-Za-z0-9-]+(\[bot\])?", G("SENDER")))
            return "ignore malformed sender";
        if (!Full("[1-9][0-9]*", G("ISSUE")))
            return "ignore malformed issue number";
        if (G("IS_PR") == "true")
            return "ignore pull request";

        var label = G("LABEL");
        if (!Labels.Contains(label))
            return "ignore label not handled";
        // `clarified` and `retry` count only on a request: the label `forge` itself, matched by whole line.
        if (OnARequest.Contains(label) && !G("ISSUE_LABELS").Split('\n').Contains("forge"))
            return "ignore label is not on a request";

        // Exactly the contract of the dispatch payload. The issue is a JSON number; a number too large for one is
        // malformed.
        if (!long.TryParse(G("ISSUE"), out var issue))
            return "ignore malformed issue number";
        var payload = new JsonObject
        {
            ["event"] = G("EVENT_NAME"), ["action"] = G("ACTION"), ["target"] = repo, ["issue"] = issue,
            ["sender"] = G("SENDER"), ["delivery"] = G("DELIVERY"), ["label"] = label,
        };
        return "dispatch " + payload.ToJsonString();
    }

    /// <summary>Like Python's str.splitlines: no trailing empty line.</summary>
    static string[] SplitLines(string s)
    {
        if (s == "") return [];
        var parts = Regex.Split(s, @"\r\n|[\n\r\v\f\x1c\x1d\x1e\x85  ]");
        return parts[^1] == "" ? parts[..^1] : parts;
    }

    /// <summary>GitHub's answer, safe to print: the `HTTP &lt;code&gt;: &lt;message&gt;` line, without the token,
    /// short, printable only.</summary>
    static string GhError(string stderr, string token)
    {
        var all = SplitLines(stderr ?? "");
        var lines = all.Where(l => l.StartsWith("HTTP ", StringComparison.Ordinal)).ToArray();
        if (lines.Length == 0) lines = all.Take(1).ToArray();
        var text = lines.Length > 0 ? lines[0] : "no answer";
        if (token != "") text = text.Replace(token, "***");
        text = Regex.Replace(text, "[^ -~]", "");
        return text.Length > 200 ? text[..200] : text;
    }

    static (int Code, string Stderr) Post(string path, string body, IReadOnlyDictionary<string, string> env, string token)
    {
        var psi = new ProcessStartInfo("gh")
        {
            RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true,
            UseShellExecute = false, StandardInputEncoding = new UTF8Encoding(false),
            StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8,
        };
        foreach (var a in new[] { "api", "-X", "POST", $"repos/{env["ENGINE_REPO"]}/{path}", "--input", "-" })
            psi.ArgumentList.Add(a);
        // The token is set explicitly, so a missing one never falls back to the ambient GH_TOKEN.
        psi.Environment.Clear();
        foreach (var (k, v) in env) psi.Environment[k] = v;
        psi.Environment["GH_TOKEN"] = token;
        using var p = Process.Start(psi) ?? throw new ForgeError("could not start gh");
        var stdout = p.StandardOutput.ReadToEndAsync();
        var stderr = p.StandardError.ReadToEndAsync();
        p.StandardInput.Write(body);
        p.StandardInput.Close();
        p.WaitForExit();
        _ = stdout.Result;
        return (p.ExitCode, stderr.Result);
    }

    /// <summary>Starts the orchestrator with workflow_dispatch (ADR-0031), which needs only Actions: write on the
    /// engine, not the Contents: write of repository_dispatch. The orchestrator re-checks the label event on the issue
    /// itself.
    ///
    /// A token made for the older intake has Contents: write but not Actions: write, and GitHub refuses it with 403.
    /// Then the same event goes as repository_dispatch, which the orchestrator still accepts, with a warning to fix the
    /// token.</summary>
    public static void Send(string payload, IReadOnlyDictionary<string, string> env)
    {
        var token = Get(env, "DISPATCH_TOKEN");
        if (token == "")
            throw new ForgeError("no dispatch token");
        var p = JsonNode.Parse(payload)!.AsObject();
        var inputs = new JsonObject
        {
            ["target"] = p["target"]!.GetValue<string>(), ["issue"] = p["issue"]!.ToJsonString(),
            ["label"] = p["label"]!.GetValue<string>(), ["sender"] = p["sender"]!.GetValue<string>(),
            ["delivery"] = p["delivery"]!.GetValue<string>(),
        };
        var branch = Get(env, "ENGINE_BRANCH");
        var body = new JsonObject { ["ref"] = branch == "" ? "main" : branch, ["inputs"] = inputs }.ToJsonString();
        var r = Post("actions/workflows/forge-orchestrator.yml/dispatches", body, env, token);
        if (r.Code == 0)
            return;
        var first = GhError(r.Stderr, token);
        if (!first.StartsWith("HTTP 403", StringComparison.Ordinal))
            throw new ForgeError($"dispatch failed: {first}");
        Console.WriteLine($"::warning::workflow_dispatch refused ({first}). The dispatch token needs Actions: write on " +
                          $"{env["ENGINE_REPO"]} (ADR-0031); sending repository_dispatch, which needs Contents: write, instead.");
        var legacy = new JsonObject { ["event_type"] = "forge", ["client_payload"] = p.DeepClone() }.ToJsonString();
        r = Post("dispatches", legacy, env, token);
        if (r.Code != 0)
            throw new ForgeError($"dispatch failed: {first}; repository_dispatch: {GhError(r.Stderr, token)}");
    }

    public static Dictionary<string, string> ProcessEnv()
    {
        var env = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (System.Collections.DictionaryEntry e in Environment.GetEnvironmentVariables())
            env[(string)e.Key] = (string?)e.Value ?? "";
        return env;
    }

    public static int Run()
    {
        var env = ProcessEnv();
        env["BOT_LOGIN"] = "";  // the App's bot is always type Bot, which Decide already ignores
        var labelsJson = Get(env, "LABELS_JSON");
        var labels = JsonSerializer.Deserialize(labelsJson == "" ? "[]" : labelsJson, IntakeJson.Default.StringArray) ?? [];
        env["ISSUE_LABELS"] = string.Join("\n", labels);
        var result = Decide(env);
        Console.WriteLine(result);
        if (result.Split(' ', 2)[0] == "dispatch")
        {
            try
            {
                Send(result["dispatch ".Length..], env);
            }
            catch (ForgeError e)
            {
                Console.Error.WriteLine(e.Message);
                return 1;
            }
            Console.WriteLine("dispatched");
        }
        return 0;
    }
}

[System.Text.Json.Serialization.JsonSerializable(typeof(string[]))]
partial class IntakeJson : System.Text.Json.Serialization.JsonSerializerContext;

#if FORGE_TEST
/// <summary>Built only by the tests (-p:DefineConstants=FORGE_TEST): one JSON request per stdin line, one JSON answer
/// per stdout line, so the Python tests can call Decide and Send directly.</summary>
static class TestHook
{
    public static int Serve()
    {
        string? line;
        while ((line = Console.In.ReadLine()) != null)
        {
            var req = JsonNode.Parse(line)!.AsObject();
            var env = req["env"]!.AsObject().ToDictionary(kv => kv.Key, kv => kv.Value!.GetValue<string>());
            JsonObject answer;
            try
            {
                answer = req["fn"]!.GetValue<string>() switch
                {
                    "decide" => new JsonObject { ["ok"] = Intake.Decide(env) },
                    "send" => Do(() => Intake.Send(req["payload"]!.GetValue<string>(), env)),
                    var fn => throw new ArgumentException($"unknown fn {fn}"),
                };
            }
            catch (ForgeError e)
            {
                answer = new JsonObject { ["error"] = e.Message };
            }
            // Send may print a warning on stdout: the answer goes on its own line, marked.
            Console.Out.WriteLine("@@" + answer.ToJsonString());
            Console.Out.Flush();
        }
        return 0;
    }

    static JsonObject Do(Action a)
    {
        a();
        return new JsonObject { ["ok"] = null };
    }
}
#endif
