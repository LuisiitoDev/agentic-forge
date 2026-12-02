using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>In-memory <see cref="IIssueEvents"/>: a list of events, or null for a log that cannot be read.</summary>
internal sealed class FakeIssueEvents : IIssueEvents
{
    public List<IssueEvent>? Events { get; set; } = [];

    public int Reads { get; private set; }

    public Task<IReadOnlyList<IssueEvent>?> GetEventsAsync(RequestRef request, CancellationToken cancellationToken)
    {
        Reads++;
        return Task.FromResult<IReadOnlyList<IssueEvent>?>(Events);
    }
}
