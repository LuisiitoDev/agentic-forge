using System.Threading;
using System.Threading.Tasks;

namespace AgenticForge.Application.Ports;

/// <summary>
/// The writes the orchestrator makes on the target repository through the <c>gh</c> CLI, and nothing else
/// (invariant 4: the engine writes, the agent does not). Each call is idempotent where GitHub allows it (invariant 7).
/// </summary>
public interface IGitHubWriter
{
    /// <summary>Adds a label to the issue.</summary>
    Task AddLabelAsync(RequestRef request, string label, CancellationToken cancellationToken);

    /// <summary>Removes a label from the issue. Removing an absent label is not an error.</summary>
    Task RemoveLabelAsync(RequestRef request, string label, CancellationToken cancellationToken);

    /// <summary>Creates the label in the repository if it does not exist.</summary>
    Task EnsureLabelAsync(string repository, string label, CancellationToken cancellationToken);

    /// <summary>Posts a comment on the issue.</summary>
    Task CommentAsync(RequestRef request, string body, CancellationToken cancellationToken);
}
