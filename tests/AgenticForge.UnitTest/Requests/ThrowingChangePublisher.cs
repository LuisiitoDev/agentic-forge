using System;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary><see cref="IChangePublisher"/> whose git failed: it throws, as an adapter does when something other than a refusal breaks.</summary>
internal sealed class ThrowingChangePublisher : IChangePublisher
{
    public Task<ChangePublishResult> PublishAsync(ChangePublication publication, CancellationToken cancellationToken) =>
        throw new InvalidOperationException("git failed");
}
