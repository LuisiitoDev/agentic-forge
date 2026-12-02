using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace AgenticForge.Application.Ports;

/// <summary>
/// Reads the event log of an issue through the <c>gh</c> CLI (ADR-0046 decision 6; <c>issues/{n}/events</c>, ADR-0031).
/// Read-only. Content returned is untrusted data.
/// </summary>
public interface IIssueEvents
{
    /// <summary>
    /// Every event of the issue, oldest first, or null when the log cannot be read. An empty list is a log that was read
    /// and holds no event; null is a failed read, and the two are never confused.
    /// </summary>
    Task<IReadOnlyList<IssueEvent>?> GetEventsAsync(RequestRef request, CancellationToken cancellationToken);
}
