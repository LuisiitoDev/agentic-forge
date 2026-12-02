using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>In-memory <see cref="IPlanBranchHistory"/>: one relation for every query, null meaning unreadable; the queries are recorded.</summary>
internal sealed class FakePlanBranchHistory : IPlanBranchHistory
{
    public PlanBranchRelation? Relation { get; set; }

    public List<(string Repository, string PlanCommit, string HeadSha)> Queries { get; } = [];

    public Task<PlanBranchRelation?> GetRelationAsync(string repository, string planCommit, string headSha, CancellationToken cancellationToken)
    {
        Queries.Add((repository, planCommit, headSha));
        return Task.FromResult(Relation);
    }
}
