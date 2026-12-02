using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// <see cref="IAgentDispatcher"/> that logs each dispatch into the shared log, keeps the dispatches and returns a set
/// outcome (a completed <c>success</c> run by default); <see cref="Throws"/> makes the start fail.
/// </summary>
internal sealed class RecordingAgentDispatcher(List<string> log) : IAgentDispatcher
{
    public List<AgentDispatch> Dispatches { get; } = [];

    public AgentRunOutcome Outcome { get; set; } =
        new(AgentRunStatus.Completed, "success", new DateTimeOffset(2026, 12, 1, 10, 0, 0, TimeSpan.Zero), 5);

    public bool Throws { get; set; }

    public Task<AgentRunOutcome> DispatchAndAwaitAsync(AgentDispatch dispatch, AgentWait wait, CancellationToken cancellationToken)
    {
        if (Throws)
        {
            log.Add($"failed:dispatch:{dispatch.Agent}");
            throw new InvalidOperationException("dispatch failed");
        }

        log.Add($"dispatch:{dispatch.Agent}");
        Dispatches.Add(dispatch);
        return Task.FromResult(Outcome);
    }
}
