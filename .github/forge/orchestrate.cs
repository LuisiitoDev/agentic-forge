#!/usr/bin/env dotnet
// Agentic Forge orchestrator. Deterministic routing: no model is involved here.
// A .NET 10 file-based app (ADR-0034): `dotnet run orchestrate.cs`, no project file.
//
// Two kinds of events are handled (see .github/workflows/forge-orchestrator.yml):
//   human  - a dispatch from the intake workflow: a human labeled a request issue
//   agent  - a forge-* agent workflow finished: read its result and decide the next stage
// The workflow only receives human events. With FORGE_AWAIT=1 the script then waits for each agent it dispatches
// and handles the result itself, as an `agent` event, until a human gate or a failure ends the chain (ADR-0018).
// GitHub does not deliver `workflow_run` for runs started with the workflow token, so there is no agent event.
//
// Authority rules (ADR-0008): only a human with write access may start or approve. Events caused by bots never
// do. Agents never name labels; this script maps their `status` to labels and to the next stage.
//
// Required environment (set by the workflow):
//   FORGE_KIND            human | agent | resume
//   TARGET, ISSUE         the request: owner/name and issue number (already validated)
//   TARGET_TOKEN          GitHub App installation token scoped to TARGET only
//   ENGINE_TOKEN          the workflow's own token, used only to dispatch agent workflows
//   ENGINE_REPO, ENGINE_REF   this repository and the ref this run was started on (the default branch for a human
//                             event; a resume keeps the ref of the run that handed off)
//   FORGE_BOT_LOGIN       login of the App's bot; only its comments are trusted results
//   RUN_URL               link to this orchestrator run, for comments
// Optional policy (engine configuration, never read from the target):
//   FORGE_ALLOW_SELF_APPROVAL   "true" lets the person who opened a request approve its plan. Default: false
//   FORGE_SENSITIVE_PATHS       path prefixes, comma or newline separated. A plan that touches one needs an
//                               approver with the admin or maintain role. Default: none
// human:  P_EVENT, P_ACTION, P_SENDER, P_LABEL
// agent:  AGENT (ba|planner|coder|reviewer), CONCLUSION, RUN_STARTED_AT (set by the wait; the tests set them)
// resume: P_AGENT, P_SINCE, P_STAGES, P_WAITED (a wait handed off by an earlier run when its token ran out, ADR-0028)
// Waiting for agent runs (ADR-0018), all optional:
//   FORGE_AWAIT          "1" turns the wait on. Default: off
//   AWAIT_INTERVAL       seconds between polls. Default: 20
//   AWAIT_FIND_TRIES     polls to find the dispatched run before giving up. Default: 9
//   AWAIT_MAX            seconds to wait for one agent run to complete. Default: 5400
//   FORGE_MAX_STAGES     agent runs awaited in one orchestration. Default: 12
//   FORGE_TOKEN_BUDGET   seconds since the script started after which it hands the wait off to a new orchestrator
//                        run (ADR-0028). The target token is a GitHub App installation token and expires after one
//                        hour, so it must still be valid then. Default: 3300
//   FORGE_NOW            the dispatch time (ISO 8601 UTC), for the tests. Default: the clock
//
// Base class library only. `gh` is an external tool.
#:property PublishAot=false
#:property InvariantGlobalization=true
#:property ImplicitUsings=enable
#:property AnalysisLevel=latest

using System.Diagnostics;
using System.Globalization;
using System.Numerics;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

#if FORGE_TEST
if (args.Length > 0 && args[0] == "--test")
    return TestHook.Serve();
#endif

return Orchestrator.Run();

/// <summary>An expected failure: a `gh` call that failed, or a value that cannot be read. Fail closed.</summary>
sealed class ForgeError(string message) : Exception(message);

/// <summary>An issue or pull request comment, as GitHub returns it.</summary>
sealed record Comment(string Body, string CreatedAt, string Login);

// ---------------------------------------------------------------- reading the agents' result comments
static class Results
{
    static bool Starts(string line, string pattern) => Regex.IsMatch(line, @"\A(?:" + pattern + ")");

    static string Uncomment(string v) => Regex.Replace(v, @"\s+#.*$", "");

    /// <summary>The lines of the first ```yaml fence of a comment body.</summary>
    public static List<string> YamlBlock(string body)
    {
        var output = new List<string>();
        var inside = false;
        foreach (var line in body.Split('\n'))
        {
            if (line.StartsWith("```yaml", StringComparison.Ordinal))
            {
                inside = true;
                continue;
            }
            if (line.StartsWith("```", StringComparison.Ordinal))
            {
                if (inside) break;
                continue;
            }
            if (inside) output.Add(line);
        }
        return output;
    }

    /// <summary>Flat `key: value  # comment` scalar. Empty if absent.</summary>
    public static string YamlField(List<string> lines, string key)
    {
        foreach (var line in lines)
        {
            if (!line.StartsWith(key + ":", StringComparison.Ordinal)) continue;
            var v = Regex.Replace(line, @"\A" + Regex.Escape(key) + @":\s*", "");
            v = Uncomment(v);
            return Regex.Replace(v, "^\"|\"$", "");
        }
        return "";
    }

    /// <summary>`parent:` then an indented `key: value` scalar.</summary>
    public static string YamlNested(List<string> lines, string parent, string key)
    {
        var inParent = false;
        foreach (var line in lines)
        {
            if (Starts(line, Regex.Escape(parent) + @":\s*$"))
            {
                inParent = true;
                continue;
            }
            if (inParent && Starts(line, @"[^\s]"))
                inParent = false;
            if (inParent && Starts(line, @"\s+" + Regex.Escape(key) + ":"))
            {
                var v = Regex.Replace(line, @"\A\s+" + Regex.Escape(key) + @":\s*", "");
                return Uncomment(v);
            }
        }
        return "";
    }

    static string Scalar(string v)
    {
        v = Uncomment(v).Trim();
        if (v.Length >= 2 && v[0] == v[^1] && (v[0] == '"' || v[0] == '\''))
            v = v[1..^1];
        return v;
    }

    /// <summary>`key:` then a block list (`  - a`), or a flow list (`key: [a, b]`). Empty when the key is absent.
    /// Null when the key is there but its value is neither: the caller must treat that as unreadable, never as an
    /// empty list.</summary>
    public static List<string>? YamlList(List<string> lines, string key)
    {
        var output = new List<string>();
        var inside = false;
        foreach (var line in lines)
        {
            var m = Regex.Match(line, @"\A" + Regex.Escape(key) + ":(.*)$");
            if (m.Success && !inside)
            {
                var rest = Uncomment(m.Groups[1].Value).Trim();
                if (rest == "")
                {
                    inside = true;
                    continue;
                }
                if (rest.StartsWith('[') && rest.EndsWith(']'))
                {
                    var body = rest[1..^1].Trim();
                    return body == "" ? [] : body.Split(',').Select(Scalar).ToList();
                }
                return null;
            }
            if (inside && Starts(line, @"\s*-\s"))
            {
                output.Add(Scalar(Regex.Replace(line, @"\A\s*-\s*", "")));
                continue;
            }
            if (inside && Starts(line, @"\s*$"))
                continue;
            if (inside && Starts(line, @"[^\s]"))
                break;
            if (inside)
                return null;
        }
        return output;
    }

    public static string Status(Comment res) => YamlField(YamlBlock(res.Body), "status");

    public static string Tasks(Comment res, string key) => YamlNested(YamlBlock(res.Body), "tasks", key);

    public static BigInteger AsCount(string value) =>
        Regex.IsMatch(value ?? "", @"\A[0-9]+\z") ? BigInteger.Parse(value!, CultureInfo.InvariantCulture) : 0;

    /// <summary>True when the agent's latest result is at least as new as the run that just finished.</summary>
    public static bool Fresh(string createdAt, string runStartedAt) => string.CompareOrdinal(createdAt, runStartedAt) >= 0;
}

// ---------------------------------------------------------------- path rules
static class Paths
{
    /// <summary>Lowercase, no leading ./ or /, no trailing /. Case-insensitive on purpose: stricter, and safe on any
    /// filesystem.</summary>
    public static string NormPath(string p)
    {
        p = p.ToLowerInvariant();
        if (p.StartsWith("./", StringComparison.Ordinal)) p = p[2..];
        if (p.StartsWith('/')) p = p[1..];
        if (p.EndsWith('/')) p = p[..^1];
        return p;
    }

    static bool Climbs(string normalized) => $"/{normalized}/".Contains("/../", StringComparison.Ordinal);

    static bool Under(string n, string prefix) => n == prefix || n.StartsWith(prefix + "/", StringComparison.Ordinal);

    /// <summary>The paths under a sensitive prefix. A path with `..` is a hit, because it could point outside the
    /// prefix it appears to be under. Matches whole path segments: `infra/` does not match `infra-docs/x`.</summary>
    public static List<string> SensitiveHits(IEnumerable<string> paths, string sensitive)
    {
        var prefixes = sensitive.Replace(",", "\n").Split('\n')
            .Select(s => NormPath(Regex.Replace(s, @"\s+", ""))).Where(n => n != "").ToList();
        var hits = new List<string>();
        foreach (var p in paths)
        {
            if (string.IsNullOrEmpty(p)) continue;
            var n = NormPath(p);
            if (Climbs(n) || prefixes.Any(s => Under(n, s)))
                hits.Add(p);
        }
        return hits;
    }

    public static string NormScope(string p)
    {
        p = p.Trim();
        if (p.StartsWith("./", StringComparison.Ordinal)) p = p[2..];
        return p.TrimStart('/').TrimEnd('/');
    }

    /// <summary>Files outside the plan directory and outside the paths the approved plan declares (ADR-0030). Same
    /// rule as validate_changes.py: an entry allows itself and what is under it. Case-sensitive on purpose (git paths
    /// are), which is the strict side for an allowlist; SensitiveHits is case-insensitive, the strict side for a
    /// denylist. A path with `..` is always a violation.</summary>
    public static List<string> ScopeViolations(IEnumerable<string> files, string issue, IEnumerable<string> allowed)
    {
        var prefixes = allowed.Where(a => !string.IsNullOrEmpty(a)).Select(NormScope).Where(p => p != "").ToList();
        var bad = new List<string>();
        foreach (var f in files)
        {
            var n = NormScope(f);
            if (Climbs(n))
            {
                bad.Add(f);
                continue;
            }
            if (n.StartsWith($".forge/requests/{issue}/", StringComparison.Ordinal)) continue;
            if (prefixes.Any(p => Under(n, p))) continue;
            bad.Add(f);
        }
        return bad;
    }

    /// <summary>Changed files under a sensitive prefix that the approved plan did not declare (the file itself or a
    /// directory above it). Those were never seen by an admin or maintain approver, so the implementation is not
    /// reviewed.</summary>
    public static List<string> UnapprovedSensitive(IEnumerable<string> changed, IEnumerable<string> declared, string sensitive)
    {
        var covered = SensitiveHits(declared, sensitive).Select(NormPath).ToList();
        var output = new List<string>();
        foreach (var f in SensitiveHits(changed, sensitive))
        {
            var n = NormPath(f);
            if (Climbs(n) || !covered.Any(c => Under(n, c)))
                output.Add(f);
        }
        return output;
    }
}

// ---------------------------------------------------------------- the orchestrator
sealed class Orchestrator
{
    const string Mark = "<!-- forge:orchestrator -->";
    const string TimeFormat = "yyyy'-'MM'-'dd'T'HH':'mm':'ss'Z'";
    static readonly string[] StateLabels = ["needs-clarification", "planning", "spec-review", "needs-review", "blocked"];
    static readonly Dictionary<string, string> AgentTitles =
        new() { ["ba"] = "BA", ["planner"] = "Planner", ["coder"] = "Coder", ["reviewer"] = "Reviewer" };

    readonly Dictionary<string, string> env;
    readonly Stopwatch started = Stopwatch.StartNew();
    readonly string kind, target, issue, targetToken, engineToken, engineRepo, engineRef, bot, runUrl, sensitive;
    readonly bool allowSelfApproval;
    readonly string pEvent, pAction, pSender, pLabel;
    string agent, conclusion, runStartedAt;
    string pendingAgent = "", pendingSince = "";
    readonly long stagesDone;
    long waited;
    TimeSpan waitStarted;

    static void Log(string msg)
    {
        Console.Error.WriteLine($"[forge] {msg}");
        Console.Error.Flush();
    }

    string Env(string key, string fallback = "") => env.TryGetValue(key, out var v) ? v : fallback;

    string Required(string key) =>
        env.TryGetValue(key, out var v) ? v : throw new KeyNotFoundException($"missing environment variable {key}");

    static long Count(string raw) =>
        Regex.IsMatch(raw, @"\A[0-9]*\z") ? (raw == "" ? 0 : long.TryParse(raw, out var n) ? n : long.MaxValue) : 0;

    static int IntEnv(string raw) => int.Parse(raw.Trim(), CultureInfo.InvariantCulture);

    Orchestrator(Dictionary<string, string> e)
    {
        env = e;
        kind = Env("FORGE_KIND");
        target = Required("TARGET");
        issue = Required("ISSUE");
        targetToken = Required("TARGET_TOKEN");
        engineToken = Required("ENGINE_TOKEN");
        engineRepo = Required("ENGINE_REPO");
        engineRef = Required("ENGINE_REF");
        bot = Required("FORGE_BOT_LOGIN");
        runUrl = Required("RUN_URL");
        allowSelfApproval = Env("FORGE_ALLOW_SELF_APPROVAL", "false") == "true";
        sensitive = Env("FORGE_SENSITIVE_PATHS");
        (pEvent, pAction) = (Env("P_EVENT"), Env("P_ACTION"));
        (pSender, pLabel) = (Env("P_SENDER"), Env("P_LABEL"));
        agent = Env("AGENT");
        conclusion = Env("CONCLUSION");
        runStartedAt = Env("RUN_STARTED_AT");
        // A resumed orchestration (ADR-0028) carries on with the wait the previous run handed off.
        stagesDone = Count(Env("P_STAGES"));
        waited = Count(Env("P_WAITED"));
    }

    // ---- GitHub access
    string Gh(string token, string[] args, bool check = true)
    {
        var psi = new ProcessStartInfo("gh")
        {
            RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false,
            StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8,
        };
        foreach (var a in args) psi.ArgumentList.Add(a);
        psi.Environment.Clear();
        foreach (var (k, v) in env) psi.Environment[k] = v;
        psi.Environment["GH_TOKEN"] = token;
        using var p = Process.Start(psi) ?? throw new ForgeError("could not start gh");
        var stdout = p.StandardOutput.ReadToEndAsync();
        var stderr = p.StandardError.ReadToEndAsync();
        p.WaitForExit();
        if (p.ExitCode != 0 && check)
            throw new ForgeError($"gh {string.Join(' ', args.Take(2))} failed ({p.ExitCode}): {stderr.Result.Trim()}");
        return p.ExitCode == 0 ? stdout.Result : "";
    }

    string Tgt(params string[] args) => Gh(targetToken, args);
    string TgtOrEmpty(params string[] args) => Gh(targetToken, args, check: false);
    string Eng(params string[] args) => Gh(engineToken, args);
    string EngOrEmpty(params string[] args) => Gh(engineToken, args, check: false);

    string[] IssueLabels() => Tgt("api", $"repos/{target}/issues/{issue}/labels", "--paginate", "--jq", ".[].name").Split('\n');

    bool HasLabel(string name) => IssueLabels().Contains(name);

    void AddLabel(string name) => Tgt("api", "-X", "POST", $"repos/{target}/issues/{issue}/labels", "-f", $"labels[]={name}");

    void RemoveLabel(string name) =>
        TgtOrEmpty("api", "-X", "DELETE", $"repos/{target}/issues/{issue}/labels/{Uri.EscapeDataString(name)}");

    void PostComment(string text) =>
        Tgt("api", "-X", "POST", $"repos/{target}/issues/{issue}/comments", "-f", $"body={Mark}\n{text}");

    void EnsureLabels()
    {
        foreach (var name in new[] { "forge", "ready-for-dev", "clarified", "retry" }.Concat(StateLabels))
            TgtOrEmpty("api", "-X", "POST", $"repos/{target}/labels", "-f", $"name={name}", "-f", "color=5319e7");
    }

    /// <summary>Exactly one state label at a time.</summary>
    void SetState(string state)
    {
        foreach (var name in StateLabels)
            if (name != state) RemoveLabel(name);
        AddLabel(state);
    }

    void ClearState()
    {
        foreach (var name in StateLabels) RemoveLabel(name);
    }

    // ---- results written by agents
    static string Text(JsonElement o, string key) =>
        o.ValueKind == JsonValueKind.Object && o.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String
            ? v.GetString()! : "";

    List<Comment> CommentsOf(string number)
    {
        var output = Tgt("api", $"repos/{target}/issues/{number}/comments", "--paginate", "--jq", ".[]");
        // `--jq .[]` prints one JSON value after another.
        var reader = new Utf8JsonReader(Encoding.UTF8.GetBytes(output), new JsonReaderOptions { AllowMultipleValues = true });
        var items = new List<Comment>();
        while (reader.Read())
        {
            using var doc = JsonDocument.ParseValue(ref reader);
            var c = doc.RootElement;
            if (c.ValueKind != JsonValueKind.Object || !c.TryGetProperty("created_at", out var at) ||
                at.ValueKind != JsonValueKind.String)
                throw new ForgeError("a comment has no creation time");
            var user = c.TryGetProperty("user", out var u) ? u : default;
            items.Add(new Comment(Text(c, "body"), at.GetString()!, Text(user, "login")));
        }
        return items;
    }

    /// <summary>The latest trusted result comment of an agent, or null. Trusted = authored by the engine's bot and
    /// starting with the agent's result heading (`## BA result: complete`). Results live on the request issue (BA,
    /// first plan) and on the plan pull request (everything after), so both are read.</summary>
    Comment? LatestResult(string name)
    {
        var heading = $"## {AgentTitles.GetValueOrDefault(name, name)} result:";
        return TrustedResults().Where(t => t.Res.Body.StartsWith(heading, StringComparison.Ordinal))
            .Select(t => t.Res).LastOrDefault();
    }

    /// <summary>(agent, comment) of every trusted result of any agent, oldest first.</summary>
    List<(string Agent, Comment Res)> TrustedResults()
    {
        var pr = PlanPr();
        var comments = CommentsOf(issue);
        if (pr != "") comments.AddRange(CommentsOf(pr));
        var found = new List<(string, Comment)>();
        foreach (var c in comments)
        {
            var m = Regex.Match(c.Body, @"\A## (BA|Planner|Coder|Reviewer) result:");
            if (m.Success && c.Login == bot)
                found.Add((m.Groups[1].Value.ToLowerInvariant(), c));
        }
        return found.OrderBy(t => t.Item2.CreatedAt, StringComparer.Ordinal).ToList();   // stable, like Python's sort
    }

    string PlanPr()
    {
        var owner = target.Split('/')[0];
        return Tgt("api", $"repos/{target}/pulls?head={owner}:forge/issue-{issue}&state=open", "--jq",
                   ".[0].number // empty").Trim();
    }

    // ---- dispatching agents
    /// <summary>Runs the agent's workflow, `forge-&lt;agent&gt;-claude.yml` (Claude Code inside AWF, ADR-0022).
    /// `thread` is where the agent posts its result: the request issue before the plan pull request exists, the plan
    /// pull request after.</summary>
    void Dispatch(string wf, string thread, params string[] extra)
    {
        Log($"dispatch {wf} for {target}#{issue}, result on #{thread}");
        Eng([
            "workflow", "run", $"{wf}-claude.yml", "--repo", engineRepo, "--ref", engineRef,
            "-f", $"target={target}", "-f", $"issue={issue}", "-f", $"thread={thread}",
            "-f", $"target_repo_name={target.Split('/')[^1]}", .. extra,
        ]);
        // Remember it: with FORGE_AWAIT the orchestrator waits for this run (see Drive).
        pendingAgent = wf.StartsWith("forge-", StringComparison.Ordinal) ? wf["forge-".Length..] : wf;
        var now = Env("FORGE_NOW");
        pendingSince = now != "" ? now : DateTime.UtcNow.ToString(TimeFormat, CultureInfo.InvariantCulture);
    }

    void DispatchOnPr(string wf, string pr) => Dispatch(wf, pr, "-f", $"pr={pr}", "-f", $"ref=forge/issue-{issue}");

    void FailStage(string reason)
    {
        Log($"blocked: {reason}");
        SetState("blocked");
        PostComment($"**Blocked.** {reason}\n\nSee the orchestrator run: {runUrl}\n\n" +
                    "Fix the cause, then add the label `retry` to continue from the stage that stopped, or remove " +
                    "and add `forge` to start over.");
    }

    void Refuse(string reason)
    {
        Log($"refused: {reason}");
        RemoveLabel("ready-for-dev");
        PostComment($"**Not approved.** {reason}");
    }

    // ---- authority (ADR-0011)
    /// <summary>A human (not a bot) with write access to the target. Checked here, never taken from the payload's
    /// claims.</summary>
    bool RequireHumanWriter(string user)
    {
        if (user == "")
        {
            Log("no sender");
            return false;
        }
        string type;
        try
        {
            type = Tgt("api", $"users/{user}", "--jq", ".type").Trim();
        }
        catch (ForgeError)
        {
            Log($"cannot resolve {user}");
            return false;
        }
        if (type != "User")
        {
            Log($"{user} is a {type}, not a human");
            return false;
        }
        string perm;
        try
        {
            perm = Tgt("api", $"repos/{target}/collaborators/{user}/permission", "--jq", ".permission").Trim();
        }
        catch (ForgeError)
        {
            Log($"no permission for {user}");
            return false;
        }
        if (perm is "admin" or "write")
            return true;
        Log($"{user} has {perm} access, write is required");
        return false;
    }

    // ---- approval policy (ADR-0012)
    string Requester() => TgtOrEmpty("api", $"repos/{target}/issues/{issue}", "--jq", ".user.login").Trim();

    string ApproverRole(string user) =>
        TgtOrEmpty("api", $"repos/{target}/collaborators/{user}/permission", "--jq", ".role_name").Trim();

    List<string> PrFiles(string pr) =>
        Tgt("api", $"repos/{target}/pulls/{pr}/files", "--paginate", "--jq", ".[].filename")
            .Split('\n').Where(f => f != "").ToList();

    /// <summary>Every path the plan declares plus every file changed on the plan branch. The wider of the two, so a
    /// plan cannot hide a path by leaving it out of its own list.</summary>
    List<string> PlanPaths(Comment plan, string pr) =>
        DeclaredPaths(plan).Concat(PrFiles(pr)).Distinct().Order(StringComparer.Ordinal).ToList();

    /// <summary>The `paths` the plan lists. ForgeError when the list is there but cannot be read: fail closed.</summary>
    static List<string> DeclaredPaths(Comment plan) =>
        Results.YamlList(Results.YamlBlock(plan.Body), "paths") ?? throw new ForgeError("the plan's paths list cannot be read");

    // ---- scope gate before review
    /// <summary>The paths of the approved plan (the latest Planner result): the Coder's whole scope (ADR-0030). The
    /// target needs no configuration. ForgeError when there is no plan or its list cannot be read.</summary>
    List<string> AllowedPaths() => DeclaredPaths(LatestResult("planner") ?? throw new ForgeError("no planner result"));

    void StartReview(string pr)
    {
        List<string> files, declared;
        try
        {
            files = PrFiles(pr);
        }
        catch (ForgeError)
        {
            FailStage("Could not list the files the implementation changed, so it is not reviewed.");
            return;
        }
        try
        {
            declared = AllowedPaths();
        }
        catch (Exception e) when (e is ForgeError or JsonException)
        {
            FailStage("Could not read the paths of the approved plan, so the implementation is not reviewed.");
            return;
        }
        var bad = Paths.ScopeViolations(files, issue, declared);
        if (bad.Count > 0)
        {
            var listing = string.Join("\n", bad.Select(f => $"- `{f}`"));
            FailStage("The implementation changed files outside the paths the approved plan declares " +
                      $"(`paths` of the Planner result):\n\n{listing}");
            return;
        }
        // Sensitive paths were checked against the plan at approval. Check them again against what the Coder really
        // changed: a plan may declare `src/` while `src/auth/` is sensitive, and no admin or maintain approver saw that.
        var hidden = sensitive != "" ? Paths.UnapprovedSensitive(files, declared, sensitive) : [];
        if (hidden.Count > 0)
        {
            var listing = string.Join("\n", hidden.Take(10).Select(f => $"- `{f}`"));
            FailStage("The implementation changed sensitive paths that the approved plan did not declare, so " +
                      "no admin or maintain approver saw them. Replan with these paths and approve again:" +
                      $"\n\n{listing}");
            return;
        }
        Dispatch("forge-reviewer", pr, "-f", $"pr={pr}", "-f", $"ref=forge/issue-{issue}");
    }

    // ---- human events
    void StartRequest()
    {
        if (!HasLabel("forge"))
        {
            Log("forge label is not on the issue any more");
            return;
        }
        if (new[] { "needs-clarification", "planning", "spec-review", "needs-review" }.Any(HasLabel))
        {
            Log("request already in progress");
            return;
        }
        EnsureLabels();
        ClearState();
        Dispatch("forge-ba", issue);
    }

    void Approve()
    {
        if (!HasLabel("spec-review"))
        {
            Refuse("The plan is not awaiting approval.");
            return;
        }

        // Two people per change: whoever opened the request may not approve its plan, unless the engine allows it.
        if (!allowSelfApproval)
        {
            var req = Requester();
            if (req == "")
            {
                Refuse("Could not tell who opened this request, so the approval is denied.");
                return;
            }
            if (req.ToLowerInvariant() == pSender.ToLowerInvariant())
            {
                Refuse("You opened this request, so another person with write access must approve the plan.");
                return;
            }
        }

        var pr = PlanPr();
        if (pr == "")
        {
            Refuse($"No open plan pull request was found for branch `forge/issue-{issue}`.");
            return;
        }
        var plan = LatestResult("planner");
        if (plan is null)
        {
            Refuse("No planner result was found.");
            return;
        }
        if (Results.Status(plan) != "ready-for-review")
        {
            Refuse("The latest plan is not ready for review.");
            return;
        }

        // Sensitive paths need a stronger approver. Fails closed: if the paths or the role cannot be read, deny.
        if (sensitive != "")
        {
            List<string> paths;
            try
            {
                paths = PlanPaths(plan, pr);
            }
            catch (ForgeError)
            {
                Refuse("Could not list the files this plan changes, so the approval is denied.");
                return;
            }
            var hits = Paths.SensitiveHits(paths, sensitive);
            if (hits.Count > 0)
            {
                var role = ApproverRole(pSender);
                if (role is not ("admin" or "maintain"))
                {
                    var listing = string.Join("\n", hits.Take(10).Select(h => $"- `{h}`"));
                    Refuse("This plan touches sensitive paths, so it must be approved by someone with the admin " +
                           $"or maintain role (you have: `{(role == "" ? "unknown" : role)}`):\n\n{listing}");
                    return;
                }
            }
        }

        // The plan's paths are the Coder's whole scope (ADR-0030): a plan that declares none, or none that can be
        // read, cannot be implemented, so it is not approved.
        List<string> declared;
        try
        {
            declared = DeclaredPaths(plan);
        }
        catch (ForgeError)
        {
            declared = [];
        }
        if (!declared.Any(p => p.Trim() != ""))
        {
            Refuse("The plan declares no `paths`, and the Coder may change only the paths the approved plan " +
                   "declares. Ask for a replan that lists them.");
            return;
        }

        var app = Results.AsCount(Results.Tasks(plan, "app"));
        // The engine has no infrastructure agent (ADR-0023): a plan that still lists infrastructure tasks is not run.
        var infra = Results.AsCount(Results.Tasks(plan, "infra"));
        if (infra > 0)
        {
            Refuse($"This plan has infrastructure tasks (`tasks.infra: {infra}`), and the engine does not run " +
                   "infrastructure work: a person does it. Ask for a replan without them.");
            return;
        }
        RemoveLabel("spec-review");
        if (app > 0)
            DispatchOnPr("forge-coder", pr);
        else
            FailStage("The plan has no application tasks.");
    }

    void ResumeAfterClarification()
    {
        if (!HasLabel("needs-clarification"))
        {
            Log("not waiting for clarification");
            return;
        }
        Comment? ba = LatestResult("ba"), planner = LatestResult("planner");
        var next = "ba";
        if (planner is not null && (ba is null || string.CompareOrdinal(planner.CreatedAt, ba.CreatedAt) > 0))
            next = "planner";
        RemoveLabel("needs-clarification");
        if (next == "planner")
        {
            SetState("planning");
            var pr = PlanPr();
            if (pr != "")
                DispatchOnPr("forge-planner", pr);
            else
                Dispatch("forge-planner", issue);
        }
        else
        {
            Dispatch("forge-ba", issue);
        }
    }

    /// <summary>ADR-0031: the payload's sender and label are claims of whoever holds a dispatch token. Act only when
    /// the issue's own events show that sender added that label last, and the label is still on the issue.</summary>
    bool LabelEventConfirmed()
    {
        if (pLabel == "" || !HasLabel(pLabel))
            return false;
        var flt = $"[.[] | select(.event == \"labeled\" and .label.name == \"{pLabel}\")] | last | .actor.login // empty";
        string output;
        try
        {
            output = Tgt("api", $"repos/{target}/issues/{issue}/events", "--paginate", "--jq", flt);
        }
        catch (ForgeError)
        {
            return false;
        }
        var actors = output.Split('\n').Select(l => l.Trim()).Where(l => l != "").ToList();
        return actors.Count > 0 && actors[^1].ToLowerInvariant() == pSender.ToLowerInvariant();
    }

    // ---- retry (ADR-0033)
    /// <summary>Runs one stage again, with the arguments that stage has at this point of the request.</summary>
    void Launch(string stage)
    {
        var pr = PlanPr();
        switch (stage)
        {
            case "ba":
                ClearState();
                Dispatch("forge-ba", issue);
                break;
            case "planner":
                RemoveLabel("ready-for-dev");      // a new plan needs a new approval
                SetState("planning");
                if (pr != "")
                    DispatchOnPr("forge-planner", pr);
                else
                    Dispatch("forge-planner", issue);
                break;
            case "coder":
                // The Coder runs only for a plan a person approved: `ready-for-dev` is still on the issue.
                if (pr == "" || !HasLabel("ready-for-dev"))
                {
                    SetState("spec-review");
                    return;
                }
                ClearState();
                DispatchOnPr("forge-coder", pr);
                break;
            default:
                if (pr == "")
                {
                    FailStage("There is no plan pull request to review.");
                    return;
                }
                ClearState();
                StartReview(pr);
                break;
        }
    }

    static readonly Dictionary<string, string> Next = new()
    {
        ["ba/complete"] = "planner", ["planner/ready-for-review"] = "coder", ["coder/ready-for-review"] = "reviewer",
        ["reviewer/changes-requested"] = "planner",
    };

    /// <summary>Continues a blocked request from the stage that stopped, decided only by the trusted results: the
    /// newest one says what finished, so the next stage runs; a `blocked` result, or none for a stage, runs that stage
    /// again.</summary>
    void Retry()
    {
        RemoveLabel("retry");      // a signal, consumed at once
        if (!HasLabel("blocked"))
        {
            Log("retry ignored: the request is not blocked");
            return;
        }
        var results = TrustedResults();
        if (results.Count == 0)
        {
            Launch("ba");
            return;
        }
        var (last, res) = results[^1];
        var status = Results.Status(res);
        var key = $"{last}/{status}";
        if (status == "blocked")
            Launch(last);
        else if (Next.TryGetValue(key, out var stage))
            Launch(stage);
        else if (key == "reviewer/pass")
            SetState("needs-review");
        else if (status == "needs-clarification")
            SetState("needs-clarification");
        else
            FailStage($"The latest result is `{last}/{(status == "" ? "unknown" : status)}`, so there is no stage to continue from.");
    }

    void HandleHuman()
    {
        var ev = $"{pEvent}/{pAction}";
        if (ev != "issues/labeled" || pLabel is not ("forge" or "ready-for-dev" or "clarified" or "retry"))
        {
            Log("ignored: only the labels forge, ready-for-dev, clarified and retry are human events");
            return;
        }
        if (!LabelEventConfirmed())
        {
            Log("ignored: the issue does not show this sender adding this label");
            return;
        }
        if (!RequireHumanWriter(pSender))
        {
            Log("ignored: sender is not an authorized human");
            return;
        }
        switch (pLabel)
        {
            case "forge":
                StartRequest();
                break;
            case "ready-for-dev":
                Approve();
                break;
            case "clarified":
                // A signal, not a state: consumed at once, so the next answer can add it again.
                RemoveLabel("clarified");
                ResumeAfterClarification();
                break;
            case "retry":
                Retry();
                break;
        }
    }

    // ---- agent results
    void HandleAgent()
    {
        if (conclusion != "success")
        {
            FailStage($"The `{agent}` run ended with `{conclusion}`.");
            return;
        }
        var res = LatestResult(agent);
        if (res is null || !Results.Fresh(res.CreatedAt, runStartedAt))
        {
            FailStage($"The `{agent}` run produced no result comment.");
            return;
        }
        var status = Results.Status(res);
        Log($"{agent} -> {status}");
        switch ($"{agent}/{status}")
        {
            case "ba/complete":
                SetState("planning");
                Dispatch("forge-planner", issue);
                break;
            case "planner/ready-for-review":
                if (PlanPr() == "")
                {
                    FailStage($"The planner reported a plan but no pull request exists for `forge/issue-{issue}`.");
                    return;
                }
                RemoveLabel("ready-for-dev");
                SetState("spec-review");
                break;
            case "coder/ready-for-review":
                StartReview(PlanPr());
                break;
            case "reviewer/pass":
                SetState("needs-review");
                break;
            case "reviewer/changes-requested":
                var pr = PlanPr();
                RemoveLabel("ready-for-dev");
                SetState("planning");
                DispatchOnPr("forge-planner", pr);
                break;
            case "ba/needs-clarification" or "planner/needs-clarification":
                SetState("needs-clarification");
                PostComment("**Questions above.** Answer them in a comment, then add the label `clarified` to continue.");
                break;
            default:
                if (status == "blocked")
                    FailStage($"The `{agent}` agent reported that it is blocked. Its result comment explains why.");
                else
                    FailStage($"The `{agent}` agent reported an unknown status `{status}`.");
                break;
        }
    }

    // ---- waiting for the agent runs (ADR-0018)
    static bool TryTime(string s, out DateTime t) =>
        DateTime.TryParseExact(s, TimeFormat, CultureInfo.InvariantCulture,
                               DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal, out t);

    /// <summary>The run a dispatch started, found by workflow file, creation time and the run-name the agent workflows
    /// set (`forge-&lt;agent&gt;-claude OWNER/REPO#NUMBER`). The title is built from the validated target and issue and a
    /// fixed agent name, and a clock margin covers the difference between the runner's clock and GitHub's.</summary>
    string FindRun(string name, string since)
    {
        if (!(Regex.IsMatch(target, @"\A[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\z") && Regex.IsMatch(issue, @"\A[0-9]+\z") &&
              Regex.IsMatch(name, @"\A[a-z]+\z")))
            return "";
        if (!TryTime(since, out var t))
            return "";
        var margin = t.AddSeconds(-30).ToString(TimeFormat, CultureInfo.InvariantCulture);
        var flt = $"[.workflow_runs[] | select(.display_title == \"forge-{name}-claude {target}#{issue}\" " +
                  $"and .created_at >= \"{margin}\")] | sort_by(.created_at) | last | .id // empty";
        return EngOrEmpty("api", $"repos/{engineRepo}/actions/workflows/forge-{name}-claude.yml/runs" +
                          "?event=workflow_dispatch&per_page=30", "--jq", flt).Trim();
    }

    static void Sleep(double seconds)
    {
        if (seconds > 0) Thread.Sleep(TimeSpan.FromSeconds(seconds));
    }

    /// <summary>0 when the run completed (and sets agent, conclusion, runStartedAt), 1 when no run appeared, 2 when it
    /// did not complete in time, 3 when the token budget ran out first.</summary>
    int AwaitRun(string name, string since)
    {
        var interval = double.Parse(Env("AWAIT_INTERVAL", "20"), CultureInfo.InvariantCulture);
        var start = started.Elapsed;
        var runId = "";
        for (var i = 0; i < IntEnv(Env("AWAIT_FIND_TRIES", "9")); i++)
        {
            runId = FindRun(name, since);
            if (runId != "") break;
            Sleep(interval);
        }
        if (runId == "")
            return 1;
        Log($"waiting for {name} run {runId}");
        string status, result, runStarted;
        while (true)
        {
            var line = EngOrEmpty("api", $"repos/{engineRepo}/actions/runs/{runId}", "--jq",
                                  ".status + \" \" + (.conclusion // \"-\") + \" \" + (.run_started_at // \"-\")").Trim();
            var parts = line.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Concat(["", "", ""]).ToArray();
            (status, result, runStarted) = (parts[0], parts[1], parts[2]);
            if (status == "completed")
                break;
            if (waited + (long)(started.Elapsed - start).TotalSeconds >= IntEnv(Env("AWAIT_MAX", "5400")))
                return 2;
            if ((long)started.Elapsed.TotalSeconds >= TokenBudget(Env("FORGE_TOKEN_BUDGET")))
                return 3;
            Sleep(interval);
        }
        agent = name;
        conclusion = result == "-" ? "" : result;
        runStartedAt = runStarted is "-" or "" ? since : runStarted;
        Log($"{name} run {runId} completed: {(conclusion == "" ? "unknown" : conclusion)}");
        return 0;
    }

    /// <summary>Follows the agents this orchestration dispatched, one after the other, until nothing is pending.</summary>
    void Drive()
    {
        if (Env("FORGE_AWAIT", "0") != "1")
            return;
        long stages = stagesDone, limit = IntEnv(Env("FORGE_MAX_STAGES", "12"));
        while (pendingAgent != "")
        {
            var (name, since) = (pendingAgent, pendingSince);
            pendingAgent = "";
            stages++;
            waitStarted = started.Elapsed;
            if (stages > limit)
            {
                FailStage($"This request went through too many stages in one orchestration (limit {limit}).");
                return;
            }
            switch (AwaitRun(name, since))
            {
                case 0:
                    HandleAgent();
                    break;
                case 1:
                    FailStage($"The `{name}` run did not start: no run titled `forge-{name}-claude " +
                              $"{target}#{issue}` appeared after the dispatch.");
                    return;
                case 2:
                    FailStage($"The `{name}` run did not finish within {Env("AWAIT_MAX", "5400")} seconds.");
                    return;
                default:
                    HandOff(name, since, stages);
                    return;
            }
            waited = 0;
        }
    }

    /// <summary>FORGE_TOKEN_BUDGET in seconds, empty or malformed means the default. Never above 3300: the token lives
    /// an hour, and a larger value would let it expire before the hand-off.</summary>
    public static long TokenBudget(string raw)
    {
        raw = (raw ?? "").Trim();
        if (!Regex.IsMatch(raw, @"\A[0-9]+\z")) return 3300;
        return long.TryParse(raw, out var n) ? Math.Min(n, 3300) : 3300;
    }

    /// <summary>The target token is about to expire while an agent still runs (ADR-0028). A new orchestrator run gets
    /// a fresh token and carries on with the same wait: same agent, same dispatch time, the stages and seconds already
    /// spent, so AWAIT_MAX and FORGE_MAX_STAGES still bound the whole request.</summary>
    void HandOff(string name, string since, long stages)
    {
        var total = waited + (long)(started.Elapsed - waitStarted).TotalSeconds;
        Log($"handing off the wait for {name} after {total}s");
        try
        {
            Eng("workflow", "run", "forge-orchestrator.yml", "--repo", engineRepo, "--ref", engineRef,
                "-f", $"target={target}", "-f", $"issue={issue}", "-f", $"agent={name}",
                "-f", $"since={since}", "-f", $"stages={stages - 1}", "-f", $"waited={total}");
        }
        catch (ForgeError)
        {
            FailStage($"The `{name}` run was still going when the orchestrator's token was about to expire, and " +
                      $"a new orchestrator run could not be started to keep waiting. See the `{name}` run in the " +
                      "engine's Actions tab, then start the request again.");
        }
    }

    /// <summary>A handed-off wait: no event to handle, only the agent run to keep waiting for.</summary>
    void Resume()
    {
        string name = Env("P_AGENT"), since = Env("P_SINCE");
        if (!AgentTitles.ContainsKey(name) ||
            !Regex.IsMatch(since, @"\A[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\z") ||
            !TryTime(since, out var sinceTime))
        {
            Log("bad resume inputs");
            return;
        }
        (pendingAgent, pendingSince) = (name, since);
        // The carried seconds miss the time between the hand-off and this run's start (queued behind the run that
        // handed off). The wall clock since the dispatch covers it, so AWAIT_MAX stays a bound on the whole wait.
        var now = Env("FORGE_NOW");
        DateTime nowTime;
        if (now == "")
            nowTime = DateTime.UtcNow;
        else if (!TryTime(now, out nowTime))
            throw new FormatException($"FORGE_NOW is not a time: {now}");
        waited = Math.Max(waited, (long)(nowTime - sinceTime).TotalSeconds);
    }

    int Main()
    {
        switch (kind)
        {
            case "human":
                HandleHuman();
                break;
            case "agent":
                HandleAgent();
                break;
            case "resume":
                Resume();
                break;
            default:
                Log($"unknown kind {kind}");
                return 1;
        }
        Drive();
        return 0;
    }

    public static int Run()
    {
        try
        {
            var env = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (System.Collections.DictionaryEntry e in Environment.GetEnvironmentVariables())
                env[(string)e.Key] = (string?)e.Value ?? "";
            return new Orchestrator(env).Main();
        }
        catch (Exception e) when (e is KeyNotFoundException or ForgeError or JsonException or FormatException
                                      or OverflowException or IOException or System.ComponentModel.Win32Exception)
        {
            Log($"error: {e.GetType().Name}: {e.Message}");
            return 1;
        }
    }
}

#if FORGE_TEST
/// <summary>Built only by the tests (-p:DefineConstants=FORGE_TEST): one JSON request per stdin line, one JSON answer
/// per stdout line, so the Python tests can call the pure functions directly.</summary>
static class TestHook
{
    public static int Serve()
    {
        string? line;
        while ((line = Console.In.ReadLine()) != null)
        {
            using var doc = JsonDocument.Parse(line);
            var req = doc.RootElement;
            var a = req.GetProperty("args").EnumerateArray().ToArray();
            string S(int i) => a[i].GetString()!;
            List<string> L(int i) => a[i].EnumerateArray().Select(x => x.GetString()!).ToList();
            Comment Res(int i) => new(S(i), "", "");
            object? value = req.GetProperty("fn").GetString() switch
            {
                "paths_of" => Results.YamlList(Results.YamlBlock(S(0)), "paths"),
                "result_status" => Results.Status(Res(0)),
                "result_tasks" => Results.Tasks(Res(0), S(1)),
                "fresh" => Results.Fresh(S(0), S(1)),
                "as_count" => (long)Results.AsCount(S(0)),
                "sensitive_hits" => Paths.SensitiveHits(L(0), S(1)),
                "scope_violations_of" => Paths.ScopeViolations(L(0), S(1), L(2)),
                "unapproved_sensitive" => Paths.UnapprovedSensitive(L(0), L(1), S(2)),
                "token_budget" => Orchestrator.TokenBudget(S(0)),
                var fn => throw new ArgumentException($"unknown fn {fn}"),
            };
            Console.Out.WriteLine("@@" + JsonSerializer.Serialize(value, OrchestrateJson.Default.Options.GetTypeInfo(value?.GetType() ?? typeof(object))));
            Console.Out.Flush();
        }
        return 0;
    }
}

[System.Text.Json.Serialization.JsonSerializable(typeof(List<string>))]
[System.Text.Json.Serialization.JsonSerializable(typeof(string))]
[System.Text.Json.Serialization.JsonSerializable(typeof(bool))]
[System.Text.Json.Serialization.JsonSerializable(typeof(long))]
[System.Text.Json.Serialization.JsonSerializable(typeof(object))]
partial class OrchestrateJson : System.Text.Json.Serialization.JsonSerializerContext;
#endif
