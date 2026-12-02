using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;

namespace AgenticForge.UnitTest.Requests;

/// <summary>
/// In-memory <see cref="IChangePublisher"/>: records every publication, answers with <see cref="Result"/> (a published head by
/// default), and applies nothing. An empty <see cref="Publications"/> shows that nothing was pushed.
/// </summary>
internal sealed class FakeChangePublisherForDelivery : IChangePublisher
{
    public const string Head = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";

    public ChangePublishResult Result { get; set; } = ChangePublishResult.Published(Head);

    public List<ChangePublication> Publications { get; } = [];

    public Task<ChangePublishResult> PublishAsync(ChangePublication publication, CancellationToken cancellationToken)
    {
        Publications.Add(publication);
        return Task.FromResult(Result);
    }
}
