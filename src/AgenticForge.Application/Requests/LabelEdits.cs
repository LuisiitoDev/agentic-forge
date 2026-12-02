using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// The labels of one request as one apply sees them: it writes a label only when it makes a difference, and records what it
/// wrote. Removing a label that is absent and adding one that is present are no-ops (idempotent stages, invariant 7).
/// </summary>
internal sealed class LabelEdits
{
    private readonly IGitHubWriter _writer;
    private readonly RequestRef _request;
    private readonly HashSet<string> _present;
    private readonly List<string> _added = [];
    private readonly List<string> _removed = [];

    internal LabelEdits(IGitHubWriter writer, RequestRef request, IEnumerable<string> present)
    {
        _writer = writer;
        _request = request;
        _present = new HashSet<string>(present, System.StringComparer.Ordinal);
    }

    internal IReadOnlyList<string> Added => _added;

    internal IReadOnlyList<string> Removed => _removed;

    internal bool Has(string label) => _present.Contains(label);

    internal async Task AddAsync(string label, CancellationToken cancellationToken)
    {
        if (_present.Contains(label))
        {
            return;
        }

        await _writer.AddLabelAsync(_request, label, cancellationToken).ConfigureAwait(false);
        _present.Add(label);
        _added.Add(label);
    }

    internal async Task RemoveAsync(string label, CancellationToken cancellationToken)
    {
        if (!_present.Contains(label))
        {
            return;
        }

        await _writer.RemoveLabelAsync(_request, label, cancellationToken).ConfigureAwait(false);
        _present.Remove(label);
        _removed.Add(label);
    }

    /// <summary>set_state, clear_state and the removal of one state label (orchestrate.py:296-305): others go first, so at most one state label is ever on.</summary>
    internal async Task ApplyAsync(StateEffect effect, CancellationToken cancellationToken)
    {
        switch (effect.Kind)
        {
            case StateEffectKind.Clear:
                await RemoveAllExceptAsync(null, cancellationToken).ConfigureAwait(false);
                break;
            case StateEffectKind.Set:
                await RemoveAllExceptAsync(effect.Label, cancellationToken).ConfigureAwait(false);
                await AddAsync(StateLabels.Name(effect.Label!.Value), cancellationToken).ConfigureAwait(false);
                break;
            case StateEffectKind.Remove:
                await RemoveAsync(StateLabels.Name(effect.Label!.Value), cancellationToken).ConfigureAwait(false);
                break;
            default:
                break;
        }
    }

    private async Task RemoveAllExceptAsync(StateLabel? keep, CancellationToken cancellationToken)
    {
        foreach (var label in System.Enum.GetValues<StateLabel>())
        {
            if (label != keep)
            {
                await RemoveAsync(StateLabels.Name(label), cancellationToken).ConfigureAwait(false);
            }
        }
    }
}
