using System.Threading;
using System.Threading.Tasks;

namespace AgenticForge.Application.Ports;

/// <summary>
/// Puts an agent's validated patch on the plan branch (deliver.py <c>publish</c>): applies it, commits as the engine identity
/// (<c>forge-agent@users.noreply.github.com</c>), pushes, and for a Planner's first pass creates the plan branch and the
/// draft pull request (idempotent: an open plan pull request is updated, not duplicated, invariant 7). The adapter owns every
/// git and <c>gh</c> detail, so no git type crosses this port. It may only push to an open, same-repository, forge-titled
/// pull request head, and refuses otherwise. A failure that is not a refusal (git or <c>gh</c> broke) is an exception.
/// </summary>
public interface IChangePublisher
{
    /// <summary>Publishes <paramref name="publication"/> and returns the new head commit, or the refusal.</summary>
    Task<ChangePublishResult> PublishAsync(ChangePublication publication, CancellationToken cancellationToken);
}
