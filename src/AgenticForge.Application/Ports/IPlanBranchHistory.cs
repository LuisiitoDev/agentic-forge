using System.Threading;
using System.Threading.Tasks;

namespace AgenticForge.Application.Ports;

/// <summary>
/// Reads the commit history of a plan pull request branch, for the Reviewer's plan binding (ADR-0047 decision 7). The
/// engine identity that counts as "made by the engine" is the adapter's concern, the one <c>deliver.py</c> commits as
/// (<c>forge-agent@users.noreply.github.com</c>).
/// </summary>
public interface IPlanBranchHistory
{
    /// <summary>
    /// How <paramref name="headSha"/> relates to <paramref name="planCommit"/> in <paramref name="repository"/>, or null
    /// when the history could not be read (fail closed).
    /// </summary>
    Task<PlanBranchRelation?> GetRelationAsync(string repository, string planCommit, string headSha, CancellationToken cancellationToken);
}
