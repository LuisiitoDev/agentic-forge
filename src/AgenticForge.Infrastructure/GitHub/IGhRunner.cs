using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace AgenticForge.Infrastructure.GitHub;

/// <summary>
/// The seam over the <c>gh</c> process: one call, one argument list (never a shell string). A non-zero exit is a
/// result, not an exception; only a process that cannot start or a cancellation throws.
/// </summary>
public interface IGhRunner
{
    /// <summary>Runs <c>gh</c> with <paramref name="arguments"/>.</summary>
    Task<GhResult> RunAsync(IReadOnlyList<string> arguments, CancellationToken cancellationToken);
}
