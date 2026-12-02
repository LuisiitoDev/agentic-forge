using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// <see cref="IPlanBranchHistory"/> over the <c>gh</c> CLI (ADR-0048): one paginated
/// <c>gh api repos/&lt;r&gt;/compare/&lt;planCommit&gt;...&lt;head&gt;</c> call, the same check <c>deliver.py</c>
/// (<c>plan_binding_reasons</c>) makes with git. The plan commit is an ancestor of the head when the compare status is
/// <c>ahead</c> or <c>identical</c> and the merge base is the plan commit; <c>diverged</c> and <c>behind</c> are not. Every
/// commit after the plan commit must have both its author and its committer email exactly equal to
/// <see cref="EngineEmail"/> (case-sensitive, no trimming; a missing or non-string email is not the engine). Everything read is
/// untrusted. The result is null (fail closed) when the call fails, the output is malformed or inconsistent between pages, an
/// input is not a repository or a 40-hex commit id, or the commits listed are not as many as the compare reports
/// (a truncated answer). Only cancellation throws.
/// </summary>
public sealed class GhPlanBranchHistory : IPlanBranchHistory
{
    /// <summary>The identity <c>deliver.py</c> commits as (author and committer).</summary>
    public const string EngineEmail = "forge-agent@users.noreply.github.com";

    private const int ShaLength = 40;
    private const int MaxCommits = 1000;

    // One object per page: gh applies the projection to each page of the compare response.
    private const string Projection =
        "{status: .status, ahead_by: .ahead_by, total_commits: .total_commits, merge_base: .merge_base_commit.sha, "
        + "commits: [.commits[] | {sha: .sha, author: .commit.author.email, committer: .commit.committer.email}]}";

    private readonly IGhRunner runner;

    /// <summary>Creates a reader that runs <c>gh</c> through <paramref name="runner"/>.</summary>
    public GhPlanBranchHistory(IGhRunner runner)
    {
        this.runner = runner ?? throw new ArgumentNullException(nameof(runner));
    }

    /// <inheritdoc />
    public async Task<PlanBranchRelation?> GetRelationAsync(string repository, string planCommit, string headSha, CancellationToken cancellationToken)
    {
        if (!GhInputs.IsRepository(repository) || !IsCommit(planCommit) || !IsCommit(headSha))
        {
            return null;
        }

        GhResult result;
        try
        {
            result = await runner.RunAsync(
                ["api", $"repos/{repository}/compare/{planCommit}...{headSha}?per_page=100", "--paginate", "--jq", Projection],
                cancellationToken).ConfigureAwait(false);
        }
        catch (Exception e) when (e is not OperationCanceledException)
        {
            return null;
        }

        return result.Succeeded ? Parse(result.StdOut, planCommit) : null;
    }

    private static bool IsCommit(string? value) => value is { Length: ShaLength } && GhInputs.IsSha(value);

    private static PlanBranchRelation? Parse(string output, string planCommit)
    {
        var pages = GhJson.ParseValues(output);
        if (pages is not { Count: > 0 })
        {
            return null;
        }

        string? status = null;
        string? mergeBase = null;
        long aheadBy = 0;
        long total = 0;
        var seen = 0;
        var onlyEngine = true;
        for (var i = 0; i < pages.Count; i++)
        {
            var page = pages[i];
            if (page.ValueKind != JsonValueKind.Object
                || !TryCount(page, "ahead_by", out var pageAhead)
                || !TryCount(page, "total_commits", out var pageTotal)
                || GhJson.Text(page, "status") is not { } pageStatus
                || !page.TryGetProperty("commits", out var commits)
                || commits.ValueKind != JsonValueKind.Array)
            {
                return null;
            }

            var pageBase = GhJson.Text(page, "merge_base");
            if (i == 0)
            {
                (status, mergeBase, aheadBy, total) = (pageStatus, pageBase, pageAhead, pageTotal);
            }
            else if (status != pageStatus || mergeBase != pageBase || aheadBy != pageAhead || total != pageTotal)
            {
                return null;
            }

            foreach (var commit in commits.EnumerateArray())
            {
                if (commit.ValueKind != JsonValueKind.Object || !IsCommit(GhJson.Text(commit, "sha")))
                {
                    return null;
                }

                seen++;
                onlyEngine &= GhJson.Text(commit, "author") == EngineEmail && GhJson.Text(commit, "committer") == EngineEmail;
            }
        }

        switch (status)
        {
            case "diverged":
            case "behind":
                return new PlanBranchRelation(false, false);
            case "ahead" or "identical" when mergeBase == planCommit:
                // The commits after the plan commit are all there only when the listing is as long as the compare says.
                return aheadBy <= MaxCommits && seen == aheadBy && total >= aheadBy
                    ? new PlanBranchRelation(true, onlyEngine)
                    : null;
            default:
                return null;
        }
    }

    private static bool TryCount(JsonElement page, string name, out long value)
    {
        value = 0;
        return page.TryGetProperty(name, out var element)
            && element.ValueKind == JsonValueKind.Number
            && element.TryGetInt64(out value)
            && value >= 0;
    }
}
